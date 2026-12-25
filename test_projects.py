import base64
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import movie
import projects
import providers
import server
import studio_pipeline as pipeline


class ProjectTests(unittest.TestCase):
    def test_product_validation_needs_no_speech_key(self):
        calls = []
        with patch.object(providers, 'secret', side_effect=lambda name: calls.append(name) or 'key'):
            providers.validate_choices({'kind':'product','text_provider':'openai','image_provider':'gemini'})
        self.assertEqual(calls, ['OPENAI_API_KEY','GEMINI_API_KEY'])

    def test_series_limits_and_voice_snapshot(self):
        with TemporaryDirectory() as folder, patch.object(projects, 'snapshot_config', return_value={'ELEVENLABS_VOICE_ID':'old', 'GEMINI_VOICE':'Kore'}):
            data = {'kind':'series','episode_count':3,'duration_minutes':5,'voice_provider':'elevenlabs','narrator_voice':'fixed-voice','character_voices':['actor-one','']}
            options = projects.job_options(data, Path(folder))
            self.assertEqual(options['provider_config']['ELEVENLABS_VOICE_ID'],'fixed-voice')
            self.assertEqual(options['character_voices'],['actor-one','fixed-voice'])
            for bad in (0,25,True,2.5):
                with self.assertRaises(ValueError): projects.job_options({**data,'episode_count':bad},Path(folder))
            with self.assertRaises(ValueError): projects.job_options({**data,'duration_minutes':11},Path(folder))
            with self.assertRaises(ValueError): projects.job_options({**data,'character_voices':['../secret']},Path(folder))

    def test_fake_image_and_upload_path_rejected(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for raw in (b'<svg></svg>', b'executable', b''):
                with self.assertRaises(ValueError): projects.normalize_upload(raw,root)
            with self.assertRaises(ValueError): projects.job_options({'kind':'product','upload_id':'../../.env'},root)
            with self.assertRaises(ValueError): projects.job_options({'kind':'product','upload_id':'a'*32},root)

    def test_voice_override_uses_frozen_model(self):
        with TemporaryDirectory() as folder:
            api = providers.Providers(folder, {'ELEVENLABS_MODEL':'saved-model','ELEVENLABS_VOICE_ID':'narrator'})
            response = {'audio_base64':base64.b64encode(b'audio').decode(), 'alignment':{'characters':['A'], 'character_start_times_seconds':[0], 'character_end_times_seconds':[1]}}
            with patch.object(api,'request',return_value=response) as call:
                api.speech('elevenlabs','A',Path(folder)/'speech.mp3',voice_id='actor-one')
            self.assertIn('/actor-one/',call.call_args.args[1])
            self.assertEqual(call.call_args.args[2]['model_id'],'saved-model')

    def test_next_episode_requires_approval_reuses_context_and_rejects_tampering(self):
        with TemporaryDirectory() as folder:
            root=Path(folder); jobs=root/'jobs'; jobs.mkdir(); work=root/'work'; work.mkdir()
            sid='c'*32; sw=work/sid; sw.mkdir(); ref=sw/'reference-mai.png';ref.write_bytes(b'reference')
            bible={'characters':[{'character_id':'mai','appearance':'fixed'}],'setting':'village',
                   'voice_profiles':{'narrator':'voice','mai':'actor'},'reference_hashes':{ref.name:movie.digest(ref)},
                   'episodes':[{'number':1,'title':'One','outline':'first'},{'number':2,'title':'Two','outline':'second'}]}
            pipeline.save(sw/'series-bible.json',bible)
            series={'id':sid,'kind':'series','status':'Đã duyệt','episode_count':2,'duration_minutes':3,'title':'Series','category':'Drama',
                    'text_provider':'gemini','image_provider':'gemini','voice_provider':'elevenlabs','provider_config':{'ELEVENLABS_VOICE_ID':'voice'},
                    'approval_hashes':{p.name:movie.digest(p) for p in (ref,sw/'series-bible.json')}}
            with patch.object(server,'JOBS',jobs),patch.object(server,'WORK',work),patch.object(providers,'validate_choices'):
                first=server.next_episode(series)
                self.assertEqual(first['episode_number'],1)
                self.assertEqual(first['series_bible']['voice_profiles']['mai'],'actor')
                server.write_job(first)
                with self.assertRaises(ValueError): server.next_episode(series)
                first['status']='Lỗi';server.write_job(first)
                with self.assertRaises(ValueError): server.next_episode(series)
                self.assertEqual(server.next_episode(series,retry=True)['episode_number'],1)
                ew=work/first['id'];ew.mkdir();pipeline.save(ew/'storyboard.json',{'summary':'Mai found the letter','scenes':[]})
                first.update(status='Đã duyệt',approval_hashes={'storyboard.json':movie.digest(ew/'storyboard.json')});server.write_job(first)
                second=server.next_episode(series)
                self.assertEqual(second['episode_number'],2)
                self.assertEqual(second['previous_episodes'][0]['summary'],'Mai found the letter')
                ref.write_bytes(b'tampered')
                with self.assertRaises(ValueError): server.next_episode(series)


@unittest.skipUnless(movie.binary('ffmpeg'), 'Run media tests inside Docker')
class ProjectMediaTests(unittest.TestCase):
    def test_upload_decodes_real_png_strips_metadata_and_rejects_truncated_data(self):
        with TemporaryDirectory() as folder:
            root=Path(folder); source=root/'source.png'
            pipeline.command(['-f','lavfi','-i','color=c=green:s=320x240','-frames:v','1',str(source)])
            result=projects.normalize_upload(source.read_bytes(),root/'uploads')
            target=root/'uploads'/(result['upload_id']+'.png')
            self.assertTrue(target.is_file());self.assertEqual(movie.digest(target),result['sha256'])
            with self.assertRaises(ValueError): projects.normalize_upload(b'\x89PNG\r\n\x1a\nbroken',root/'uploads')
            self.assertFalse(list((root/'uploads').glob('*.incoming')))

    def test_product_keeps_source_and_generates_reviewable_exact_size(self):
        with TemporaryDirectory() as folder:
            root=Path(folder);source=root/'product-source.png'
            pipeline.command(['-f','lavfi','-i','color=c=red:s=320x240','-frames:v','1',str(source)])
            source_hash=movie.digest(source); states=[]; api=providers.Providers(root)
            def image(provider,prompt,target,references,aspect):
                self.assertEqual(movie.digest(references[0]),source_hash)
                self.assertEqual(aspect,'1:1');target.write_bytes(source.read_bytes());return 'fake-image-model'
            with patch.object(projects,'Providers',return_value=api),patch.object(api,'image',side_effect=image),patch.object(api,'text',side_effect=[{'blocked':False,'findings':[]},{'needs_revision':False,'findings':[]}]):
                projects.product({'text_provider':'gemini','image_provider':'openai','title':'Product','brief':'Studio','aspect':'1:1','style':'studio'},root,lambda **s:states.append(s))
            self.assertEqual(states[-1]['status'],'Chờ duyệt');self.assertEqual(movie.digest(source),source_hash)
            output=pipeline.probe(root/'product.png')['streams'][0]
            self.assertEqual((output['width'],output['height']),(1080,1080))

    def test_two_episodes_share_reference_voices_and_previous_summary(self):
        with TemporaryDirectory() as folder:
            root=Path(folder);sw=root/('d'*32);sw.mkdir()
            pipeline.command(['-f','lavfi','-i','color=c=blue:s=640x360','-frames:v','1',str(root/'fixture.png')])
            pipeline.command(['-f','lavfi','-i','anoisesrc=d=1.2:a=0.03:r=48000',str(root/'fixture.wav')])
            voices=[];references=[];prompts=[]
            class FakeAPI:
                calls=0
                def __init__(self,work,config=None): self.work=work
                def text(self,provider,prompt,images=()):
                    prompts.append(prompt)
                    if 'Lập hồ sơ bộ phim nguyên bản' in prompt:
                        return {'setting':'blue village','characters':[{'character_id':'mai','name':'Mai','appearance':'blue shirt'}],
                                'episodes':[{'title':'One','outline':'A letter'},{'title':'Two','outline':'A reply'}]}
                    if 'Lập JSON storyboard' in prompt:
                        return {'summary':'Mai reads the letter','characters':[], 'scenes':[{'caption':'Xin chào.','image_prompt':'room','beat_id':'a','character_ids':['mai'],'speaker_id':'mai'}]}
                    if 'Rà hồ sơ trước sản xuất' in prompt or 'Rà VĂN BẢN' in prompt: return {'blocked':False,'findings':[]}
                    if images:return {'needs_revision':False,'findings':[]}
                    return {'clips':[{'scene_ids':['scene-001'],'title':'Letter','selection_reason':'Complete thought'}]}
                def image(self,provider,prompt,target,refs=(),portrait=True):
                    references.append([movie.digest(p) for p in refs]);target.write_bytes((root/'fixture.png').read_bytes());return 'fake'
                def speech(self,provider,text,target,voice_id=None):
                    voices.append(voice_id);target.write_bytes((root/'fixture.wav').read_bytes())
                    return [{'text':'Xin','start':.1,'end':.4},{'text':'chào.','start':.5,'end':1}],'fake'
            series={'title':'Letters','brief':'Letters','category':'Drama','episode_count':2,'duration_minutes':2,'text_provider':'gemini','image_provider':'gemini',
                    'voice_provider':'gemini','narrator_voice':'Kore','character_voices':['Aoede'],'provider_config':{'GEMINI_IMAGE_MODEL':'fixed-image'}}
            states=[]
            with patch.object(projects,'Providers',FakeAPI): projects.prepare_series(series,sw,lambda **s:states.append(s))
            bible=states[-1]['bible'];ref_hash=movie.digest(sw/'reference-mai.png')
            previous=[]
            for number in (1,2):
                work=root/(str(number)*32);work.mkdir();states=[]
                job={**series,'kind':'episode','series_id':sw.name,'series_bible':bible,'previous_episodes':previous,'episode_number':number,'format':'long'}
                with patch.object(pipeline,'Providers',FakeAPI):pipeline.produce(job,work,lambda **s:states.append(s))
                self.assertEqual(states[-1]['status'],'Chờ duyệt')
                self.assertEqual(movie.digest(work/'reference-mai.png'),ref_hash)
                story=json.loads((work/'storyboard.json').read_text());self.assertEqual(story['scenes'][0]['voice_id'],'Aoede')
                previous=[{'number':number,'summary':story['summary']}]
            self.assertEqual(voices,['Aoede','Aoede'])
            self.assertEqual(references,[[],[ref_hash],[ref_hash]]) # Reference created only once.
            self.assertTrue(any('Mai reads the letter' in p and 'Đây là tập 2' in p for p in prompts))


if __name__ == '__main__': unittest.main()
