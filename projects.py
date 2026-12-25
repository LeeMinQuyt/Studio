"""Product image jobs and persistent series bibles; no provider keys are persisted."""
import json
import re
import shutil
import subprocess
import uuid
from pathlib import Path

import movie
from providers import Providers, snapshot_config
from studio_pipeline import command, instructions, probe, save, validate_story

MAX_UPLOAD = 10 * 1024 * 1024


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{32}', value):
        raise ValueError('Mã tài sản/dự án không hợp lệ.')
    return value


def bounded_int(value, low, high, label):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f'{label} phải là số nguyên từ {low} đến {high}.')
    return value


def voice_name(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', value):
        raise ValueError('Mã giọng không hợp lệ; dùng voice ID ElevenLabs hoặc tên giọng Gemini.')
    return value


def job_options(data, uploads):
    kind = data.get('kind', 'video')
    if kind not in ('video', 'product', 'series'):
        raise ValueError('Loại dự án không hợp lệ.')
    result = {'kind': kind}
    if kind == 'product':
        upload = identifier(data.get('upload_id'))
        if not (uploads / (upload + '.png')).is_file(): raise ValueError('Hãy tải ảnh sản phẩm lên trước.')
        aspect = data.get('aspect', '1:1')
        if aspect not in ('1:1', '9:16', '16:9'): raise ValueError('Tỷ lệ ảnh không hợp lệ.')
        style = data.get('style', 'studio')
        if style not in ('studio', 'lifestyle', 'luxury', 'minimal'): raise ValueError('Phong cách ảnh không hợp lệ.')
        result.update(upload_id=upload, aspect=aspect, style=style, format='image')
    elif kind == 'series':
        result.update(episode_count=bounded_int(data.get('episode_count'), 2, 24, 'Số tập'),
                      duration_minutes=bounded_int(data.get('duration_minutes'), 1, 10, 'Thời lượng mỗi tập'), format='long')
        config = snapshot_config()
        narrator = data.get('narrator_voice') or config['ELEVENLABS_VOICE_ID' if data.get('voice_provider') == 'elevenlabs' else 'GEMINI_VOICE']
        result['narrator_voice'] = voice_name(narrator)
        config['ELEVENLABS_VOICE_ID' if data.get('voice_provider') == 'elevenlabs' else 'GEMINI_VOICE'] = result['narrator_voice']
        voices = data.get('character_voices', [])
        if not isinstance(voices, list) or len(voices) > 4: raise ValueError('Tối đa 4 giọng nhân vật.')
        result['character_voices'] = [voice_name(v) if v else result['narrator_voice'] for v in voices]
        result['provider_config'] = config
    else:
        if data.get('format') not in ('short', 'long'): raise ValueError('Định dạng không hợp lệ.')
        result['format'] = data['format']
    return result


def normalize_upload(raw, uploads):
    if not 0 < len(raw) <= MAX_UPLOAD: raise ValueError('Ảnh phải nhỏ hơn hoặc bằng 10 MB.')
    if not (raw.startswith(b'\x89PNG\r\n\x1a\n') or raw.startswith(b'\xff\xd8\xff')):
        raise ValueError('Chỉ nhận ảnh PNG hoặc JPEG thực; không nhận SVG hay file đổi đuôi.')
    if not movie.binary('ffmpeg') or not movie.binary('ffprobe'): raise ValueError('Cần FFmpeg để kiểm tra ảnh tải lên.')
    uploads.mkdir(parents=True, exist_ok=True)
    uid = uuid.uuid4().hex; incoming = uploads / (uid + '.incoming'); target = uploads / (uid + '.png')
    incoming.write_bytes(raw)
    try:
        info = json.loads(subprocess.check_output([movie.binary('ffprobe'), '-v', 'error', '-show_streams', '-of', 'json', str(incoming)], timeout=10))
        stream = next((s for s in info.get('streams', []) if s.get('codec_type') == 'video'), {})
        w, h = stream.get('width', 0), stream.get('height', 0)
        if not (0 < w <= 10000 and 0 < h <= 10000 and w*h <= 24000000):
            raise ValueError('Ảnh tối đa 24 megapixel, mỗi chiều tối đa 10.000 pixel.')
        command(['-i', str(incoming), '-frames:v', '1', '-map_metadata', '-1', '-vf', 'scale=2048:2048:force_original_aspect_ratio=decrease', str(target)])
        return {'upload_id': uid, 'url': '/uploads/' + uid + '.png', 'sha256': movie.digest(target)}
    except Exception as exc:
        target.unlink(missing_ok=True)
        if isinstance(exc, ValueError): raise
        raise ValueError('Không giải mã được ảnh; hãy dùng PNG/JPEG hợp lệ.') from None
    finally:
        incoming.unlink(missing_ok=True)


def product(job, work, update):
    api = Providers(work)
    source = work / 'product-source.png'
    if not source.is_file(): raise ValueError('Thiếu ảnh sản phẩm gốc của dự án.')
    update(status='Đang rà ảnh sản phẩm', message='Kiểm tra ảnh và yêu cầu trước khi tạo quảng bá.')
    review = api.text(job['text_provider'], instructions('content-review') + '\nRà ảnh sản phẩm và nội dung: ' + job['brief'] +
                      '\nTrả JSON blocked boolean, findings mảng. Không tự thêm công dụng hoặc chứng nhận cho sản phẩm.', [source])
    if not isinstance(review.get('blocked'), bool) or not isinstance(review.get('findings'), list): raise ValueError('Rà ảnh trả kết quả không hợp lệ.')
    if review['blocked']:
        update(status='Cần sửa nội dung', message='Cần sửa yêu cầu quảng bá.', review=review); return
    update(status='Đang tạo ảnh quảng bá', message='Dùng ảnh sản phẩm gốc làm tham chiếu.')
    prompt = ('Create an original product advertising photograph based on the attached real product. Preserve the product identity, '
              'shape, proportions, material, colors, packaging, logo and existing label. Change only staging, background and lighting. '
              'Do not add slogans, prices, claims or any new text. Keep the entire product visible. Style: ' + job['style'] +
              '. Product name and user instructions: ' + json.dumps({'name': job['title'], 'brief': job['brief']}, ensure_ascii=False))
    generated = work / 'product-generated.png'
    model = api.image(job['image_provider'], prompt, generated, [source], aspect=job['aspect'])
    w, h = {'1:1': (1080,1080), '9:16': (1080,1920), '16:9': (1920,1080)}[job['aspect']]
    final = work / 'product.png'
    command(['-i', str(generated), '-frames:v', '1', '-vf', f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=white', str(final)])
    comparison = api.text(job['text_provider'], 'Compare source product (first image) with advertising result (second). '
        'Check shape, package, logo, label text, color and unsupported claims. Return JSON findings array of Vietnamese strings and needs_revision boolean. Do not certify copyright.', [source, final])
    if not isinstance(comparison.get('needs_revision'), bool) or not isinstance(comparison.get('findings'), list): raise ValueError('So sánh ảnh không hợp lệ.')
    report = {'text': review, **comparison, 'unverified': ['Độ chính xác nhãn/logo và hình dáng phải được người dùng đối chiếu.',
        'Quyền sử dụng ảnh đầu vào, sản phẩm và quyền thương mại của gói API.'], 'width': w, 'height': h}
    save(work/'review_report.json', report)
    save(work/'visual_manifest.json', {'source_sha256': movie.digest(source), 'output_sha256': movie.digest(final),
        'provider': job['image_provider'], 'model': model, 'prompt': prompt})
    update(status='Chờ duyệt', message='Đối chiếu ảnh gốc và ảnh quảng bá, đặc biệt nhãn/logo.', image='product.png',
           source_image='product-source.png', review=report, api_calls=api.calls)


def validate_bible(bible, count):
    characters = bible.get('characters')
    # Reuse the character schema validation without inventing a scene.
    validate_story({'characters': characters, 'scenes': [{'caption':'x','image_prompt':'x','beat_id':'x','character_ids':[]}]})
    if not isinstance(bible.get('setting'), str) or not bible['setting']: raise ValueError('Thiếu bối cảnh bộ phim.')
    episodes = bible.get('episodes')
    if not isinstance(episodes, list) or len(episodes) != count: raise ValueError('Đề cương không đủ số tập yêu cầu.')
    for index, ep in enumerate(episodes, 1):
        if not all(isinstance(ep.get(k), str) and ep[k].strip() for k in ('title','outline')): raise ValueError('Đề cương tập thiếu tiêu đề/nội dung.')
        ep['number'] = index
    return bible


def prepare_series(job, work, update):
    api = Providers(work, job['provider_config'])
    update(status='Đang lập bộ phim', message='Lập đề cương các tập và hồ sơ nhân vật chung.')
    bible = validate_bible(api.text(job['text_provider'], instructions('storyboard') +
        '\nLập hồ sơ bộ phim nguyên bản. Trả JSON setting (bối cảnh, phong cách chung), characters tối đa 4 '
        '(character_id ASCII duy nhất không dùng narrator, name, appearance cố định), episodes (title, outline). '
        f'Số tập chính xác {job["episode_count"]}, thời lượng mục tiêu {job["duration_minutes"]} phút/tập. '
        'Các tập nối tiếp có phát triển và kết thúc; không viết toàn bộ lời đọc lúc này.\n' +
        json.dumps({'title': job['title'], 'brief': job['brief'], 'category': job['category']}, ensure_ascii=False)), job['episode_count'])
    if any(c['character_id'] == 'narrator' for c in bible['characters']): raise ValueError('Mã narrator dành cho người kể chuyện.')
    review = api.text(job['text_provider'], instructions('content-review') + '\nRà hồ sơ trước sản xuất. JSON blocked boolean, findings mảng.\n' + json.dumps(bible, ensure_ascii=False))
    if not isinstance(review.get('blocked'), bool) or not isinstance(review.get('findings'), list): raise ValueError('Rà đề cương không hợp lệ.')
    save(work/'review_report.json', review)
    if review['blocked']:
        update(status='Cần sửa nội dung', message='Đề cương cần điều chỉnh.', review=review); return
    profiles = {'narrator': job['narrator_voice']}; reference_hashes = {}
    for index, character in enumerate(bible['characters']):
        cid = character['character_id']; profiles[cid] = (job['character_voices'][index] if index < len(job['character_voices']) else job['narrator_voice'])
        target = work / ('reference-' + cid + '.png')
        update(status='Đang tạo hồ sơ nhân vật', message=f'Tạo ảnh chuẩn {character.get("name", cid)} để dùng xuyên các tập.')
        api.image(job['image_provider'], 'Original character reference sheet: face and full body, consistent outfit, no text. ' +
                  character['appearance'] + '\nVisual style: ' + bible['setting'], target)
        reference_hashes[target.name] = movie.digest(target)
    bible.update(voice_profiles=profiles, reference_hashes=reference_hashes)
    save(work/'series-bible.json', bible)
    update(status='Chờ duyệt', message='Duyệt đề cương, ảnh chuẩn và giọng trước khi tạo tập 1.', bible=bible,
           references=list(reference_hashes), review=review, api_calls=api.calls)


def episode_context(series, series_work, previous):
    bible = json.loads((series_work/'series-bible.json').read_text(encoding='utf-8'))
    approved = series.get('approval_hashes', {})
    if approved.get('series-bible.json') != movie.digest(series_work/'series-bible.json'):
        raise ValueError('Hồ sơ bộ phim đã thay đổi sau khi duyệt.')
    for name, digest in bible['reference_hashes'].items():
        if not re.fullmatch(r'reference-[A-Za-z0-9_-]{1,40}\.png', name): raise ValueError('Tên ảnh chuẩn không hợp lệ.')
        if movie.digest(series_work/name) != digest or approved.get(name) != digest:
            raise ValueError('Ảnh chuẩn đã thay đổi sau khi duyệt.')
    summaries = []
    for job, work in previous:
        story = work/'storyboard.json'
        if job.get('approval_hashes', {}).get('storyboard.json') != movie.digest(story):
            raise ValueError('Kịch bản tập trước đã thay đổi sau khi duyệt.')
        content = json.loads(story.read_text(encoding='utf-8'))
        summaries.append({'number': job['episode_number'], 'summary': content.get('summary') or ' '.join(s['caption'] for s in content['scenes'])})
    return bible, summaries
