"""Narrow local MIDI import. Never accepts a tool name, command or destination URL."""
import base64
import binascii
import json
import re
import urllib.request

MAX_MIDI_BYTES = 2 * 1024 * 1024


def kurocat_status() -> dict:
    try:
        with urllib.request.urlopen('http://127.0.0.1:27420/health', timeout=1) as response:
            return dict(connected=response.status == 200)
    except Exception:
        return dict(connected=False)


def import_midi(data: dict) -> dict:
    encoded = data.get('midiBase64')
    if not isinstance(encoded, str) or len(encoded) > (MAX_MIDI_BYTES * 4 // 3 + 8):
        raise ValueError('MIDI không hợp lệ hoặc lớn hơn 2 MB.')
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError('Dữ liệu MIDI chưa hợp lệ.')
    if len(raw) < 14 or len(raw) > MAX_MIDI_BYTES or not raw.startswith(b'MThd'):
        raise ValueError('Tệp phải là Standard MIDI, tối đa 2 MB.')
    title, composer = data.get('title', 'Bản nhạc từ Phím'), data.get('composer', '')
    if not isinstance(title, str) or not isinstance(composer, str):
        raise ValueError('Tên bản nhạc chưa hợp lệ.')
    identifier = re.sub(r'[^a-zA-Z0-9_-]', '', str(data.get('id', 'phim-import')))[:64] or 'phim-import'
    payload = dict(jsonrpc='2.0', id=1, method='tools/call', params=dict(
        name='learn_piano_song', arguments=dict(id=identifier, midiBase64=encoded,
            title=title[:100], composer=composer[:100], playNow=True)))
    request = urllib.request.Request('http://127.0.0.1:27420/mcp',
        data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            result = json.load(response)
    except Exception as error:
        raise ConnectionError('Chưa kết nối KuroCat. Hãy mở KuroCat rồi bấm gửi lại.') from error
    if result.get('error') or result.get('result', {}).get('isError'):
        raise ValueError('KuroCat chưa nhận bản nhạc. Hãy kiểm tra KuroCat đã được cập nhật.')
    return dict(ok=True, message='Đã gửi MIDI sang KuroCat và phát.')
