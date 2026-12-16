import base64
import json
import secrets
import socket
import ssl
import struct
import time
from config import TX_BASIC_AUTH
from services.session_store import HISTORY_STORE


def compute_bet_counts(bets):
    tai = 0
    xiu = 0
    if isinstance(bets, list):
        for b in bets:
            if not isinstance(b, dict):
                continue
            t = str(b.get('type') or '').upper()
            if t == 'TAI':
                tai += 1
            elif t == 'XIU':
                xiu += 1
    return {'tai': tai, 'xiu': xiu}


def add_to_history(key, session_dict):
    if not isinstance(session_dict, dict):
        return
    sid = session_dict.get('id')
    if sid is None:
        return
    hist = HISTORY_STORE.setdefault(key, [])
    now = int(time.time())
    bets = session_dict.get('bets') if isinstance(session_dict.get('bets'), list) else None
    counts = compute_bet_counts(bets) if bets else None

    for item in hist:
        if item.get('id') == sid:
            for k, v in session_dict.items():
                if v is not None and v != []:
                    item[k] = v
            if counts:
                item['tongsonguoidattai'] = counts['tai']
                item['tongsonguoidatxiu'] = counts['xiu']
            if not item.get('thoi_gian'):
                item['thoi_gian'] = now
            return

    entry = dict(session_dict)
    entry.setdefault('thoi_gian', now)
    if counts:
        entry['tongsonguoidattai'] = counts['tai']
        entry['tongsonguoidatxiu'] = counts['xiu']
    hist.insert(0, entry)
    if len(hist) > 50:
        del hist[50:]


def serialize_history(key, limit=20):
    hist = HISTORY_STORE.get(key, [])[:limit]
    out = []
    for h in hist:
        d = h.get('dices') if isinstance(h.get('dices'), list) else []
        ds = sum(int(x) for x in d if isinstance(x, (int, float)))
        raw = str(h.get('resultTruyenThong') or '').upper()
        vn = 'TÀI' if raw == 'TAI' else ('XỈU' if raw == 'XIU' else raw)
        out.append({
            'id': h.get('id'),
            'xuc_xac': d,
            'tong_xuc_xac': ds,
            'ket_qua': raw,
            'ket_qua_vn': vn,
            'jackpot': bool(h.get('isWinJackpot', False)),
            'thoi_gian': h.get('thoi_gian', 0),
            'tongsonguoidattai': int(h.get('tongsonguoidattai', 0) or 0),
            'tongsonguoidatxiu': int(h.get('tongsonguoidatxiu', 0) or 0),
        })
    return out


def get_latest_result(key):
    for h in HISTORY_STORE.get(key, []):
        if h.get('dices') and h.get('resultTruyenThong'):
            return h
    return None


def build_tx_latest_payload(key):
    latest_h = get_latest_result(key)
    if not latest_h:
        return {
            'phien': None,
            'xuc_xac_1': 0, 'xuc_xac_2': 0, 'xuc_xac_3': 0,
            'tong': 0, 'ket_qua': '',
            'tongsonguoidatxiu': 0, 'tongsonguoidattai': 0,
        }
    d = latest_h.get('dices') if isinstance(latest_h.get('dices'), list) else []
    d1 = int(d[0]) if len(d) > 0 and isinstance(d[0], (int, float)) else 0
    d2 = int(d[1]) if len(d) > 1 and isinstance(d[1], (int, float)) else 0
    d3 = int(d[2]) if len(d) > 2 and isinstance(d[2], (int, float)) else 0
    tong = d1 + d2 + d3
    raw = str(latest_h.get('resultTruyenThong') or '').upper()
    kq = 'TÀI' if raw == 'TAI' else ('XỈU' if raw == 'XIU' else raw)
    return {
        'phien': latest_h.get('id'),
        'xuc_xac_1': d1, 'xuc_xac_2': d2, 'xuc_xac_3': d3,
        'tong': tong, 'ket_qua': kq,
        'tongsonguoidatxiu': int(latest_h.get('tongsonguoidatxiu', 0) or 0),
        'tongsonguoidattai': int(latest_h.get('tongsonguoidattai', 0) or 0),
    }


class MiniWebSocket:
    def __init__(self, host, path, origin, timeout=10):
        self.host = host
        self.path = path
        self.origin = origin
        self.timeout = timeout
        self.sock = None
        self.buf = b''

    def connect(self):
        raw_sock = socket.create_connection((self.host, 443), timeout=self.timeout)
        ctx = ssl.create_default_context()
        self.sock = ctx.wrap_socket(raw_sock, server_hostname=self.host)
        self.sock.settimeout(self.timeout)
        key = base64.b64encode(secrets.token_bytes(16)).decode('ascii')
        lines = [
            f'GET {self.path} HTTP/1.1',
            f'Host: {self.host}',
            'Upgrade: websocket', 'Connection: Upgrade',
            f'Sec-WebSocket-Key: {key}',
            'Sec-WebSocket-Version: 13',
            f'Origin: {self.origin}',
            f'Authorization: Basic {TX_BASIC_AUTH}',
            'User-Agent: Brothers/0 CFNetwork/3896.100.1.2.1 Darwin/27.0.0',
            'Cache-Control: no-cache',
            '', ''
        ]
        self.sock.sendall('\r\n'.join(lines).encode('utf-8'))
        while b'\r\n\r\n' not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError('WebSocket handshake failed')
            self.buf += chunk
        header_part, self.buf = self.buf.split(b'\r\n\r\n', 1)
        first_line = header_part.split(b'\r\n', 1)[0].decode('utf-8', errors='ignore')
        if '101' not in first_line:
            raise RuntimeError(f'Handshake failed: {first_line}')
        return True

    def _read_exact(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError('Connection closed')
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send_text(self, text):
        payload = text.encode('utf-8')
        header = bytearray([0x81])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack('!H', length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack('!Q', length))
        mask = secrets.token_bytes(4)
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def _send_control(self, opcode, payload=b''):
        header = bytearray([0x80 | (opcode & 0x0F)])
        header.append(0x80 | len(payload))
        mask = secrets.token_bytes(4)
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def recv_text(self):
        while True:
            b1, b2 = self._read_exact(2)
            opcode = b1 & 0x0F
            masked = b2 & 0x80
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack('!H', self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack('!Q', self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else None
            payload = self._read_exact(length) if length > 0 else b''
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x9:
                self._send_control(0xA, payload)
                continue
            if opcode == 0xA:
                continue
            if opcode == 0x8:
                raise RuntimeError('Closed by server')
            if opcode == 0x1:
                return payload.decode('utf-8', errors='replace')

    def close(self):
        try:
            if self.sock:
                self._send_control(0x8)
                self.sock.close()
        except Exception:
            pass
        self.sock = None


def fetch_socket_game_info(host, path, origin, namespace, jwt_token,
                           max_wait=15.0, want_current_session=False, history_key=None):
    if not jwt_token:
        return {'success': False, 'error': 'Thiếu JWT token'}

    ws = MiniWebSocket(host, path, origin, timeout=max_wait)
    sessions_by_id = {}
    session_info = None
    your_info = None
    your_current_session = None
    other_events = {}
    open_packet = None
    result_at = None

    deadline = time.time() + max_wait
    try:
        ws.connect()
        ws.sock.settimeout(0.5)

        while time.time() < deadline:
            try:
                msg = ws.recv_text()
            except socket.timeout:
                continue
            if msg.startswith('0'):
                try:
                    open_packet = json.loads(msg[1:])
                except Exception:
                    open_packet = {'raw': msg[1:]}
                break

        auth_payload = json.dumps({'token': jwt_token}, separators=(',', ':'))
        ws.send_text(f'40{namespace},{auth_payload}')

        while time.time() < deadline:
            try:
                msg = ws.recv_text()
            except socket.timeout:
                continue
            if msg.startswith(f'40{namespace}'):
                break
            if msg == '2':
                ws.send_text('3')

        ws.send_text(f'42{namespace},["get-current-my-info",null]')
        prefix = f'42{namespace},'

        while time.time() < deadline:
            try:
                msg = ws.recv_text()
            except socket.timeout:
                if result_at and time.time() - result_at > 0.4:
                    break
                continue

            if msg == '2':
                ws.send_text('3')
                continue
            if not msg.startswith(prefix):
                continue

            body = msg[len(prefix):]
            try:
                arr = json.loads(body)
            except Exception:
                continue
            if not isinstance(arr, list) or not arr:
                continue

            event_name = arr[0]
            event_data = arr[1] if len(arr) > 1 else None

            if event_name == 'session-info' and isinstance(event_data, dict):
                sid = event_data.get('id')
                if sid is not None:
                    merged = sessions_by_id.get(sid, {})
                    for k, v in event_data.items():
                        if v is not None and v != []:
                            merged[k] = v
                    sessions_by_id[sid] = merged
                    session_info = merged
                else:
                    session_info = event_data

                if history_key and session_info.get('dices') and session_info.get('resultTruyenThong'):
                    add_to_history(history_key, session_info)
                    if result_at is None:
                        result_at = time.time()

            elif event_name == 'your-info' and isinstance(event_data, dict):
                your_info = event_data

            elif event_name == 'your-current-session-info' and isinstance(event_data, dict):
                your_current_session = event_data

            else:
                other_events[event_name] = event_data

            if result_at:
                have_current = (not want_current_session) or (your_current_session is not None)
                if your_info is not None and have_current and time.time() - result_at > 0.4:
                    break

        return {
            'success': bool(session_info is not None or your_info is not None),
            'open': open_packet,
            'session_info': session_info,
            'your_info': your_info,
            'your_current_session': your_current_session,
            'other_events': other_events,
        }
    except Exception as exc:
        return {'success': False, 'error': f'Lỗi WebSocket: {exc}'}
    finally:
        ws.close()
