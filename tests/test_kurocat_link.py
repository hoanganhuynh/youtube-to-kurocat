import base64
import http.client
import importlib.util
import io
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import kurocat_link

MIDI = b'MThd\x00\x00\x00\x06\x00\x01\x00\x01\x01\xe0MTrk\x00\x00\x00\x04\x00\xff\x2f\x00'
PAYLOAD = dict(id='phim-test', title='Bản thử', composer='Phím', midiBase64=base64.b64encode(MIDI).decode())
ROOT = Path(__file__).resolve().parents[1]


class MidiImportTests(unittest.TestCase):
    def test_only_calls_fixed_local_kurocat_tool(self):
        with patch('urllib.request.urlopen', return_value=io.BytesIO(b'{"result":{"isError":false}}')) as send:
            result = kurocat_link.import_midi({**PAYLOAD, 'url':'https://attacker.test', 'tool':'delete_cat'})
        self.assertTrue(result['ok'])
        request = send.call_args.args[0]
        self.assertEqual(request.full_url, 'http://127.0.0.1:27420/mcp')
        body = json.loads(request.data)
        self.assertEqual(body['params']['name'], 'learn_piano_song')
        self.assertTrue(body['params']['arguments']['playNow'])
        self.assertNotIn('Origin', request.headers)

    def test_rejects_invalid_and_oversized_midi_before_contacting_kurocat(self):
        with patch('urllib.request.urlopen') as send:
            for data in [{}, {'midiBase64':'not base64'}, {'midiBase64':base64.b64encode(b'not a MIDI file').decode()},
                         {'midiBase64':'x'*(3*1024*1024)}]:
                with self.assertRaises(ValueError): kurocat_link.import_midi(data)
            send.assert_not_called()

    def test_private_import_api_is_authenticated_and_shared_api_refuses_it(self):
        for shared in ['0', '1']:
            with tempfile.TemporaryDirectory() as temp:
                spec = importlib.util.spec_from_file_location('link_server_test', ROOT/'server.py')
                module = importlib.util.module_from_spec(spec)
                with patch.dict(os.environ, PHIM_SHARED=shared, PHIM_DATA_DIR=temp): spec.loader.exec_module(module)
                client = TestClient(module.app)
                self.assertEqual(client.post('/api/kurocat/import', json=PAYLOAD).status_code, 401)
                if shared=='1':
                    token = client.get('/api/pair', headers={'Origin':'https://hoanganhuynh.github.io'}).json()['token']
                else: token = module.TOKEN
                with patch.object(module, 'import_midi', return_value={'ok':True}) as send:
                    response = client.post('/api/kurocat/import', headers={'X-Phim-Token':token}, json=PAYLOAD)
                self.assertEqual(response.status_code, 403 if shared=='1' else 200)
                self.assertEqual(send.called, shared=='0')
                self.assertEqual(client.get('/api/kurocat/status').status_code,401)
                with patch.object(module,'kurocat_status',return_value={'connected':True}) as check:
                    response=client.get('/api/kurocat/status',headers={'X-Phim-Token':token})
                self.assertEqual(response.status_code,403 if shared=='1' else 200)
                self.assertEqual(check.called,shared=='0')
                module.POOL.shutdown(wait=False, cancel_futures=True)


class StandaloneConnectorTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('connector_test', ROOT/'bridge/kurocat_bridge.py')
        self.module = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.module)
        self.server = self.module.ThreadingHTTPServer(('127.0.0.1',0), self.module.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True); self.thread.start()

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()

    def request(self, method, path, data=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=2)
        body = json.dumps(data).encode() if data is not None else None
        connection.request(method,path,body,headers={'Host':'127.0.0.1:8767','Origin':'https://hoanganhuynh.github.io',
                           'Content-Type':'application/json',**(headers or {})})
        response=connection.getresponse(); result=(response.status,dict(response.getheaders()),json.loads(response.read()))
        connection.close(); return result

    def test_exact_origin_and_host_only(self):
        self.assertEqual(self.request('GET','/api/pair',headers={'Origin':'https://attacker.test'})[0],403)
        self.assertEqual(self.request('GET','/api/pair',headers={'Host':'attacker.test:8767'})[0],403)
        code,headers,data=self.request('OPTIONS','/api/kurocat/import')
        self.assertEqual(code,200)
        self.assertEqual(headers['Access-Control-Allow-Private-Network'],'true')

    def test_auto_pair_then_import_requires_token_and_only_supported_route(self):
        token=self.request('GET','/api/pair')[2]['token']
        self.assertEqual(self.request('POST','/api/kurocat/import',PAYLOAD)[0],401)
        auth={'X-Phim-Token':token}
        with patch.object(self.module,'import_midi',return_value={'ok':True}) as send:
            self.assertEqual(self.request('POST','/api/kurocat/import',PAYLOAD,auth)[0],200)
            self.assertEqual(self.request('POST','/api/arbitrary-tool',PAYLOAD,auth)[0],404)
            send.assert_called_once_with(PAYLOAD)

    def test_connection_status_requires_pairing_and_reports_kurocat_health(self):
        token=self.request('GET','/api/pair')[2]['token']
        self.assertEqual(self.request('GET','/api/kurocat/status')[0],401)
        with patch.object(self.module,'kurocat_status',return_value={'connected':False}) as check:
            code,_,body=self.request('GET','/api/kurocat/status',headers={'X-Phim-Token':token})
        self.assertEqual(code,200)
        self.assertFalse(body['connected'])
        check.assert_called_once_with()


if __name__=='__main__': unittest.main()
