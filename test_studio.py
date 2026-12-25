import base64
import json
import math
import unittest
import threading
import urllib.request
import urllib.error
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import providers
import studio_pipeline as pipeline
import server


class TimelineTests(unittest.TestCase):
    def test_cut_only_contiguous_complete_scenes_within_limit(self):
        scenes = [{'scene_id': str(i), 'start': i*23, 'end': (i+1)*23} for i in range(4)]
        proposals = [{'scene_ids': ids, 'title': 'T', 'selection_reason': 'Trọn ý'} for ids in
                     [['0','1'], ['0','2'], ['0','1','2'], ['3'], ['missing'], ['1','0'], ['0','1']]]
        cuts = pipeline.content_cuts(scenes, proposals)
        self.assertEqual([(c['start_s'], c['end_s']) for c in cuts], [(0,46),(69,92)])

    def test_word_timing_keeps_real_pauses_and_rebases(self):
        words = [{'text': 'Xin', 'start': .3, 'end': .5}, {'text': 'chào.', 'start': .6, 'end': 1},
                 {'text': 'Bạn!', 'start': 2.3, 'end': 2.8}]
        cues = pipeline.cues_from_words(words, 3)
        self.assertEqual(cues[1]['start'], 2.3)
        shifted = pipeline.rebase_cues(cues, 2, 3)
        self.assertAlmostEqual(shifted[0]['start'], .3)
        self.assertEqual(shifted[0]['text'], 'Bạn!')

    def test_invalid_alignment_never_becomes_estimated(self):
        for words in ([], [{'text': 'x', 'start': 0, 'end': math.nan}],
                      [{'text': 'x', 'start': 1, 'end': 4}],
                      [{'text': 'x', 'start': 1, 'end': 2}, {'text': 'y', 'start': .5, 'end': 1}]):
            with self.assertRaises(ValueError): pipeline.cues_from_words(words, 3)

    def test_missing_character_is_rejected_before_generation(self):
        with self.assertRaises(ValueError):
            pipeline.validate_story({'characters': [], 'scenes': [{'caption':'x', 'image_prompt':'x', 'beat_id':'a', 'character_ids':['unknown']}]})

    def test_subtitles_export_clip_zero_based_vtt_and_srt(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / 'part-000.mp4'
            pipeline.subtitles(target, pipeline.rebase_cues([{'start': 23.5, 'end': 25, 'text': 'Xin chào'}], 23, 26))
            self.assertIn('00:00:00,500 --> 00:00:02,000', target.with_suffix('.srt').read_text(encoding='utf-8'))
            self.assertIn('WEBVTT', target.with_suffix('.vtt').read_text(encoding='utf-8'))


class ProviderTests(unittest.TestCase):
    def test_elevenlabs_uses_character_timestamps(self):
        with TemporaryDirectory() as folder, patch.object(providers, 'secret', return_value='voice-id'):
            api = providers.Providers(folder)
            result = {'audio_base64': base64.b64encode(b'audio').decode(), 'alignment': {
                'characters': list('Hi there'), 'character_start_times_seconds': [x*.1 for x in range(8)],
                'character_end_times_seconds': [(x+1)*.1 for x in range(8)]}}
            with patch.object(api, 'request', return_value=result) as request:
                words, source = api.speech('elevenlabs', 'Hi there', Path(folder)/'speech.mp3')
                self.assertEqual(words[1]['text'], 'there')
                self.assertAlmostEqual(words[1]['start'], .3)
                self.assertEqual(source, 'elevenlabs-tts-timestamps')
                self.assertIn('/with-timestamps', request.call_args.args[1])

    def test_openai_edit_sends_actual_reference_bytes(self):
        with TemporaryDirectory() as folder:
            ref = Path(folder)/'ref.png'; ref.write_bytes(b'actual-reference-image')
            api = providers.Providers(folder)
            with patch.object(api, 'request', return_value={'data':[{'b64_json':base64.b64encode(b'\x89PNG\r\n\x1a\nresult').decode()}]}) as call:
                api.image('openai', 'scene', Path(folder)/'out.png', [ref])
                self.assertEqual(call.call_args.args[1], 'images/edits')
                self.assertIn(b'actual-reference-image', call.call_args.args[2])

    def test_timeout_not_replayed_and_ledger_has_no_key(self):
        with TemporaryDirectory() as folder, patch.object(providers, 'secret', return_value='SECRET-KEY'), \
                patch('urllib.request.urlopen', side_effect=TimeoutError) as call:
            api = providers.Providers(folder)
            with self.assertRaises(ValueError): api.request('openai','responses',{'model':'test'})
            self.assertEqual(call.call_count, 1)
            ledger = (Path(folder)/'api-ledger.jsonl').read_text()
            self.assertNotIn('SECRET-KEY', ledger)
            self.assertIsNone(json.loads(ledger.splitlines()[-1])['cost_usd'])


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        base = Path(self.temp.name)
        (base/'jobs').mkdir(); (base/'work').mkdir()
        self.patches = [patch.object(server, 'JOBS', base/'jobs'), patch.object(server, 'WORK', base/'work'), patch.object(server, 'ROOT', base)]
        for p in self.patches: p.start()
        self.http = server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        self.thread = threading.Thread(target=self.http.serve_forever,daemon=True); self.thread.start()
        self.url = 'http://127.0.0.1:' + str(self.http.server_port)

    def tearDown(self):
        self.http.shutdown(); self.http.server_close(); self.thread.join()
        for p in self.patches: p.stop()
        self.temp.cleanup()

    def post(self, path, body):
        request = urllib.request.Request(self.url+path, data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        return urllib.request.urlopen(request, timeout=3)

    def test_missing_key_does_not_create_job_or_worker(self):
        with patch.object(providers,'secret',side_effect=ValueError('Cần key')), patch.object(server.subprocess,'Popen') as spawn:
            with self.assertRaises(urllib.error.HTTPError) as error:
                self.post('/api/jobs',{'title':'t','brief':'b','format':'short','text_provider':'gemini','image_provider':'gemini','voice_provider':'elevenlabs'})
            self.assertEqual(error.exception.code,400)
            self.assertFalse(list(server.JOBS.glob('*.json')))
            spawn.assert_not_called()

    def test_approval_binds_media_subtitles_and_review_and_range_streams(self):
        jid = 'a'*32; work = server.WORK/jid; output = work/'output/001'; output.mkdir(parents=True)
        (output/'episode.mp4').write_bytes(b'0123456789'); (output/'episode.srt').write_text('subtitle')
        (work/'review_report.json').write_text('{}')
        server.write_job({'id':jid,'status':'Chờ duyệt','review':{'quality':{'failures':[]}}})
        with self.post('/api/jobs/'+jid+'/approve',{}) as response: result = json.load(response)
        self.assertEqual(result['status'],'Đã duyệt')
        self.assertIn('output/001/episode.srt',result['approval_hashes'])
        self.assertIn('review_report.json',result['approval_hashes'])
        request = urllib.request.Request(self.url+'/media/'+jid+'/episode.mp4',headers={'Range':'bytes=2-5'})
        with urllib.request.urlopen(request,timeout=3) as response:
            self.assertEqual(response.status,206); self.assertEqual(response.read(),b'2345')

    def test_quality_failure_blocks_approval(self):
        jid = 'b'*32
        server.write_job({'id':jid,'status':'Chờ duyệt','review':{'quality':{'failures':['broken audio']}}})
        with self.assertRaises(urllib.error.HTTPError) as error: self.post('/api/jobs/'+jid+'/approve',{})
        self.assertEqual(error.exception.code,400)
        self.assertEqual(server.read_job(jid)['status'],'Chờ duyệt')

    def test_product_route_preserves_uploaded_source_without_voice_key(self):
        uploads=server.ROOT/'data/uploads';uploads.mkdir(parents=True)
        uid='f'*32;(uploads/(uid+'.png')).write_bytes(b'product-reference')
        with patch.object(providers,'secret',return_value='key'),patch.object(server.movie,'binary',return_value='ffmpeg'),patch.object(server.subprocess,'Popen'):
            with self.post('/api/jobs',{'kind':'product','title':'Soap','brief':'Studio','upload_id':uid,'aspect':'1:1','style':'studio','text_provider':'openai','image_provider':'openai'}) as response:
                job=json.load(response)
        self.assertEqual(job['format'],'image')
        self.assertEqual((server.WORK/job['id']/'product-source.png').read_bytes(),b'product-reference')

    def test_series_route_freezes_cast_voice_config_and_supports_approval(self):
        with patch.object(providers,'secret',return_value='key'),patch.object(server.movie,'binary',return_value='ffmpeg'),patch.object(server.subprocess,'Popen'):
            with self.post('/api/jobs',{'kind':'series','title':'Drama','brief':'Village','episode_count':4,'duration_minutes':5,
                    'text_provider':'openai','image_provider':'openai','voice_provider':'elevenlabs','narrator_voice':'narrator','character_voices':['actor']}) as response:
                job=json.load(response)
        self.assertEqual(job['provider_config']['ELEVENLABS_VOICE_ID'],'narrator')
        self.assertEqual(job['episode_count'],4)
        work=server.WORK/job['id'];work.mkdir(parents=True);(work/'series-bible.json').write_text('{}');(work/'reference-cast.png').write_bytes(b'reference')
        job['status']='Chờ duyệt';server.write_job(job)
        with self.post('/api/jobs/'+job['id']+'/approve',{}) as response: approved=json.load(response)
        self.assertIn('reference-cast.png',approved['approval_hashes'])
        self.assertIn('series-bible.json',approved['approval_hashes'])


class MediaIntegrationTests(unittest.TestCase):
    @unittest.skipUnless(pipeline.movie.binary('ffmpeg'), 'FFmpeg required; run inside Studio Docker')
    def test_real_render_split_subtitles_and_qc_with_fake_paid_providers(self):
        with TemporaryDirectory() as folder:
            work = Path(folder)
            # Non-musical noise fixture, not generated speech; this tests the media pipeline only.
            pipeline.command(['-f','lavfi','-i','color=c=blue:s=640x360','-frames:v','1',str(work/'fixture.png')])
            pipeline.command(['-f','lavfi','-i','anoisesrc=d=1.2:a=0.03:r=48000',str(work/'fixture.wav')])
            states = []

            class FakeProviders:
                calls = 0
                def __init__(self, path): pass
                def text(self, provider, prompt, images=()):
                    self.calls += 1
                    if 'Lập JSON storyboard' in prompt:
                        return {'title':'Test','description':'Test','characters':[{'character_id':'mai','appearance':'blue shirt'}],
                                'scenes':[{'caption':'Xin chào.', 'image_prompt':'blue room','beat_id':str(i),'character_ids':['mai']} for i in range(3)]}
                    if 'Rà VĂN BẢN' in prompt: return {'blocked':False,'findings':[]}
                    if images: return {'needs_revision':False,'findings':[]}
                    return {'clips':[{'scene_ids':['scene-002','scene-003'],'title':'Trọn ý','selection_reason':'Hai cảnh kết thúc câu chuyện'}]}
                def image(self, provider, prompt, target, references=(), portrait=True):
                    target.write_bytes((work/'fixture.png').read_bytes()); return 'fake'
                def speech(self, provider, text, target):
                    target.write_bytes((work/'fixture.wav').read_bytes())
                    return [{'text':'Xin','start':.1,'end':.4},{'text':'chào.','start':.5,'end':1}], 'test-fixture'

            job = {'title':'Test','brief':'Test','category':'Test','format':'long','text_provider':'gemini','image_provider':'gemini','voice_provider':'gemini'}
            with patch.object(pipeline, 'Providers', FakeProviders): pipeline.produce(job, work, lambda **fields: states.append(fields))
            final = states[-1]
            self.assertEqual(final['status'], 'Chờ duyệt', final)
            self.assertEqual(final['clips'], ['part-000.mp4'])
            self.assertFalse(final['review']['quality']['failures'])
            self.assertFalse(final['review']['quality']['clips'][0]['failures'])
            self.assertAlmostEqual(final['cut_plan'][0]['start_s'], 1.4)
            srt = (work/'output/001/shorts/part-000.srt').read_text(encoding='utf-8')
            self.assertIn('00:00:00,100', srt)
            self.assertEqual(pipeline.probe(work/'output/001/shorts/part-000.mp4')['streams'][0]['width'],720)


if __name__ == '__main__': unittest.main()
