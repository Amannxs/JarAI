import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from api import jobs
from api.main import create_app


class JobsTests(unittest.TestCase):
    def test_auth_dedup_and_failed_worker(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(jobs,'DB',Path(tmp)/'jobs.sqlite'), patch.dict(os.environ,{'JARAI_ADMIN_TOKEN':'a'*32}):
            client=TestClient(create_app(Path(tmp)))
            path='/api/v1/admin/runs'
            self.assertEqual(client.get(path).status_code,401)
            headers={'Authorization':'Bearer '+'a'*32}
            first=client.post(path,json={'request_key':'abcdefgh'},headers=headers)
            self.assertEqual(first.status_code,202)
            self.assertEqual(client.post(path,json={'request_key':'abcdefgh'},headers=headers).json()['id'],first.json()['id'])
            self.assertEqual(client.post(path,json={'request_key':'other-key'},headers=headers).status_code,409)
            with patch('api.jobs.ROOT',Path(tmp)),patch('api.jobs.subprocess.run',side_effect=OSError):
                self.assertTrue(jobs.run_one())
            job=client.get(path+'/'+first.json()['id'],headers=headers).json()
            self.assertEqual(job['status'],'failed')
            self.assertEqual(client.post(path,json={'request_key':'other-key'},headers=headers).status_code,202)

    def test_browser_login_paid_confirmation_and_logout(self):
        from api.auth import provision
        import json
        with tempfile.TemporaryDirectory() as tmp, patch.object(jobs,'DB',Path(tmp)/'jobs.sqlite'), patch.dict(os.environ,{'JARAI_RUNS_DIR':tmp,'ANTHROPIC_API_KEY':'fake'}):
            provision('tester','local-test-password')
            client=TestClient(create_app(Path(tmp)))
            base='/api/v1/admin'
            self.assertEqual(client.get('/admin', follow_redirects=False).headers['location'],base)
            for endpoint in ('/runs','/reports','/schedule'):
                self.assertEqual(client.get(base+endpoint).status_code,401)
            headers={'X-JarAI-Admin':'1'}
            self.assertEqual(client.post(base+'/login',headers=headers,json={'username':'tester','password':'wrong'}).status_code,401)
            self.assertEqual(client.post(base+'/login',headers=headers,json={'username':'tester','password':'local-test-password'}).status_code,200)
            payload=dict(request_key='demo-paid',mode='generate',max_calls=7)
            self.assertEqual(client.post(base+'/runs',headers=headers,json=payload).status_code,422)
            payload['confirm_spend']=True
            self.assertEqual(client.post(base+'/runs',json=payload).status_code,403)
            job=client.post(base+'/runs',headers=headers,json=payload).json()
            def simulate(command,env,**kwargs):
                self.assertEqual(command[-3:],['--spend','--max-calls','7'])
                directory=Path(tmp)/env['JARAI_JOB_ID']
                directory.mkdir()
                (directory/'manifest.json').write_text(json.dumps({'run_status':'incomplete'}))
                Path(env['JARAI_PROGRESS']).write_text('{"stage":"review"}')
                self.assertEqual(client.get(base+'/runs/'+job['id']).json()['progress']['stage'],'review')
                return jobs.subprocess.CompletedProcess(command,1)
            with patch('api.jobs.subprocess.run',side_effect=simulate):
                jobs.run_one()
            self.assertEqual(client.get(base+'/runs/'+job['id']).json()['status'],'incomplete')
            self.assertEqual(client.post(base+'/logout',headers=headers).status_code,200)
            self.assertEqual(client.get(base+'/runs').status_code,401)

    def test_retry_only_missing_translations_and_keep_parent(self):
        import json
        import subprocess
        with tempfile.TemporaryDirectory() as tmp, patch.object(jobs,'DB',Path(tmp)/'jobs.sqlite'), patch.dict(os.environ,{'JARAI_RUNS_DIR':tmp,'JARAI_ADMIN_TOKEN':'x'*32,'ANTHROPIC_API_KEY':'fake'}):
            folder=Path(tmp)/'original'
            folder.mkdir()
            source=folder/'manifest.json'
            approved={'review':{'passed':True}}
            report=dict(run_status='incomplete',english_master=['a'],
                        stories=[dict(id='a',publisher='Paper',category='News',date='2026-12-28',
                                      source='https://example.org',title='A',
                                      editions={'en':approved,'mr':approved,'hi':approved})])
            source.write_text(json.dumps(report))
            client=TestClient(create_app(Path(tmp)))
            path='/api/v1/admin/reports/original'
            self.assertEqual(client.get(path).status_code,401)
            client.headers.update({'Authorization':'Bearer '+'x'*32})
            self.assertEqual(client.get(path).json()['missing'],1)
            self.assertEqual(client.get(path+'/files/manifest.json').status_code,404)
            retry='/api/v1/admin/runs/original/retry-translations'
            payload=dict(request_key='retry-original',mode='generate',max_calls=10)
            self.assertEqual(client.post(retry,json=payload).status_code,422)
            payload['confirm_spend']=True
            job=client.post(retry,json=payload).json()
            self.assertEqual(job['parent'],'original')
            self.assertEqual(client.post(retry,json=payload).json()['id'],job['id'])
            def simulate(command,env,**kwargs):
                self.assertEqual(Path(command[1]).name,'recover_translations.py')
                self.assertEqual(Path(command[2]),source)
                self.assertEqual(command[-3:],['--spend','--max-calls','10'])
                target=Path(tmp)/env['JARAI_JOB_ID']
                target.mkdir()
                (target/'manifest.json').write_text('{"run_status":"complete"}')
                return subprocess.CompletedProcess(command,0)
            with patch('api.jobs.subprocess.run',side_effect=simulate):
                jobs.run_one()
            self.assertEqual(jobs.rows(job['id'])['status'],'complete')
            self.assertEqual(json.loads(source.read_text()),report)

    def test_daily_schedule_uses_india_date_and_never_spends(self):
        from datetime import datetime, timezone, timedelta
        with tempfile.TemporaryDirectory() as tmp, patch.object(jobs,'DB',Path(tmp)/'jobs.sqlite'):
            now=datetime(2026,12,28,19,0,tzinfo=timezone.utc)
            self.assertIsNone(jobs.schedule_collection('',now))
            self.assertIsNone(jobs.schedule_collection('00:31',now))
            first=jobs.schedule_collection('00:30',now)
            self.assertEqual(first['request_key'],'daily-2026-12-29')
            self.assertEqual((first['mode'],first['max_calls']),('collect',0))
            with jobs.connect() as db:
                db.execute("UPDATE jobs SET status='collection_complete'")
            self.assertEqual(jobs.schedule_collection('00:30',now)['id'],first['id'])
            self.assertNotEqual(jobs.schedule_collection('00:30',now+timedelta(days=1))['id'],first['id'])
