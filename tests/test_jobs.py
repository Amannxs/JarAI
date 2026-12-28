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
