import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Never touch the user's history while testing.
SANDBOX = tempfile.TemporaryDirectory()
os.environ['PHIM_DATA_DIR'] = SANDBOX.name

from fastapi.testclient import TestClient
import pretty_midi
import server
from score import clean_notes, export_score
from worker import validate_youtube_duration


class URLTests(unittest.TestCase):
    def test_real_video_links_are_normalized_and_tracking_removed(self):
        for url in ['https://youtu.be/dHUrwtLIScE?si=tracking',
                    'https://www.youtube.com/watch?v=dHUrwtLIScE&list=anything',
                    'https://music.youtube.com/watch?v=dHUrwtLIScE',
                    'https://www.youtube.com/shorts/dHUrwtLIScE']:
            self.assertEqual(server.youtube_url(url), 'https://www.youtube.com/watch?v=dHUrwtLIScE')

    def test_no_ssrf_or_shell_payloads(self):
        for url in ['http://127.0.0.1:27420/mcp', 'file:///etc/passwd',
                    'https://youtube.com.evil.test/watch?v=dHUrwtLIScE',
                    'https://user:password@youtube.com/watch?v=dHUrwtLIScE',
                    'https://youtu.be/dHUrwtLIScE;echo hacked',
                    'https://youtube.com:443/watch?v=dHUrwtLIScE',
                    'https://youtube.com/playlist?list=abc']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                server.youtube_url(url)


class ScoreTests(unittest.TestCase):
    def test_midi_retains_polyphony_duration_and_absolute_timing(self):
        notes = [dict(start=.2, end=1.5, pitch=60, amplitude=.6),
                 dict(start=.2, end=.8, pitch=48, amplitude=.5),
                 dict(start=2.0, end=2.8, pitch=64, amplitude=.7)]
        with tempfile.TemporaryDirectory() as temp:
            result = export_score(notes, Path(temp), 'Bài thử', 'Tự tạo', {}, 3)
            midi = pretty_midi.PrettyMIDI(str(Path(temp) / 'score.mid'))
            actual = sorted(midi.instruments[0].notes, key=lambda n: (n.start, n.pitch))
            self.assertEqual([n.pitch for n in actual], [48, 60, 64])
            self.assertAlmostEqual(actual[1].start, .2, places=2)
            self.assertAlmostEqual(actual[1].end, 1.5, places=2)
            score = json.loads((Path(temp) / 'score.json').read_text())
            self.assertEqual(score['format'], 'kurocat-piano-v1')
            self.assertEqual(score['steps'][0]['l'], [48])
            self.assertEqual(score['steps'][0]['r'], [60])
            self.assertEqual(len(score['notes']), 3)
            self.assertTrue(result['json_compatible'])
            self.assertTrue(all(.125 <= n['t'] <= 6 for n in score['steps']))

    def test_merges_overlap_but_preserves_repeated_notes(self):
        notes = [dict(start=0, end=.8, pitch=60, amplitude=.5),
                 dict(start=.7, end=1, pitch=60, amplitude=.7),
                 dict(start=1.1, end=1.9, pitch=60, amplitude=.5)]
        actual = clean_notes(notes, 2)
        self.assertEqual(len(actual), 2)
        self.assertEqual(actual[0]['end'], 1)
        self.assertEqual(actual[1]['start'], 1.1)

    def test_empty_or_nonfinite_transcription_cannot_be_reported_as_success(self):
        self.assertEqual(clean_notes([dict(start=float('nan'), end=1, pitch=60, amplitude=.5)], 2), [])
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(ValueError):
            export_score([], Path(temp), 'Empty', '', {}, 1)


class DurationTests(unittest.TestCase):
    def test_video_under_ten_minutes_is_allowed(self):
        validate_youtube_duration({'duration': 300}, 0)
        validate_youtube_duration({'duration': 599.99}, 0)

    def test_ten_minutes_and_unknown_or_live_videos_are_rejected(self):
        for info in [{'duration': 600}, {'duration': 601}, {'duration': 4609},
                     {'duration': None}, {'duration': float('inf')},
                     {'duration': 100, 'is_live': True}, {'duration': 100, 'live_status': 'is_upcoming'}]:
            with self.subTest(info=info), self.assertRaises(ValueError):
                validate_youtube_duration(info, 0)

    def test_start_beyond_video_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_youtube_duration({'duration': 100}, 100)


class APITests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.app)
        self.auth = {'Authorization': 'Bearer ' + server.TOKEN}

    def test_authentication_and_host_boundary(self):
        self.assertEqual(self.client.get('/api/health').status_code, 200)
        self.assertEqual(self.client.get('/api/jobs').status_code, 401)
        self.assertEqual(self.client.get('/api/jobs', headers=self.auth).status_code, 200)
        self.assertEqual(self.client.get('/api/jobs', headers={'X-Phim-Token': server.TOKEN}).status_code, 200)
        self.assertEqual(self.client.get('/api/health', headers={'host': 'attacker.test'}).status_code, 403)

    def test_pages_cors_but_not_arbitrary_sites(self):
        headers = {'Origin': 'https://hoanganhuynh.github.io',
                   'Access-Control-Request-Method': 'POST',
                   'Access-Control-Request-Headers': 'Authorization,Content-Type',
                   'Access-Control-Request-Private-Network': 'true'}
        allowed = self.client.options('/api/jobs', headers=headers)
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.headers.get('Access-Control-Allow-Private-Network'), 'true')
        headers['Origin'] = 'https://attacker.test'
        self.assertEqual(self.client.options('/api/jobs', headers=headers).status_code, 400)

    def test_pairing_is_automatic_only_for_allowed_origins(self):
        response = self.client.get('/api/pair', headers={'Origin': 'https://hoanganhuynh.github.io'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['token'], server.TOKEN)
        for headers in [{}, {'Origin': 'https://attacker.test'}, {'Sec-Fetch-Site': 'cross-site'}]:
            self.assertEqual(self.client.get('/api/pair', headers=headers).status_code, 403)
        local = self.client.get('/api/pair', headers={'Sec-Fetch-Site': 'same-origin'})
        self.assertEqual(local.status_code, 200)

    def test_invalid_inputs_dont_enqueue_jobs(self):
        for body in [dict(url='https://youtu.be/dHUrwtLIScE', duration=-1),
                     dict(url='https://youtu.be/dHUrwtLIScE', duration=601),
                     dict(url='https://youtu.be/dHUrwtLIScE', threshold=float('inf')),
                     dict(url='http://localhost')]:
            if body.get('threshold') == float('inf'):
                body['threshold'] = 1.5
            self.assertEqual(self.client.post('/api/jobs', headers=self.auth, json=body).status_code, 422)

    def test_upload_numeric_validation_and_path_traversal(self):
        response = self.client.post('/api/upload', headers=self.auth,
                   files={'file': ('test.wav', b'RIFF')}, data={'duration': '-10'})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get('/api/jobs/not-a-real-id', headers=self.auth).status_code, 404)

    def test_files_are_not_public_and_only_completed_jobs_are_downloadable(self):
        with patch.object(server.POOL, 'submit'):
            response = self.client.post('/api/jobs', headers=self.auth,
                                        json={'url': 'https://youtu.be/dHUrwtLIScE'})
        self.assertEqual(response.status_code, 202)
        job_id = response.json()['id']
        self.assertEqual(self.client.get(f'/api/jobs/{job_id}/files/midi').status_code, 401)
        self.assertEqual(self.client.get(f'/api/jobs/{job_id}/files/midi', headers=self.auth).status_code, 404)
        self.client.post(f'/api/jobs/{job_id}/cancel', headers=self.auth)
        self.assertEqual(self.client.get(f'/api/jobs/{job_id}', headers=self.auth).json()['stage'], 'cancelled')


if __name__ == '__main__':
    unittest.main()
