"""Content-aware production with audio timestamps and deterministic media checks."""
import json
import math
import re
import subprocess
import shutil
from pathlib import Path
import movie
from providers import Providers

ROOT = Path(__file__).resolve().parent
SKILLS = ('storyboard', 'visual-production', 'voice-and-subtitles', 'video-editing', 'content-review')


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def instructions(name):
    return (ROOT / 'skills' / name / 'SKILL.md').read_text(encoding='utf-8')


def probe(path):
    return json.loads(subprocess.check_output([movie.binary('ffprobe'), '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)], text=True))


def command(args):
    result = subprocess.run([movie.binary('ffmpeg'), '-hide_banner', '-loglevel', 'error', '-y', *args], capture_output=True, timeout=1200)
    if result.returncode:
        raise ValueError('FFmpeg không xử lý được tài sản. Kiểm tra định dạng hình/âm thanh và dung lượng đĩa.')


def validate_story(story):
    scenes, characters = story.get('scenes'), story.get('characters')
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= 20:
        raise ValueError('Storyboard cần 1–20 cảnh.')
    if not isinstance(characters, list) or len(characters) > 4:
        raise ValueError('Storyboard cho phép tối đa 4 nhân vật chính.')
    ids = set()
    for char in characters:
        cid = char.get('character_id', '')
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,40}', cid) or cid in ids or not char.get('appearance'):
            raise ValueError('Hồ sơ nhân vật thiếu mã duy nhất hoặc ngoại hình.')
        ids.add(cid)
    for i, scene in enumerate(scenes):
        scene['scene_id'] = f'scene-{i+1:03d}'
        for field in ('caption', 'image_prompt', 'beat_id'):
            if not isinstance(scene.get(field), str) or not 0 < len(scene[field]) <= 4000:
                raise ValueError('Cảnh thiếu dữ liệu: ' + field)
        cids = scene.get('character_ids')
        if not isinstance(cids, list) or any(c not in ids for c in cids):
            raise ValueError('Cảnh tham chiếu nhân vật không tồn tại.')
    return story


def cues_from_words(words, duration):
    if not isinstance(words, list) or not words:
        raise ValueError('Không có timestamp lời nói để tạo phụ đề.')
    cues, group, previous = [], [], 0.0
    for word in words:
        start, end = float(word['start']), float(word['end'])
        text = str(word['text']).strip()
        if not text:
            continue
        if not all(math.isfinite(v) for v in (start, end)) or start < previous - .02 or start < 0 or end <= start or end > duration + .15:
            raise ValueError('Timestamp lời nói không hợp lệ hoặc vượt file âm thanh.')
        previous = end
        if group and (len(' '.join(w['text'] for w in group)) + len(text) > 72 or end - group[0]['start'] > 4 or start - group[-1]['end'] > .5):
            cues.append({'start': group[0]['start'], 'end': group[-1]['end'], 'text': ' '.join(w['text'] for w in group)})
            group = []
        group.append({'start': start, 'end': min(end, duration), 'text': text})
        if text.endswith(('.', '!', '?', ';')):
            cues.append({'start': group[0]['start'], 'end': group[-1]['end'], 'text': ' '.join(w['text'] for w in group)})
            group = []
    if group:
        cues.append({'start': group[0]['start'], 'end': group[-1]['end'], 'text': ' '.join(w['text'] for w in group)})
    if not cues:
        raise ValueError('Timestamp không chứa từ nào.')
    return cues


def subtitle_text(text):
    text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    if len(text) <= 38:
        return text
    spaces = [i for i, char in enumerate(text) if char == ' ']
    if not spaces:
        return text
    middle = min(spaces, key=lambda i: abs(len(text) / 2 - i))
    return text[:middle] + '\n' + text[middle+1:]


def subtitles(path, cues):
    blocks = [f"{i}\n{movie.srt_time(c['start'])} --> {movie.srt_time(c['end'])}\n{subtitle_text(c['text'])}\n" for i, c in enumerate(cues, 1)]
    path.with_suffix('.srt').write_text('\n'.join(blocks), encoding='utf-8')
    vtt = ['WEBVTT\n'] + [f"{movie.srt_time(c['start']).replace(',', '.')} --> {movie.srt_time(c['end']).replace(',', '.')}\n{subtitle_text(c['text'])}\n" for c in cues]
    path.with_suffix('.vtt').write_text('\n'.join(vtt), encoding='utf-8')


def content_cuts(scenes, candidates, max_seconds=60):
    cuts, seen = [], set()
    lookup = {s['scene_id']: i for i, s in enumerate(scenes)}
    for candidate in candidates:
        ids = candidate.get('scene_ids', [])
        if not ids or any(sid not in lookup for sid in ids):
            continue
        indexes = [lookup[sid] for sid in ids]
        if indexes != list(range(indexes[0], indexes[-1] + 1)):
            continue
        a, b = scenes[indexes[0]]['start'], scenes[indexes[-1]]['end']
        if not 0 < b - a <= max_seconds or tuple(ids) in seen:
            continue
        seen.add(tuple(ids))
        cuts.append({'clip_id': f'part-{len(cuts):03d}', 'source_asset_id': 'episode.mp4', 'start_s': a, 'end_s': b,
                     'scene_ids': ids, 'title': str(candidate.get('title', 'Đoạn ngắn')), 'selection_reason': str(candidate.get('selection_reason', ''))})
        if len(cuts) == 6:
            break
    return cuts


def rebase_cues(cues, start, end):
    return [{'start': max(c['start'], start) - start, 'end': min(c['end'], end) - start, 'text': c['text']}
            for c in cues if c['end'] > start and c['start'] < end]


def quality(video, width, height, cues, max_duration=None):
    info = probe(video); duration = float(info['format']['duration'])
    vs = next((s for s in info['streams'] if s['codec_type'] == 'video'), {})
    audio = next((s for s in info['streams'] if s['codec_type'] == 'audio'), {})
    failures, warnings = [], []
    if (vs.get('width'), vs.get('height')) != (width, height): failures.append('Sai độ phân giải.')
    if vs.get('avg_frame_rate') != '30/1': failures.append('FPS không phải 30.')
    if not audio: failures.append('Không có luồng âm thanh.')
    elif abs(float(audio.get('duration', duration)) - float(vs.get('duration', duration))) > .25:
        failures.append('Thời lượng luồng âm thanh và hình lệch quá 250 ms.')
    if max_duration and duration > max_duration + .1: failures.append('Vượt thời lượng đoạn ngắn.')
    if not cues or any(c['start'] < 0 or c['end'] > duration + .1 or c['end'] <= c['start'] for c in cues):
        failures.append('Phụ đề thiếu hoặc vượt thời lượng.')
    scan = subprocess.run([movie.binary('ffmpeg'), '-hide_banner', '-v', 'info', '-i', str(video), '-vf', 'blackdetect=d=0.3:pix_th=0.10',
                           '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True, timeout=1200)
    if scan.returncode or re.search(r'Error while|Invalid data|corrupt', scan.stderr, re.I): failures.append('Video lỗi giải mã.')
    black = re.findall(r'black_start:[^\r\n]+', scan.stderr)
    if black: warnings.append('Có vùng tối/cảnh đen; cần xem lại: ' + '; '.join(black)[:500])
    if 'max_volume: -inf' in scan.stderr: failures.append('Âm thanh im lặng hoàn toàn.')
    if any(len(c['text']) / max(.1, c['end'] - c['start']) > 25 for c in cues): warnings.append('Một số phụ đề chạy nhanh; cần nghe và đọc kiểm tra.')
    return {'status': 'failed' if failures else 'needs_human_review', 'failures': failures, 'warnings': warnings, 'duration_s': duration,
            'width': vs.get('width'), 'height': vs.get('height'), 'fps': vs.get('avg_frame_rate'),
            'lip_sync': 'not_applicable_still_image_narration', 'audio_alignment': 'provider_timestamps_requires_listening_review'}


def produce(job, work, update):
    api = Providers(work, job['provider_config']) if job.get('provider_config') else Providers(work)
    save(work / 'skill-run.json', {name: movie.digest(ROOT / 'skills' / name / 'SKILL.md') for name in (*SKILLS, 'ai-provider-integration', 'quality-control')})
    update(status='Đang viết storyboard', message='Lập nhịp kể và hồ sơ nhân vật.')
    length = '45–60 giây, 4–6 cảnh' if job['format'] == 'short' else '3–5 phút, 12–16 cảnh'
    continuity = ''
    bible = job.get('series_bible')
    if bible:
        length = f'{job["duration_minutes"]} phút, tối đa 20 cảnh, khoảng {job["duration_minutes"]*180} từ tiếng Việt'
        continuity = ('\nĐây là tập ' + str(job['episode_number']) + '. Hồ sơ cố định và tóm tắt các tập đã duyệt: ' +
            json.dumps({'bible': bible, 'previous_episodes': job['previous_episodes']}, ensure_ascii=False) +
            '\nGiữ nguyên character_id, ngoại hình, bối cảnh, giọng và diễn biến đã xảy ra. Không thêm nhân vật có lời thoại ngoài hồ sơ. '
            'Mỗi cảnh chỉ một người nói; thêm speaker_id là narrator hoặc character_id có trong hồ sơ. '
            'caption chỉ chứa lời được đọc của người đó, không nhãn tên/đạo diễn. Thêm summary tóm tắt diễn biến THỰC của tập này để làm tập sau.')
    generated = api.text(job['text_provider'], instructions('storyboard') + '\n' + instructions('visual-production') +
        '\nLập JSON storyboard cho yêu cầu: ' + json.dumps({k: job[k] for k in ('title', 'brief', 'category')}, ensure_ascii=False) +
        f'\nThời lượng {length}. Tối đa 4 nhân vật. Trả JSON: title, description, characters (character_id, appearance mô tả ngoại hình/trang phục cố định), '
        'scenes (caption lời kể tiếng Việt hoàn chỉnh, image_prompt tiếng Anh, beat_id, character_ids). '
        'Không có nhạc. Mỗi beat có mở và kết để làm đoạn độc lập, khoảng 15–45 giây. Nội dung nguyên bản.' + continuity)
    if bible:
        allowed = {c['character_id'] for c in bible['characters']}
        generated['characters'] = bible['characters']
        if not isinstance(generated.get('summary'), str) or not generated['summary'].strip(): raise ValueError('Tập phim thiếu tóm tắt nối tiếp.')
        for scene in generated.get('scenes', []):
            if scene.get('speaker_id') not in allowed | {'narrator'}: raise ValueError('Cảnh có người nói ngoài hồ sơ bộ phim.')
    story = validate_story(generated)
    save(work / 'storyboard.json', story)
    update(status='Đang rà kịch bản', message='Kiểm tra nội dung trước khi tạo hình và giọng.')
    review = api.text(job['text_provider'], instructions('content-review') + '\nRà VĂN BẢN sau. Trả JSON với blocked boolean (true nếu cần sửa trước sản xuất), findings mảng lý do. Không tuyên bố sạch bản quyền.\n' + json.dumps(story, ensure_ascii=False))
    if not isinstance(review.get('blocked'), bool) or not isinstance(review.get('findings'), list):
        raise ValueError('Kết quả rà kịch bản không đúng schema.')
    save(work / 'text-review.json', review)
    if review['blocked']:
        update(status='Cần sửa nội dung', message='Rà kịch bản phát hiện vấn đề trước bước tạo ảnh.', review=review)
        return
    references, manifest = {}, []
    update(status='Đang tạo nhân vật mẫu', message='Tạo ảnh chuẩn để dùng lại trong từng cảnh.')
    for char in story['characters']:
        target = work / ('reference-' + char['character_id'] + '.png')
        if bible:
            source = work.parent / job['series_id'] / target.name
            if movie.digest(source) != bible['reference_hashes'].get(target.name): raise ValueError('Ảnh nhân vật chung đã thay đổi.')
            shutil.copyfile(source, target)
            model = job['provider_config']['OPENAI_IMAGE_MODEL' if job['image_provider'] == 'openai' else 'GEMINI_IMAGE_MODEL']
        else:
            model = api.image(job['image_provider'], 'Original character reference sheet. Front face and full body, one consistent character. No text. ' + char['appearance'], target)
        references[char['character_id']] = target
        manifest.append({'file': target.name, 'sha256': movie.digest(target), 'provider': job['image_provider'], 'model': model, 'source': 'ai_generated', 'character_id': char['character_id']})
    scenes = story['scenes']; cues = []; offset = 0.0; checks = []
    dest = work / 'output' / '001'; dest.mkdir(parents=True, exist_ok=True)
    width, height = (720, 1280) if job['format'] == 'short' else (1280, 720)
    for i, scene in enumerate(scenes):
        update(status='Đang tạo cảnh', message=f'Cảnh {i+1}/{len(scenes)}: ảnh tham chiếu, giọng và timestamp.')
        refs = [references[c] for c in scene['character_ids']]
        image = work / (scene['scene_id'] + '.png')
        identities = [c for c in story['characters'] if c['character_id'] in scene['character_ids']]
        prompt = scene['image_prompt'] + '\nPreserve character identities and outfits from reference images in this order: ' + json.dumps(identities, ensure_ascii=False)
        model = api.image(job['image_provider'], prompt, image, refs, job['format'] == 'short')
        manifest.append({'file': image.name, 'sha256': movie.digest(image), 'reference_files': [p.name for p in refs], 'prompt': prompt,
                         'provider': job['image_provider'], 'model': model, 'source': 'ai_generated'})
        save(work / 'visual_manifest.json', manifest)
        comparison = api.text(job['text_provider'], instructions('visual-production') + '\n' + instructions('content-review') +
            '\nCác ảnh đầu là tham chiếu, ảnh cuối là cảnh. So ngoại hình, trang phục và nội dung nhạy cảm. '
            'Trả JSON {"findings": [chuỗi mô tả lỗi cụ thể], "needs_revision": boolean}. Không chứng nhận bản quyền.\n' + json.dumps(identities, ensure_ascii=False), [*refs, image])
        if not isinstance(comparison.get('needs_revision'), bool) or not isinstance(comparison.get('findings'), list):
            raise ValueError('Kết quả so sánh ảnh không đúng schema.')
        checks.append({'scene_id': scene['scene_id'], **comparison}); save(work / 'visual-review.json', checks)
        audio = work / (scene['scene_id'] + ('.mp3' if job['voice_provider'] == 'elevenlabs' else '.wav'))
        if bible:
            voice_id = bible['voice_profiles'][scene['speaker_id']]
            words, source = api.speech(job['voice_provider'], scene['caption'], audio, voice_id=voice_id)
            scene['voice_id'] = voice_id
        else:
            words, source = api.speech(job['voice_provider'], scene['caption'], audio)
        seconds = movie.duration(audio); local_cues = cues_from_words(words, seconds)
        save(work / (scene['scene_id'] + '-alignment.json'), {'source': source, 'audio_sha256': movie.digest(audio), 'words': words, 'cues': local_cues})
        length = math.ceil((seconds + .2) * 30) / 30
        clip = dest / (scene['scene_id'] + '.mov')
        # Preserve complete composition instead of center-cropping faces.
        motion = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=0x161621,setsar=1,format=yuv420p"
        command(['-loop', '1', '-framerate', '30', '-i', str(image), '-i', str(audio), '-t', str(length), '-vf', motion,
                 '-af', 'apad', '-ar', '48000', '-ac', '2', '-c:v', 'libx264', '-preset', 'veryfast',
                 '-video_track_timescale', '90000', '-c:a', 'pcm_s16le', str(clip)])
        scene.update(start=offset, end=offset+length, image=image.name, audio=audio.name)
        cues.extend({'start': c['start']+offset, 'end': c['end']+offset, 'text': c['text']} for c in local_cues)
        offset += length
    save(work / 'storyboard.json', story); save(work / 'timeline.json', cues)
    update(status='Đang dựng video', message='Ghép theo thời lượng giọng thực, xuất phụ đề SRT/VTT.')
    listing = dest / 'clips.txt'; listing.write_text(''.join(f"file '{s['scene_id']}.mov'\n" for s in scenes), encoding='utf-8')
    video = dest / 'episode.mp4'
    command(['-f', 'concat', '-safe', '0', '-i', str(listing), '-c:v', 'copy', '-c:a', 'aac', '-movflags', '+faststart', str(video)])
    subtitles(video, cues)
    clips = []; cut_plan = []; clip_quality = []
    if job['format'] == 'long':
        update(status='Đang chọn đoạn ngắn', message='Chọn cảnh liên tục có ý trọn vẹn theo mốc giọng đã đo.')
        proposal = api.text(job['text_provider'], instructions('storyboard') + '\nDựa vào timeline thực sau, chọn tối đa 6 clip liên tục, mỗi clip <=60 giây, có mở và kết ý, không thiếu ngữ cảnh. '
            'Chỉ lấy toàn cảnh, không cắt câu. Trả JSON {"clips": [{"scene_ids": [...], "title": "...", "selection_reason": "..."}]}. Nếu không có clip phù hợp trả clips rỗng.\n' + json.dumps(scenes, ensure_ascii=False))
        if not isinstance(proposal.get('clips'), list): raise ValueError('Kế hoạch cắt không hợp lệ.')
        cut_plan = content_cuts(scenes, proposal['clips'])
        shortdir = dest / 'shorts'; shortdir.mkdir(exist_ok=True)
        for cut in cut_plan:
            target = shortdir / (cut['clip_id'] + '.mp4')
            command(['-i', str(video), '-ss', str(cut['start_s']), '-t', str(cut['end_s']-cut['start_s']),
                     '-vf', 'scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2:color=0x161621,setsar=1',
                     '-c:v', 'libx264', '-preset', 'veryfast', '-c:a', 'aac', '-movflags', '+faststart', str(target)])
            part_cues = rebase_cues(cues, cut['start_s'], cut['end_s']); subtitles(target, part_cues)
            clips.append(target.name); clip_quality.append({'file': target.name, **quality(target, 720, 1280, part_cues, 60)})
    save(work / 'cut_plan.json', cut_plan)
    update(status='Đang kiểm tra chất lượng', message='Kiểm tra giải mã, khung hình, âm thanh, phụ đề và cảnh đen.')
    qc = quality(video, width, height, cues, 60 if job['format'] == 'short' else None); qc['clips'] = clip_quality
    target_seconds = job.get('duration_minutes', 4) * 60
    lower, upper = (target_seconds*.8, target_seconds*1.2) if bible else (180, 300)
    if job['format'] == 'long' and not lower <= qc['duration_s'] <= upper:
        qc['warnings'].append(f'Thời lượng thực chưa gần mục tiêu {target_seconds/60:g} phút; cần điều chỉnh lời kể nếu muốn đủ thời lượng.')
    report = {'text': review, 'visual': checks, 'quality': qc, 'checked_assets': [m['file'] for m in manifest],
        'unverified': ['Quyền thương mại theo gói API và giọng đã chọn', 'Bản quyền toàn Internet / Content ID',
                       'Chính sách nền tảng tại ngày đăng', 'Nghe đối chiếu lời đọc và phụ đề', 'Tính nguyên bản so với video khác'],
        'disclosure': 'Hình ảnh và giọng đọc được tạo bằng AI.', 'cost': 'Chưa đối soát hóa đơn; api-ledger ghi lượt gọi và usage, không coi chi phí chưa biết là 0.'}
    save(work / 'review_report.json', report)
    failed = qc['failures'] or any(c['failures'] for c in clip_quality)
    update(status='Cần sửa chất lượng' if failed else 'Chờ duyệt', video=True, clips=clips, review=report, cut_plan=cut_plan,
           message='Xem video, ảnh tham chiếu và cảnh báo trước khi duyệt.' + (' Không có đoạn ngắn đủ điều kiện.' if job['format'] == 'long' and not clips else ''),
           references=[p.name for p in references.values()], api_calls=api.calls)
