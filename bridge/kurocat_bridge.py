"""No dependencies: python3 kurocat_bridge.py. Only binds loopback port 8767."""
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from kurocat_link import import_midi, kurocat_status

TOKEN = secrets.token_urlsafe(32)
ORIGINS = {'https://hoanganhuynh.github.io', 'http://127.0.0.1:8765', 'http://localhost:8765'}
HOSTS = {'127.0.0.1:8767', 'localhost:8767'}
MAX_BODY = 3 * 1024 * 1024


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def respond(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        origin = self.headers.get('Origin')
        if origin in ORIGINS:
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Vary', 'Origin')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type, X-Phim-Token')
            self.send_header('Access-Control-Allow-Private-Network', 'true')
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        if len(self.headers.get_all('Host', [])) != 1 or self.headers.get('Host') not in HOSTS:
            self.respond(403, {'detail': 'Chỉ nhận kết nối localhost.'})
            return False
        if self.headers.get('Origin') not in ORIGINS:
            self.respond(403, {'detail': 'Trang web này không được phép kết nối.'})
            return False
        return True

    def do_OPTIONS(self):
        if self.allowed():
            self.respond(200, {'ok': True})

    def do_GET(self):
        if not self.allowed():
            return
        if self.path == '/api/pair':
            self.respond(200, {'token': TOKEN, 'bridge': True})
        elif self.path == '/api/health':
            self.respond(200, {'name': 'Phím KuroCat Connector', 'bridge': True})
        elif self.path == '/api/kurocat/status':
            if not secrets.compare_digest(self.headers.get('X-Phim-Token',''), TOKEN):
                self.respond(401, {'detail':'Chưa ghép nối.'})
            else:
                self.respond(200, kurocat_status())
        else:
            self.respond(404, {'detail': 'Không tìm thấy.'})

    def do_POST(self):
        if not self.allowed():
            return
        if not secrets.compare_digest(self.headers.get('X-Phim-Token', ''), TOKEN):
            self.respond(401, {'detail': 'Chưa ghép nối.'})
            return
        if self.path != '/api/kurocat/import':
            self.respond(404, {'detail': 'Không tìm thấy.'})
            return
        try:
            lengths = self.headers.get_all('Content-Length', [])
            if len(lengths) != 1 or self.headers.get('Transfer-Encoding'):
                raise ValueError('Yêu cầu chưa hợp lệ.')
            length = int(lengths[0])
            if not 0 < length <= MAX_BODY or self.headers.get_content_type() != 'application/json':
                raise ValueError('Chỉ nhận MIDI JSON, tối đa 3 MB.')
            self.connection.settimeout(15)
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError('Yêu cầu chưa hợp lệ.')
            self.respond(200, import_midi(body))
        except ConnectionError as error:
            self.respond(503, {'detail': str(error)})
        except (ValueError, OSError) as error:
            self.respond(400, {'detail': str(error)})


if __name__ == '__main__':
    print('Kết nối KuroCat đang bật trên máy này. Mở KuroCat và quay lại Phím. Trang sẽ tự nhận kết nối.', flush=True)
    print('Để cửa sổ này mở. Ctrl+C để dừng. Không chạy AI hoặc tải YouTube trên máy này.', flush=True)
    try:
        server = ThreadingHTTPServer(('127.0.0.1', 8767), Handler)
        server.daemon_threads = True
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nĐã tắt kết nối KuroCat.')
