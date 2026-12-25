from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
import shutil
from pathlib import Path
from urllib.parse import urlparse
import movie
import providers
import projects

ROOT = Path(__file__).resolve().parent
JOBS = ROOT / 'data' / 'jobs'
JOBS.mkdir(parents=True, exist_ok=True)
WORK = ROOT / 'data' / 'work'
LOCK = threading.Lock()
WORKERS = {}
FINISHED = {'Lỗi', 'Chờ duyệt', 'Đã duyệt', 'Cần sửa nội dung', 'Cần sửa chất lượng', 'Bị gián đoạn'}


def read_job(jid):
    if not re.fullmatch(r'[0-9a-f]{32}', jid): raise ValueError('Mã dự án không hợp lệ')
    return json.loads((JOBS / (jid + '.json')).read_text(encoding='utf-8'))


def write_job(job):
    path = JOBS / (job['id'] + '.json')
    temporary = path.with_suffix('.server-tmp')
    temporary.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


def jobs():
    result = []
    for path in JOBS.glob('*.json'):
        try:
            result.append(json.loads(path.read_text(encoding='utf-8')))
        except (ValueError, OSError):
            continue
    return sorted(result, key=lambda j: j.get('created', 0), reverse=True)


def recover():
    for job in jobs():
        if job.get('status') not in FINISHED:
            job.update(status='Bị gián đoạn', message='Studio đã khởi động lại. Tài sản giữ nguyên; kiểm tra lượt gọi API trước khi tạo dự án mới.')
            write_job(job)


def start_job(job):
    """Caller holds LOCK; one billable job at a time, across all modes."""
    if any(j.get('status') not in FINISHED for j in jobs()):
        raise ValueError('Studio đang xử lý một dự án. Chờ hoàn tất trước khi tạo tiếp.')
    write_job(job)
    try:
        WORKERS[job['id']] = subprocess.Popen([sys.executable, str(ROOT / 'worker.py'), job['id']], cwd=str(ROOT))
    except OSError:
        job.update(status='Lỗi', message='Không khởi động được worker.'); write_job(job)
        raise ValueError(job['message']) from None


def next_episode(series, retry=False):
    if series.get('kind') != 'series' or series.get('status') != 'Đã duyệt':
        raise ValueError('Duyệt hồ sơ bộ phim trước khi tạo tập.')
    previous = []
    all_jobs = jobs()
    number = 1
    for number in range(1, series['episode_count'] + 1):
        attempts = [j for j in all_jobs if j.get('series_id') == series['id'] and j.get('episode_number') == number]
        approved = next((j for j in attempts if j['status'] == 'Đã duyệt'), None)
        if approved:
            previous.append((approved, WORK/approved['id']))
            continue
        if attempts:
            if any(j['status'] not in {'Lỗi', 'Bị gián đoạn', 'Cần sửa nội dung', 'Cần sửa chất lượng'} for j in attempts):
                raise ValueError('Tập hiện tại đang tạo hoặc chờ duyệt. Hãy duyệt trước khi tạo tập tiếp.')
            if not retry: raise ValueError('Tập này đã có lần tạo lỗi. Chọn Tạo lại tập để xác nhận lượt gọi API mới có phí.')
        break
    else:
        raise ValueError('Đã hoàn thành đủ số tập.')
    bible, summaries = projects.episode_context(series, WORK/series['id'], previous)
    episode = bible['episodes'][number-1]
    job = {field: series[field] for field in ('text_provider','image_provider','voice_provider','provider_config','duration_minutes','category')}
    job.update(id=uuid.uuid4().hex, created=time.time(), kind='episode', series_id=series['id'], episode_number=number,
               title=series['title'] + f' — Tập {number}: ' + episode['title'], brief=episode['outline'], format='long',
               series_bible=bible, previous_episodes=summaries, status='Đang chờ', message='Dùng hồ sơ nhân vật và giọng đã duyệt.')
    providers.validate_choices(job)
    return job


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, content, kind='application/json; charset=utf-8'):
        data = content if isinstance(content, bytes) else json.dumps(content, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(data)

    def media(self, path, kind):
        size = path.stat().st_size
        start, end, status = 0, size - 1, 200
        requested = self.headers.get('Range')
        if requested:
            match = re.fullmatch(r'bytes=(\d*)-(\d*)', requested)
            if not match or not any(match.groups()): return self.reply(416, {'error': 'Range không hợp lệ'})
            a, b = match.groups()
            start = int(a) if a else max(0, size-int(b))
            end = min(int(b), size-1) if a and b else size-1
            if start > end or start >= size: return self.reply(416, {'error': 'Range vượt file'})
            status = 206
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(end-start+1))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if status == 206: self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.end_headers()
        try:
            with path.open('rb') as stream:
                stream.seek(start); remaining = end-start+1
                while remaining:
                    chunk = stream.read(min(1024*1024, remaining))
                    if not chunk: break
                    self.wfile.write(chunk); remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/': return self.reply(200, (ROOT / 'static' / 'index.html').read_bytes(), 'text/html; charset=utf-8')
        if path == '/studio.js': return self.reply(200, (ROOT / 'static' / 'studio.js').read_bytes(), 'text/javascript; charset=utf-8')
        if path == '/api/status':
            return self.reply(200, {**{name: providers.configured(name.upper() + '_API_KEY') for name in ('gemini', 'openai', 'elevenlabs')},
                'elevenlabs_voice': providers.configured('ELEVENLABS_VOICE_ID'), 'ffmpeg': bool(movie.binary('ffmpeg') and movie.binary('ffprobe')),
                'publishing': False, 'video_mode': 'narrated_images', 'skills': [p.parent.name for p in (ROOT / 'skills').glob('*/SKILL.md')]})
        if path == '/api/jobs':
            with LOCK:
                for jid, process in list(WORKERS.items()):
                    if process.poll() is not None:
                        job = read_job(jid)
                        if job['status'] not in FINISHED:
                            job.update(status='Bị gián đoạn', message='Worker đã dừng. Kiểm tra tài sản và lịch sử API trước khi tạo lại.'); write_job(job)
                        del WORKERS[jid]
            return self.reply(200, jobs()[:30])
        if path == '/api/series':
            all_jobs = jobs(); result = []
            for job in all_jobs:
                if job.get('kind') == 'series':
                    episodes = [{k: ep.get(k) for k in ('id','title','episode_number','status','message','video')} for ep in all_jobs if ep.get('series_id') == job['id']]
                    result.append({**job, 'episode_jobs': episodes})
            return self.reply(200, result)
        upload = re.fullmatch(r'/uploads/([0-9a-f]{32})\.png', path)
        if upload:
            target = ROOT/'data'/'uploads'/(upload.group(1)+'.png')
            if target.is_file(): return self.media(target, 'image/png')
        detail = re.fullmatch(r'/api/jobs/([0-9a-f]{32})', path)
        if detail:
            try: return self.reply(200, read_job(detail.group(1)))
            except (ValueError, OSError): return self.reply(404, {'error':'Không tìm thấy dự án'})
        match = re.fullmatch(r'/media/([0-9a-f]{32})/(episode\.(?:mp4|srt|vtt)|part-\d{3}\.(?:mp4|srt|vtt)|reference-[A-Za-z0-9_-]{1,40}\.png|product(?:-source)?\.png|series-bible\.json|review_report\.json|cut_plan\.json|api-ledger\.jsonl)', path)
        if match:
            jid, name = match.groups(); work = WORK / jid
            base = work if name.startswith(('reference-', 'product')) or name.endswith(('.json', '.jsonl')) else work / 'output' / '001'
            target = base / ('shorts' if name.startswith('part-') else '') / name
            if target.is_file():
                kind = {'.mp4': 'video/mp4', '.png': 'image/png', '.vtt': 'text/vtt; charset=utf-8'}.get(target.suffix, 'text/plain; charset=utf-8')
                return self.media(target, kind)
        return self.reply(404, {'error': 'Không tìm thấy'})

    def do_POST(self):
        try:
            origin = self.headers.get('Origin')
            if origin and urlparse(origin).netloc != self.headers.get('Host'):
                return self.reply(403, {'error': 'Nguồn không hợp lệ'})
            if self.path == '/api/uploads':
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= projects.MAX_UPLOAD: raise ValueError('Ảnh tối đa 10 MB.')
                if self.headers.get('Content-Type') not in ('image/png', 'image/jpeg'): raise ValueError('Chỉ nhận PNG/JPEG.')
                return self.reply(201, projects.normalize_upload(self.rfile.read(length), ROOT/'data'/'uploads'))
            episode_route = re.fullmatch(r'/api/series/([0-9a-f]{32})/episodes', self.path)
            if episode_route:
                length = int(self.headers.get('Content-Length','0'))
                if not 0 < length <= 1000: raise ValueError('Dữ liệu không hợp lệ.')
                options = json.loads(self.rfile.read(length))
                if not isinstance(options, dict) or type(options.get('retry', False)) is not bool: raise ValueError('Lựa chọn không hợp lệ.')
                with LOCK:
                    job = next_episode(read_job(episode_route.group(1)), options.get('retry', False))
                    start_job(job)
                return self.reply(201, job)
            match = re.fullmatch(r'/api/jobs/([0-9a-f]{32})/approve', self.path)
            if match:
                with LOCK:
                    jid = match.group(1); job = read_job(jid); work = WORK / jid
                    if job.get('status') != 'Chờ duyệt': raise ValueError('Dự án chưa sẵn sàng để duyệt.')
                    quality = job.get('review', {}).get('quality', {})
                    if quality.get('failures') or any(c.get('failures') for c in quality.get('clips', [])):
                        raise ValueError('Cần sửa lỗi chất lượng trước khi duyệt.')
                    if job.get('kind') == 'product':
                        files = [work/'product.png', work/'product-source.png', work/'visual_manifest.json']
                    elif job.get('kind') == 'series':
                        files = [work/'series-bible.json'] + list(work.glob('reference-*.png'))
                    else:
                        files = list((work / 'output' / '001').glob('episode.*')) + list((work / 'output' / '001' / 'shorts').glob('part-*'))
                        if not (work / 'output' / '001' / 'episode.mp4').is_file(): raise ValueError('Thiếu video.')
                    if any(not p.is_file() for p in files): raise ValueError('Thiếu tài sản cần duyệt.')
                    files += [p for p in (work / 'review_report.json', work / 'storyboard.json', work / 'cut_plan.json') if p.is_file()]
                    job.update(status='Đã duyệt', approved_at=time.time(), approval_hashes={str(p.relative_to(work)).replace('\\', '/'): movie.digest(p) for p in files})
                    write_job(job)
                return self.reply(200, job)
            if self.path != '/api/jobs': return self.reply(404, {'error': 'Không tìm thấy'})
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 20000: raise ValueError('Dữ liệu không hợp lệ')
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict): raise ValueError('Dữ liệu phải là JSON object.')
            title = str(data.get('title', '')).strip(); brief = str(data.get('brief', '')).strip()
            if not title or not brief: raise ValueError('Hãy nhập tiêu đề và nội dung video.')
            options = projects.job_options(data, ROOT/'data'/'uploads')
            providers.validate_choices({**data, **options})
            if not movie.binary('ffmpeg') or not movie.binary('ffprobe'): raise ValueError('Chưa cài FFmpeg và FFprobe')
            with LOCK:
                if any(j.get('status') not in FINISHED for j in jobs()): raise ValueError('Studio đang tạo một video. Chờ hoàn tất để tránh tăng chi phí đồng thời.')
                jid = uuid.uuid4().hex
                job = {'id': jid, 'created': time.time(), 'title': title[:200], 'brief': brief[:5000], 'format': options['format'],
                       'category': str(data.get('category', 'Khác'))[:100], 'status': 'Đang chờ', 'message': 'Đang khởi động.'}
                job.update(options)
                job.update({field: data.get(field) for field in ('text_provider', 'image_provider', 'voice_provider')})
                if options['kind'] == 'product':
                    work = WORK/jid; work.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ROOT/'data'/'uploads'/(options['upload_id']+'.png'), work/'product-source.png')
                start_job(job)
            return self.reply(201, job)
        except (ValueError, TypeError, FileNotFoundError) as exc:
            return self.reply(400, {'error': str(exc)})


if __name__ == '__main__':
    recover()
    ThreadingHTTPServer((os.getenv('HOST', '127.0.0.1'), int(os.getenv('PORT', '8000'))), Handler).serve_forever()
