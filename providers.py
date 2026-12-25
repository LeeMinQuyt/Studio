"""Server-side provider adapters. Never send credentials or raw HTTP errors to clients."""
import base64
import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def setting(name, default=''):
    value = os.getenv(name)
    if value:
        return value
    path = ROOT / '.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            key, sep, val = line.partition('=')
            if sep and key.strip() == name:
                return val.strip().strip('\"\'')
    return default


def secret(name):
    value = setting(name)
    if not value or value.startswith(('YOUR_', 'REPLACE_')):
        raise ValueError('Cần cấu hình ' + name + ' trong .env rồi khởi động lại Studio.')
    return value


def configured(name):
    try:
        secret(name)
        return True
    except ValueError:
        return False


def validate_choices(job):
    choices = {'text_provider': ('gemini', 'openai'), 'image_provider': ('gemini', 'openai'),
               'voice_provider': ('elevenlabs', 'gemini')}
    if job.get('kind') == 'product':
        choices.pop('voice_provider')
    for field, allowed in choices.items():
        if job.get(field) not in allowed:
            raise ValueError('Nhà cung cấp không hợp lệ: ' + field)
        secret(job[field].upper() + '_API_KEY')
    if job.get('kind') == 'product':
        return
    # Gemini speech is aligned against its actual waveform through ElevenLabs.
    secret('ELEVENLABS_API_KEY')
    if job['voice_provider'] == 'elevenlabs':
        voice = job.get('narrator_voice') or job.get('provider_config', {}).get('ELEVENLABS_VOICE_ID') or secret('ELEVENLABS_VOICE_ID')
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', voice):
            raise ValueError('ELEVENLABS_VOICE_ID không hợp lệ')


def multipart(fields, files):
    boundary = 'studio' + uuid.uuid4().hex
    body = bytearray()
    for name, value in fields.items():
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    for name, path, mime in files:
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="asset{path.suffix}"\r\nContent-Type: {mime}\r\n\r\n'.encode())
        body.extend(path.read_bytes())
        body.extend(b'\r\n')
    body.extend(f'--{boundary}--\r\n'.encode())
    return bytes(body), 'multipart/form-data; boundary=' + boundary


MODEL_DEFAULTS = {'OPENAI_TEXT_MODEL': 'gpt-6.3-astra', 'OPENAI_IMAGE_MODEL': 'gpt-image-2.5-flare',
                  'GEMINI_TEXT_MODEL': 'gemini-3.1-flash-lite', 'GEMINI_IMAGE_MODEL': 'gemini-3.1-flash-lite-image',
                  'GEMINI_TTS_MODEL': 'gemini-3.8-flash-lite-tts', 'GEMINI_VOICE': 'Kore',
                  'ELEVENLABS_MODEL': 'eleven_flash_v2_5', 'ELEVENLABS_VOICE_ID': ''}


def snapshot_config():
    return {name: setting(name, default) for name, default in MODEL_DEFAULTS.items()}


class Providers:
    def __init__(self, work, config=None):
        self.work = Path(work)
        self.calls = 0
        self.config = config or {}

    def setting(self, name, default=''):
        return self.config.get(name, setting(name, default))

    def request(self, provider, endpoint, payload, model='', content_type='application/json'):
        self.calls += 1
        if self.calls > 100:
            raise ValueError('Đã chạm giới hạn 100 yêu cầu API của dự án/tập phim.')
        host = {'gemini': 'https://generativelanguage.googleapis.com/v1beta/',
                'openai': 'https://api.openai.com/v1/', 'elevenlabs': 'https://api.elevenlabs.io/v1/'}[provider]
        key = secret(provider.upper() + '_API_KEY')
        headers = {'Content-Type': content_type}
        headers.update({'Authorization': 'Bearer ' + key} if provider == 'openai' else
                       {'x-goog-api-key' if provider == 'gemini' else 'xi-api-key': key})
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        entry = {'provider': provider, 'operation': endpoint.split('?')[0], 'model': model,
                 'call_id': uuid.uuid4().hex, 'started': time.time(), 'cost_usd': None, 'cost_status': 'unknown', 'status': 'started'}
        self.record(entry)
        # Do not replay ambiguous timeouts/5xx: the provider may already have billed the request.
        for attempt in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(host + endpoint, data=body, headers=headers), timeout=300) as response:
                    result = json.load(response)
                    entry.update(status='completed', usage=result.get('usage', {}), request_id=response.headers.get('x-request-id'))
                    self.record(entry)
                    return result
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < 2:
                    time.sleep(min(10, 2 ** (attempt + 1)))
                    continue
                entry.update(status='failed', http_status=exc.code)
                self.record(entry)
                raise ValueError(f'{provider}: HTTP {exc.code}. Kiểm tra quyền model, key và hạn mức; không tự tạo lại.') from None
            except (urllib.error.URLError, TimeoutError, OSError):
                entry.update(status='unknown')
                self.record(entry)
                raise ValueError(f'{provider}: mất kết nối/timeout; kiểm tra lịch sử thanh toán trước khi tạo lại.') from None

    def record(self, entry):
        with (self.work / 'api-ledger.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(entry, ensure_ascii=False) + '\n')

    def gemini(self, model, input_data, response_format):
        return self.request('gemini', 'interactions', {'model': model, 'input': input_data,
                            'response_format': response_format}, model)

    def text(self, provider, prompt, images=()):
        if provider == 'openai':
            model = self.setting('OPENAI_TEXT_MODEL', 'gpt-6.3-astra')
            content = [{'type': 'input_text', 'text': prompt}]
            content += [{'type': 'input_image', 'image_url': data_url(p)} for p in images]
            result = self.request(provider, 'responses', {'model': model, 'store': False,
                'input': [{'role': 'user', 'content': content}], 'text': {'format': {'type': 'json_object'}}}, model)
            text = ''.join(p.get('text', '') for out in result.get('output', [])
                           for p in out.get('content', []) if p.get('type') == 'output_text')
        else:
            model = self.setting('GEMINI_TEXT_MODEL', 'gemini-3.1-flash-lite')
            content = [{'type': 'text', 'text': prompt}] + [gemini_image(p) for p in images]
            result = self.gemini(model, [{'type': 'user_input', 'content': content}], {'type': 'text', 'mime_type': 'application/json'})
            text = ''.join(p.get('text', '') for out in result.get('steps', []) if out.get('type') == 'model_output'
                           for p in out.get('content', []) if p.get('type') == 'text')
        try:
            value = json.loads(text)
            if not isinstance(value, dict):
                raise ValueError()
            return value
        except (ValueError, TypeError):
            raise ValueError(provider + ': kết quả JSON không hợp lệ; đã dừng trước bước tiếp theo.') from None

    def image(self, provider, prompt, target, references=(), portrait=True, aspect=None):
        aspect = aspect or ('9:16' if portrait else '16:9')
        if aspect not in ('9:16', '16:9', '1:1'):
            raise ValueError('Tỷ lệ ảnh không hợp lệ.')
        if provider == 'openai':
            model = self.setting('OPENAI_IMAGE_MODEL', 'gpt-image-2.5-flare')
            payload = {'model': model, 'prompt': prompt, 'size': {'9:16':'1024x1536','16:9':'1536x1024','1:1':'1024x1024'}[aspect], 'quality': 'low', 'output_format': 'png'}
            if references:
                body, kind = multipart(payload, [('image[]', p, 'image/png') for p in references])
                result = self.request(provider, 'images/edits', body, model, kind)
            else:
                result = self.request(provider, 'images/generations', payload, model)
            raw = base64.b64decode(result['data'][0]['b64_json'], validate=True)
        else:
            model = self.setting('GEMINI_IMAGE_MODEL', 'gemini-3.1-flash-lite-image')
            content = [{'type': 'text', 'text': prompt}] + [gemini_image(p) for p in references]
            result = self.gemini(model, [{'type': 'user_input', 'content': content}],
                {'type': 'image', 'mime_type': 'image/png', 'aspect_ratio': aspect, 'image_size': '1K'})
            raw = gemini_bytes(result, 'image')
        if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError('API không trả ảnh PNG hợp lệ.')
        target.write_bytes(raw)
        return model

    def speech(self, provider, text, target, voice_id=None):
        if provider == 'elevenlabs':
            model = self.setting('ELEVENLABS_MODEL', 'eleven_flash_v2_5')
            voice = voice_id or self.setting('ELEVENLABS_VOICE_ID') or secret('ELEVENLABS_VOICE_ID')
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', voice): raise ValueError('Mã giọng không hợp lệ.')
            result = self.request(provider, 'text-to-speech/' + voice + '/with-timestamps',
                                  {'text': text, 'model_id': model, 'language_code': 'vi'}, model)
            target.write_bytes(base64.b64decode(result['audio_base64'], validate=True))
            a = result.get('normalized_alignment') or result.get('alignment')
            if not a:
                raise ValueError('ElevenLabs thiếu timestamp; chưa thể tạo phụ đề khớp giọng.')
            chars = a['characters']; starts = a['character_start_times_seconds']; ends = a['character_end_times_seconds']
            if not len(chars) == len(starts) == len(ends):
                raise ValueError('Timestamp ElevenLabs không đồng nhất.')
            words, current = [], None
            for char, start, end in zip(chars, starts, ends):
                if char.isspace():
                    if current: words.append(current); current = None
                elif current:
                    current['text'] += char; current['end'] = end
                else:
                    current = {'text': char, 'start': start, 'end': end}
            if current: words.append(current)
            return words, 'elevenlabs-tts-timestamps'
        model = self.setting('GEMINI_TTS_MODEL', 'gemini-3.8-flash-lite-tts')
        result = self.request('gemini', 'interactions', {'model': model,
            'input': [{'type': 'user_input', 'content': [{'type': 'text', 'text': text,
                'annotations': [{'type': 'speech_metadata', 'style': 'natural Vietnamese narration'}]}]}],
            'response_format': {'type': 'audio'}, 'generation_config': {'speech_config': [{'voice': voice_id or self.setting('GEMINI_VOICE', 'Kore')}]}}, model)
        target.write_bytes(gemini_bytes(result, 'audio'))
        body, kind = multipart({'text': text}, [('file', target, 'audio/wav')])
        alignment = self.request('elevenlabs', 'forced-alignment', body, 'forced-alignment', kind)
        return alignment['words'], 'elevenlabs-forced-alignment'


def data_url(path):
    return 'data:image/png;base64,' + base64.b64encode(path.read_bytes()).decode()


def gemini_image(path):
    return {'type': 'image', 'data': base64.b64encode(path.read_bytes()).decode(), 'mime_type': 'image/png'}


def gemini_bytes(result, kind):
    for step in reversed(result.get('steps', [])):
        if step.get('type') == 'model_output':
            for part in step.get('content', []):
                if part.get('type') == kind and part.get('data'):
                    return base64.b64decode(part['data'], validate=True)
    raise ValueError('Gemini thiếu dữ liệu ' + kind)
