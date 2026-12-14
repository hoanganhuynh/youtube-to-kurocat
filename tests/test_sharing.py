import importlib.util
import asyncio
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient


class SharedServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location('phim_shared_test', root / 'server.py')
        self.server = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, PHIM_SHARED='1', PHIM_DATA_DIR=self.temp.name,
                        PHIM_PUBLIC_HOST='example.ngrok-free.dev'):
            spec.loader.exec_module(self.server)
        self.client = TestClient(self.server.app)
        self.origin = {'Origin': 'https://hoanganhuynh.github.io'}
        self.a = self.client.get('/api/pair', headers=self.origin).json()['token']
        self.b = self.client.get('/api/pair', headers=self.origin).json()['token']
        self.auth_a = {'X-Phim-Token': self.a}
        self.auth_b = {'X-Phim-Token': self.b}

    def tearDown(self):
        self.server.POOL.shutdown(wait=False, cancel_futures=True)
        self.temp.cleanup()

    def create(self, auth):
        with patch.object(self.server.POOL, 'submit'):
            return self.client.post('/api/jobs', headers=auth,
                                    json={'url': 'https://youtu.be/iFwijxRbgTA', 'duration': 30})

    def test_public_sessions_are_individual_and_owner_key_is_never_returned(self):
        self.assertNotEqual(self.a, self.b)
        self.assertNotEqual(self.a, self.server.TOKEN)
        self.assertNotIn(self.a, self.server.GUEST_FILE.read_text())
        self.assertEqual(self.client.get('/api/connection', headers=self.auth_a).status_code, 200)
        self.assertEqual(self.client.get('/api/connection', headers={'X-Phim-Token': self.server.TOKEN}).status_code, 401)
        response = self.client.get('/api/pair', headers={**self.origin, **self.auth_a})
        self.assertEqual(response.json()['token'], self.a)

    def test_other_visitors_cannot_read_download_or_cancel_someones_job(self):
        job_id = self.create(self.auth_a).json()['id']
        self.assertEqual(len(self.client.get('/api/jobs', headers=self.auth_a).json()), 1)
        self.assertEqual(self.client.get('/api/jobs', headers=self.auth_b).json(), [])
        self.assertEqual(self.client.get(f'/api/jobs/{job_id}', headers=self.auth_a).status_code, 200)
        for method, path in [('get', f'/api/jobs/{job_id}'),
                             ('get', f'/api/jobs/{job_id}/files/midi'),
                             ('get', f'/api/jobs/{job_id}/files/json'),
                             ('post', f'/api/jobs/{job_id}/cancel')]:
            self.assertEqual(getattr(self.client, method)(path, headers=self.auth_b).status_code, 404)

    def test_public_visitors_cannot_control_owner_kurocat_or_upload_private_files(self):
        job_id = self.create(self.auth_a).json()['id']
        with patch('urllib.request.urlopen') as send:
            self.assertEqual(self.client.post(f'/api/jobs/{job_id}/kurocat', headers=self.auth_a).status_code, 403)
            send.assert_not_called()
        response = self.client.post('/api/upload', headers=self.auth_a, files={'file': ('test.wav', b'RIFF')})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.get('/data/connection-key').status_code, 404)
        self.assertEqual(self.client.get('/../server.py').status_code, 404)

    def test_job_queue_and_video_length_stay_limited(self):
        for _ in range(8):
            self.assertEqual(self.create(self.auth_a).status_code, 202)
        self.assertEqual(self.create(self.auth_b).status_code, 429)
        response = self.client.post('/api/jobs', headers=self.auth_b,
                                   json={'url': 'https://youtu.be/iFwijxRbgTA', 'duration': 601})
        self.assertEqual(response.status_code, 422)

    def test_completed_attempts_do_not_impose_an_hourly_song_quota(self):
        # Exercise cancellation/worker cleanup, then enqueue again within the same hour.
        # Cross both former cutoffs (6 per visitor and 30 across the server).
        for _ in range(35):
            response = self.create(self.auth_a)
            self.assertEqual(response.status_code, 202, response.text)
            job_id = response.json()['id']
            self.client.post(f'/api/jobs/{job_id}/cancel', headers=self.auth_a)
            self.server.run_job(job_id)
        self.assertEqual(self.create(self.auth_b).status_code, 202)

    def test_public_host_cors_and_old_sessions_keep_access(self):
        public = TestClient(self.server.app, base_url='https://example.ngrok-free.dev')
        self.assertTrue(public.get('/api/health').json()['shared'])
        self.assertEqual(public.get('/api/pair', headers={'Origin': 'https://example.ngrok-free.dev'}).status_code, 200)
        self.assertEqual(public.get('/api/pair', headers={'Origin': 'https://attacker.test'}).status_code, 403)
        for session in self.server.GUESTS.values():
            session['expires'] = time.time() - 1
        self.assertEqual(public.get('/api/jobs', headers=self.auth_a).status_code, 200)
        self.assertEqual(public.get('/api/pair', headers={**self.origin, **self.auth_a}).json()['token'], self.a)

    def test_old_jobs_stay_in_history_and_keep_their_source(self):
        job_id = self.create(self.auth_a).json()['id']
        path = self.server.JOBS / job_id / 'request.json'
        record = json.loads(path.read_text()); record['created'] = time.time() - 86401
        path.write_text(json.dumps(record))
        source = path.parent / 'source.webm'
        source.write_bytes(b'unfinished source')
        self.assertEqual(self.client.get('/api/jobs', headers=self.auth_a).json()[0]['id'], job_id)
        self.assertEqual(self.client.get(f'/api/jobs/{job_id}', headers=self.auth_a).status_code, 200)
        self.assertEqual(source.read_bytes(), b'unfinished source')

    def test_delivery_hides_completed_job_without_deleting_its_files(self):
        job_id = self.create(self.auth_a).json()['id']
        url = f'/api/jobs/{job_id}/delivered'
        self.assertEqual(self.client.post(url, headers=self.auth_a, json={'kind':'midi'}).status_code, 409)
        folder = self.server.JOBS / job_id
        self.server.save_json(folder/'progress.json', dict(stage='completed', progress=100))
        self.server.save_json(folder/'result.json', dict(title='Test'))
        (folder/'score.mid').write_bytes(b'MThd backup')
        self.assertEqual(self.client.post(url, headers=self.auth_b, json={'kind':'midi'}).status_code, 404)
        self.assertEqual(self.client.post(url, headers=self.auth_a, json={'kind':'bad'}).status_code, 400)
        for kind in ('midi', 'json', 'kurocat'):
            self.assertEqual(self.client.post(url, headers=self.auth_a, json={'kind':kind}).status_code, 200)
        self.assertEqual(self.client.get('/api/jobs', headers=self.auth_a).json(), [])
        self.assertTrue((folder/'request.json').exists())
        self.assertEqual((folder/'score.mid').read_bytes(), b'MThd backup')

    def test_restart_resumes_only_unfinished_jobs_with_original_ids_and_owners(self):
        jobs = {}
        for stage in ('paused','transcribing','cancelled','failed','completed'):
            job_id = self.create(self.auth_a).json()['id']
            jobs[stage] = job_id
            self.server.save_json(self.server.JOBS/job_id/'progress.json', dict(stage=stage, progress=35))
        folder = self.server.JOBS/jobs['paused']
        source = folder/'upload.audio'
        source.write_bytes(b'original source')
        original = (folder/'request.json').read_bytes()
        self.server.PENDING.clear()
        with patch.object(self.server.POOL, 'submit') as submit:
            self.server.resume_stored_jobs()
        self.assertEqual({call.args[1] for call in submit.call_args_list}, {jobs['paused'],jobs['transcribing']})
        self.assertEqual(source.read_bytes(), b'original source')
        self.assertEqual((folder/'request.json').read_bytes(), original)
        self.assertEqual(self.client.get('/api/jobs',headers=self.auth_b).json(), [])

    def test_graceful_shutdown_pauses_pending_job_then_startup_requeues_it(self):
        job_id = self.create(self.auth_a).json()['id']
        folder = self.server.JOBS/job_id
        (folder/'source.webm').write_bytes(b'partial download')
        async def shutdown():
            async with self.server.lifespan(self.server.app):
                pass
        with patch.object(self.server.POOL,'shutdown'):
            asyncio.run(shutdown())
        self.assertEqual(self.server.status(job_id)['stage'], 'paused')
        self.assertEqual((folder/'source.webm').read_bytes(), b'partial download')
        # Simulate a fresh process, preserving only its on-disk requests.
        self.server.PENDING.clear(); self.server.CANCELLED.clear(); self.server.PAUSE_ON_STOP.clear()
        with patch.object(self.server.POOL,'submit') as submit:
            self.server.resume_stored_jobs()
        submit.assert_called_once_with(self.server.run_job,job_id)


if __name__ == '__main__':
    unittest.main()
