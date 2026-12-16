import base64
import hashlib
import json
import os
import secrets
import socket
import ssl
import struct
import time
import requests
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

API_VERSION = '2.0'

LOGIN_URL = 'https://apifo88daigia.tele68.com/api'
AUTH_LOGIN_URL = 'https://wlb.tele68.com/v1/lobby/auth/login?cp=R&cl=R&pf=ios&at='
VIPPOINT_URL = 'https://wlb.tele68.com/v1/lobby/vippoint'
GIFTCODE_URL = 'https://gameapi.tele68.com/v1/giftcode/redemption'
LIST_BANK_URL = 'https://wlb.tele68.com/v1/lobby/payment-info/list-bank/cashout'
WALLET_USED_URL = 'https://gameapi.tele68.com/v1/payment-app/wallet-used'
CASHOUT_BANK_URL = 'https://gameapi.tele68.com/v1/payment-app/cash-out/bank'
CASHIN_BANK_URL = 'https://gameapi.tele68.com/v1/payment-app/cash-in/bank'

TX_WS_HOST = 'wtx.tele68.com'
TX_WS_PATH = '/tx/?EIO=4&transport=websocket'
TX_WS_ORIGIN = 'https://wtx.tele68.com'
TX_NAMESPACE = '/tx'

TXMD5_WS_HOST = 'wtxmd52.tele68.com'
TXMD5_WS_PATH = '/txmd5/?EIO=4&transport=websocket'
TXMD5_WS_ORIGIN = 'https://wtxmd52.tele68.com'
TXMD5_NAMESPACE = '/txmd5'

TX_BASIC_AUTH = 'KG51bGwpOihudWxsKQ=='

DEFAULT_RANKS = [0, 10, 50, 100, 500, 1000, 5000, 15000, 50000]

COMMON_HEADERS = {
    'User-Agent': 'Brothers/0 CFNetwork/3896.100.1.2.1 Darwin/27.0.0',
    'Accept': '*/*',
    'Accept-Language': 'vi-VN,vi;q=0.9',
    'Content-Type': 'application/json',
    'Cache-Control': 'no-cache',
    'Connection': 'keep-alive',
    'Accept-Encoding': 'gzip, deflate',
}

app = Flask(__name__, static_folder='.')
CORS(app)

SESSION_STORE = {}
HISTORY_STORE = {'tx': [], 'txmd5': []}


def generate_hdx_token() -> str:
    return f"hdx-{secrets.token_hex(20)}"


def ensure_md5(password: str) -> str:
    pw = password.strip()
    if len(pw) == 32 and all(c in '0123456789abcdefABCDEF' for c in pw):
        return pw.lower()
    return hashlib.md5(pw.encode('utf-8')).hexdigest()


def decode_session_key(session_key: str) -> dict:
    if not session_key:
        return {}
    try:
        padded = session_key + '=' * (-len(session_key) % 4)
        decoded_str = base64.b64decode(padded).decode('utf-8')
        return json.loads(decoded_str)
    except Exception:
        return {}


# ---------------- VIP LOGIC ----------------

def normalize_ranks(raw_ranks, fallback_ranks=None) -> list:
    for cand in (raw_ranks, fallback_ranks, DEFAULT_RANKS):
        if not isinstance(cand, (list, tuple)) or len(cand) < 2:
            continue
        try:
            vals = [float(x) for x in cand]
        except (TypeError, ValueError):
            continue
        if vals[0] == 0 and all(vals[i] <= vals[i + 1] for i in range(len(vals) - 1)):
            return vals
    return [float(x) for x in DEFAULT_RANKS]


def derive_level_from_point(point: float, ranks: list) -> int:
    level = 1
    for i, r in enumerate(ranks):
        if point >= r:
            level = i + 1
        else:
            break
    return max(1, min(level, len(ranks)))


def compute_vip_progress(point, cur_level, ranks):
    max_level = len(ranks)
    cur_level = max(1, min(int(cur_level), max_level))
    if cur_level < max_level:
        current_floor = ranks[cur_level - 1]
        next_target = ranks[cur_level]
        next_level = cur_level + 1
        points_needed = max(0.0, next_target - point)
        span = max(1.0, next_target - current_floor)
        progress_pct = min(100.0, max(0.0, ((point - current_floor) / span) * 100.0))
    else:
        current_floor = ranks[max_level - 1]
        next_target = ranks[max_level - 1]
        next_level = cur_level
        points_needed = 0.0
        progress_pct = 100.0
    return cur_level, next_level, current_floor, next_target, points_needed, progress_pct


def fetch_vippoint(access_token, jwt_token, fallback_level=0, fallback_ranks=None):
    params = {'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': access_token}
    headers = {**COMMON_HEADERS, 'Host': 'wlb.tele68.com', 'Authorization': f'Bearer {jwt_token}'}
    resp = requests.get(VIPPOINT_URL, params=params, headers=headers, timeout=15)
    resp.raise_for_status()
    vip_json = resp.json()
    ranks = normalize_ranks(vip_json.get('ranks'), fallback_ranks)
    point = float(vip_json.get('point', 0) or 0)
    point_exchangeable = float(vip_json.get('pointExchangeable', 0) or 0)
    raw_level = vip_json.get('level')
    cur_level = int(raw_level) if raw_level is not None else int(fallback_level or 1)
    if point > 0:
        cur_level = derive_level_from_point(point, ranks)
    cur_level, next_level, current_floor, next_target, points_needed, progress_pct = compute_vip_progress(point, cur_level, ranks)
    return {
        'level': cur_level, 'nextLevel': next_level, 'currentFloor': current_floor,
        'nextTarget': next_target, 'point': point, 'pointExchangeable': point_exchangeable,
        'pointsNeeded': round(points_needed, 5), 'progressPercent': round(progress_pct, 2),
        'ranks': ranks,
        'bonusAmount': vip_json.get('bonusAmount', []),
        'exchangeRatio': vip_json.get('exchangeRatio', []),
        'bonusClaimed': vip_json.get('bonusClaimed', []),
    }


def build_fallback_vip(level, ranks, point=0.0):
    ranks = normalize_ranks(ranks)
    point = float(point or 0)
    cur_level = int(level or 1)
    if point > 0:
        cur_level = derive_level_from_point(point, ranks)
    cur_level, next_level, current_floor, next_target, points_needed, progress_pct = compute_vip_progress(point, cur_level, ranks)
    return {
        'level': cur_level, 'nextLevel': next_level, 'currentFloor': current_floor,
        'nextTarget': next_target, 'point': point, 'pointExchangeable': 0.0,
        'pointsNeeded': round(points_needed, 5), 'progressPercent': round(progress_pct, 2),
        'ranks': ranks, 'bonusAmount': [], 'exchangeRatio': [], 'bonusClaimed': [],
    }


# ---------------- LOGIN / JWT ----------------

def perform_login(username, password):
    pw_md5 = ensure_md5(password)
    params = {'c': '3', 'un': username.strip(), 'pw': pw_md5, 'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': ''}
    resp = requests.get(LOGIN_URL, params=params, headers=COMMON_HEADERS, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    if not data.get('success'):
        return {'success': False, 'errorCode': data.get('errorCode', 'ERR'),
                'message': f"Đăng nhập thất bại (Mã lỗi: {data.get('errorCode', 'N/A')})"}
    session_key = data.get('sessionKey', '')
    session_info = decode_session_key(session_key)
    nickname = session_info.get('nickname') or username.strip()
    return {
        'success': True, 'nickname': nickname, 'accessToken': data.get('accessToken', ''),
        'sessionKey': session_key, 'curLevel': data.get('curLevel', 0),
        'levelRatio': data.get('levelRatio') or DEFAULT_RANKS,
        'account': {
            'nickname': nickname,
            'vinTotal': session_info.get('vinTotal', 0),
            'xuTotal': session_info.get('xuTotal', 0),
            'sessionVippoint': session_info.get('vippoint', 0),
            'ipAddress': session_info.get('ipAddress', ''),
            'createTime': session_info.get('createTime', ''),
        },
    }


def fetch_jwt_token(nickname, access_token):
    if not nickname or not access_token:
        return {'success': False, 'message': 'Thiếu nickName hoặc accessToken.'}
    headers = {**COMMON_HEADERS, 'Host': 'wlb.tele68.com', 'Authorization': 'Bearer null'}
    payload = {'nickName': nickname, 'accessToken': access_token}
    resp = requests.post(AUTH_LOGIN_URL, json=payload, headers=headers, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    jwt_token = data.get('token')
    if not jwt_token:
        return {'success': False, 'message': 'Không nhận được JWT token.', 'raw': data}
    return {'success': True, 'jwtToken': jwt_token, 'raw': data}


def parse_json_safe(resp):
    text = (resp.text or '').strip()
    if not text:
        return None, 'Empty response body'
    try:
        return resp.json(), None
    except ValueError as exc:
        return None, f'Non-JSON response (status={resp.status_code}): {text[:160]}'


# ---------------- HISTORY ----------------

def add_to_history(key, session_dict):
    if not isinstance(session_dict, dict):
        return
    sid = session_dict.get('id')
    if sid is None:
        return
    hist = HISTORY_STORE.setdefault(key, [])
    now = int(time.time())
    for item in hist:
        if item.get('id') == sid:
            for k, v in session_dict.items():
                if v is not None and v != []:
                    item[k] = v
            if not item.get('thoi_gian'):
                item['thoi_gian'] = now
            return
    entry = dict(session_dict)
    entry.setdefault('thoi_gian', now)
    hist.insert(0, entry)
    if len(hist) > 100:
        del hist[100:]


def serialize_history(key, limit=20):
    hist = HISTORY_STORE.get(key, [])[:limit]
    out = []
    for h in hist:
        d = h.get('dices') if isinstance(h.get('dices'), list) else []
        ds = sum(int(x) for x in d if isinstance(x, (int, float)))
        raw = str(h.get('resultTruyenThong') or '').upper()
        vn = 'TÀI' if raw == 'TAI' else ('XỈU' if raw == 'XIU' else raw)
        # Extract per-side bettor count from bets array
        bets = h.get('bets') if isinstance(h.get('bets'), list) else []
        tai_players = set()
        xiu_players = set()
        for idx, b in enumerate(bets):
            if not isinstance(b, dict):
                continue
            nick = b.get('nickname') or b.get('userName') or f'_idx{idx}'
            btype = str(b.get('type') or '').upper()
            if btype == 'TAI':
                tai_players.add(nick)
            elif btype == 'XIU':
                xiu_players.add(nick)
        out.append({
            'id': h.get('id'),
            'xuc_xac': d,
            'xuc_xac_1': int(d[0]) if len(d) > 0 else 0,
            'xuc_xac_2': int(d[1]) if len(d) > 1 else 0,
            'xuc_xac_3': int(d[2]) if len(d) > 2 else 0,
            'tong_xuc_xac': ds,
            'tong': ds,
            'ket_qua': raw,
            'ket_qua_vn': vn,
            'jackpot': bool(h.get('isWinJackpot', False)),
            'tongsonguoidattai': len(tai_players),
            'tongsonguoidatxiu': len(xiu_players),
            'thoi_gian': h.get('thoi_gian', 0),
        })
    return out


# ---------------- MINI WEBSOCKET ----------------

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
                self._send_control(0xA, payload); continue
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


# ---------------- SOCKET FETCH (FIXED: full history collection) ----------------

def _sid_num(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return -1


def fetch_socket_game_info(host, path, origin, namespace, jwt_token, timeout=8.0,
                            want_current_session=False, history_key=None,
                            grace_seconds=1.2):
    if not jwt_token:
        return {'success': False, 'error': 'Thiếu JWT token'}

    ws = MiniWebSocket(host, path, origin, timeout=timeout)
    sessions_by_id = {}
    session_info = None          # newest by id (any state)
    newest_settled = None        # newest by id with dices + result
    your_info = None
    your_current_session = None
    other_events = {}
    open_packet = None
    got_basic = False
    grace_until = None

    deadline = time.time() + timeout
    try:
        ws.connect()

        # 1. Read open packet
        while time.time() < deadline:
            msg = ws.recv_text()
            if msg.startswith('0'):
                try:
                    open_packet = json.loads(msg[1:])
                except Exception:
                    open_packet = {'raw': msg[1:]}
                break

        # 2. Auth
        auth_payload = json.dumps({'token': jwt_token}, separators=(',', ':'))
        ws.send_text(f'40{namespace},{auth_payload}')

        # 3. Wait auth ack
        while time.time() < deadline:
            msg = ws.recv_text()
            if msg.startswith(f'40{namespace}'):
                break
            if msg == '2':
                ws.send_text('3')

        # 4. Request current info
        ws.send_text(f'42{namespace},["get-current-my-info",null]')

        prefix = f'42{namespace},'

        # 5. Loop collect (DO NOT break early — collect full burst for history)
        while time.time() < deadline:
            if grace_until is not None and time.time() >= grace_until:
                break
            try:
                msg = ws.recv_text()
            except socket.timeout:
                break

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
                    merged_s = sessions_by_id.get(sid, {})
                    for k, v in event_data.items():
                        if v is not None and v != []:
                            merged_s[k] = v
                    sessions_by_id[sid] = merged_s
                    cur = merged_s
                else:
                    cur = event_data

                # Track newest overall by id
                if session_info is None:
                    session_info = cur
                elif sid is not None and session_info.get('id') is not None:
                    if _sid_num(sid) > _sid_num(session_info.get('id')):
                        session_info = cur

                # Track newest settled + save every settled session to history
                if cur.get('dices') and cur.get('resultTruyenThong'):
                    if newest_settled is None or _sid_num(cur.get('id')) > _sid_num(newest_settled.get('id')):
                        newest_settled = cur
                    if history_key:
                        add_to_history(history_key, cur)

            elif event_name == 'your-info' and isinstance(event_data, dict):
                your_info = event_data
            elif event_name == 'your-current-session-info' and isinstance(event_data, dict):
                your_current_session = event_data
            else:
                other_events[event_name] = event_data

            # Trigger grace timer once we have basics — then keep collecting
            if (session_info is not None and your_info is not None
                    and (not want_current_session or your_current_session is not None)):
                if not got_basic:
                    got_basic = True
                    grace_until = time.time() + grace_seconds
                    try:
                        ws.sock.settimeout(grace_seconds)
                    except Exception:
                        pass

        return {
            'success': bool(session_info is not None or newest_settled is not None or your_info is not None),
            'open': open_packet,
            'session_info': session_info,
            'newest_settled': newest_settled,
            'your_info': your_info,
            'your_current_session': your_current_session,
            'other_events': other_events,
        }
    except Exception as exc:
        return {'success': False, 'error': f'Lỗi WebSocket: {exc}'}
    finally:
        ws.close()


# ---------------- GIFTCODE / BANK / WALLET / WITHDRAW / CASHIN ----------------

def redeem_giftcode(access_token, jwt_token, code):
    code = (code or '').strip().upper()
    if not code:
        return {'success': False, 'statusCode': 400, 'message': 'Vui lòng nhập mã code LC79.', 'error': 'Bad Request'}
    params = {'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': access_token}
    headers = {**COMMON_HEADERS, 'Host': 'gameapi.tele68.com', 'Authorization': f'Bearer {jwt_token}'}
    resp = requests.post(GIFTCODE_URL, params=params, json={'code': code, 'captcha': ''}, headers=headers, timeout=15)
    data, err = parse_json_safe(resp)
    if data is None:
        return {'success': False, 'statusCode': resp.status_code, 'message': f'Phản hồi không hợp lệ ({err})', 'error': 'Invalid Response'}
    status_code = data.get('statusCode', resp.status_code)
    is_ok = (resp.status_code == 200 and status_code in (None, 200) and not data.get('error'))
    return {'success': bool(is_ok), 'statusCode': status_code,
            'message': data.get('message') or ('Nhập mã thành công!' if is_ok else 'Nhập mã thất bại.'),
            'error': data.get('error', '' if is_ok else 'Bad Request'), 'data': data}


def fetch_list_banks(access_token, jwt_token):
    params = {'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': access_token}
    headers = {**COMMON_HEADERS, 'Host': 'wlb.tele68.com'}
    if jwt_token:
        headers['Authorization'] = f'Bearer {jwt_token}'
    try:
        resp = requests.get(LIST_BANK_URL, params=params, headers=headers, timeout=15)
    except requests.RequestException as exc:
        return {'success': False, 'error': f'Lỗi list-bank: {exc}', 'data': []}
    data, err = parse_json_safe(resp)
    if data is None:
        return {'success': False, 'error': f'list-bank: {err}', 'data': []}
    if isinstance(data, list):
        return {'success': True, 'data': data}
    if isinstance(data, dict):
        for k in ('data', 'banks', 'listBank', 'bankList', 'list'):
            if isinstance(data.get(k), list):
                return {'success': True, 'data': data[k]}
    return {'success': False, 'error': 'list-bank: format unknown', 'data': []}


def fetch_linked_wallets(access_token, jwt_token):
    if not jwt_token:
        return {'success': False, 'error': 'Thiếu jwt_token', 'data': []}
    params = {'type': 'bank', 'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': access_token}
    headers = {**COMMON_HEADERS, 'Host': 'gameapi.tele68.com', 'Authorization': f'Bearer {jwt_token}'}
    try:
        resp = requests.get(WALLET_USED_URL, params=params, headers=headers, timeout=15)
    except requests.RequestException as exc:
        return {'success': False, 'error': f'Lỗi wallet-used: {exc}', 'data': []}
    if resp.status_code in (200, 204) and not (resp.text or '').strip():
        return {'success': True, 'data': []}
    data, err = parse_json_safe(resp)
    if data is None:
        return {'success': False, 'error': f'wallet-used: {err}', 'data': []}
    if isinstance(data, list):
        return {'success': True, 'data': data}
    if isinstance(data, dict):
        for k in ('data', 'wallets', 'walletUsed', 'list'):
            if isinstance(data.get(k), list):
                return {'success': True, 'data': data[k]}
    return {'success': False, 'error': 'wallet-used: format unknown', 'data': []}


def perform_withdraw(access_token, jwt_token, bank_type, number, name, amount, otp=''):
    bank_type = (bank_type or '').strip().upper()
    number = (number or '').strip()
    name = (name or '').strip().upper()
    otp = (otp or '').strip()
    if not bank_type or not number or not name or not amount or int(amount) <= 0:
        return {'success': False, 'code': 400, 'message': 'Thiếu thông tin rút tiền.', 'current_money': None, 'raw': {}}
    params = {'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': access_token}
    headers = {**COMMON_HEADERS, 'Host': 'gameapi.tele68.com', 'Authorization': f'Bearer {jwt_token}'}
    payload = {'type': bank_type, 'number': number, 'name': name, 'amount': int(amount), 'otp': otp}
    try:
        resp = requests.post(CASHOUT_BANK_URL, params=params, json=payload, headers=headers, timeout=15)
    except requests.RequestException as exc:
        return {'success': False, 'code': -1, 'message': f'Lỗi cash-out: {exc}', 'current_money': None, 'raw': {}}
    data, err = parse_json_safe(resp)
    if data is None:
        return {'success': False, 'code': resp.status_code, 'message': f'Phản hồi không hợp lệ ({err})', 'current_money': None, 'raw': {}}
    code = data.get('code')
    message = data.get('message', '')
    current_money = data.get('current_money')
    is_ok = (resp.status_code in (200, 201) and (code is None or (isinstance(code, (int, float)) and code >= 0))
             and not any(bad in (message or '').lower() for bad in ('chưa đủ điều kiện', 'không hợp lệ', 'thất bại', 'lỗi', 'không đủ')))
    return {'success': bool(is_ok), 'code': code,
            'message': message or ('Rút tiền thành công!' if is_ok else 'Rút tiền thất bại.'),
            'current_money': current_money, 'raw': data}


def perform_cashin(access_token, jwt_token, amount):
    if not amount or int(amount) <= 0:
        return {'success': False, 'code': 400, 'message': 'Số tiền nạp phải lớn hơn 0.', 'data': {}}
    params = {'amount': int(amount), 'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': access_token}
    headers = {**COMMON_HEADERS, 'Host': 'gameapi.tele68.com', 'Authorization': f'Bearer {jwt_token}'}
    try:
        resp = requests.get(CASHIN_BANK_URL, params=params, headers=headers, timeout=15)
    except requests.RequestException as exc:
        return {'success': False, 'code': -1, 'message': f'Lỗi cash-in: {exc}', 'data': {}}
    data, err = parse_json_safe(resp)
    if data is None:
        return {'success': False, 'code': resp.status_code, 'message': f'Phản hồi không hợp lệ ({err})', 'data': {}}
    code = data.get('code')
    message = data.get('message', '')
    payload_data = data.get('data') if isinstance(data.get('data'), dict) else {}
    is_ok = (resp.status_code in (200, 201) and (code == 0 or code is None or (isinstance(code, (int, float)) and code >= 0)) and bool(payload_data))
    return {'success': bool(is_ok), 'code': code,
            'message': message or ('Tạo mã QR thành công!' if is_ok else 'Tạo mã QR thất bại.'),
            'data': payload_data, 'raw': data}


# ---------------- PAYLOADS / SESSION ----------------

def build_compact_vip_payload(session_record):
    acc = session_record['account']
    vip = session_record['vip']
    return {
        'trang_thai': True, 'api_version': API_VERSION,
        'tai_khoan': acc.get('nickname', ''),
        'so_du_vin': acc.get('vinTotal', 0), 'so_du_xu': acc.get('xuTotal', 0),
        'vip_hien_tai': vip.get('level', 1), 'vip_tiep_theo': vip.get('nextLevel', 1),
        'moc_vip_hien_tai': vip.get('currentFloor', 0),
        'diem_vippoint': vip.get('point', 0), 'diem_doi_thuong': vip.get('pointExchangeable', 0),
        'diem_can_len_vip': vip.get('pointsNeeded', 0), 'moc_vip_tiep_theo': vip.get('nextTarget', 0),
        'tien_do_phan_tram': vip.get('progressPercent', 0),
        'access_token': session_record['tokens'].get('accessToken', ''),
        'jwt_token': session_record['tokens'].get('jwtToken', ''),
    }


def get_session_by_token():
    token = (request.args.get('token') or request.headers.get('X-HDX-Token') or '').strip()
    if not token:
        return None, (jsonify({'trang_thai': False, 'loi': 'Thieu tham so token', 'success': False}), 400)
    record = SESSION_STORE.get(token)
    if not record:
        return None, (jsonify({'trang_thai': False, 'loi': 'Token khong hop le hoac het phien', 'success': False}), 401)
    return record, None


# ---------------- ROUTES ----------------

@app.after_request
def add_no_cache(resp):
    if request.path == '/' or request.path.endswith('.html'):
        resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        resp.headers['Pragma'] = 'no-cache'
        resp.headers['Expires'] = '0'
    return resp


@app.route('/')
def index():
    return send_from_directory(os.path.dirname(os.path.abspath(__file__)), 'index.html')


@app.route('/api/login', methods=['POST'])
def api_login():
    payload = request.get_json(silent=True) or {}
    username = (payload.get('un') or '').strip()
    password = (payload.get('pw') or '').strip()
    if not username or not password:
        return jsonify({'success': False, 'message': 'Vui lòng nhập đầy đủ tài khoản và mật khẩu.'}), 400
    try:
        login_res = perform_login(username, password)
        if not login_res.get('success'):
            return jsonify(login_res), 401
        token_res = fetch_jwt_token(login_res['nickname'], login_res['accessToken'])
        if not token_res.get('success'):
            return jsonify(token_res), 401
        try:
            vip_data = fetch_vippoint(login_res['accessToken'], token_res['jwtToken'], login_res['curLevel'], login_res['levelRatio'])
        except Exception:
            vip_data = build_fallback_vip(login_res['curLevel'], login_res['levelRatio'], login_res['account'].get('sessionVippoint', 0) or 0)
        hdx_token = generate_hdx_token()
        SESSION_STORE[hdx_token] = {
            'hdxToken': hdx_token, 'account': login_res['account'], 'vip': vip_data,
            'tokens': {'accessToken': login_res['accessToken'], 'jwtToken': token_res['jwtToken']},
        }
        return jsonify({'success': True, 'api_version': API_VERSION, 'hdxToken': hdx_token,
                        'account': login_res['account'], 'vip': vip_data,
                        'tokens': {'accessToken': login_res['accessToken'], 'jwtToken': token_res['jwtToken']}})
    except requests.RequestException as exc:
        return jsonify({'success': False, 'message': 'Lỗi kết nối LC79.', 'detail': str(exc)}), 502
    except Exception as exc:
        return jsonify({'success': False, 'message': 'Lỗi xử lý.', 'detail': str(exc)}), 500


@app.route('/api/restore', methods=['POST'])
def api_restore():
    body = request.get_json(silent=True) or {}
    access = (body.get('accessToken') or '').strip()
    jwt = (body.get('jwtToken') or '').strip()
    nickname = (body.get('nickname') or '').strip()
    if not access or not jwt or not nickname:
        return jsonify({'success': False, 'message': 'Thiếu token để khôi phục phiên.'}), 400
    try:
        vip_data = fetch_vippoint(access, jwt, fallback_level=1, fallback_ranks=DEFAULT_RANKS)
    except Exception as exc:
        return jsonify({'success': False, 'message': 'Token đã hết hạn hoặc không hợp lệ.', 'detail': str(exc)}), 401
    acc_in = body.get('account') if isinstance(body.get('account'), dict) else {}
    account = {
        'nickname': nickname,
        'vinTotal': acc_in.get('vinTotal', 0),
        'xuTotal': acc_in.get('xuTotal', 0),
        'sessionVippoint': acc_in.get('sessionVippoint', 0),
        'ipAddress': acc_in.get('ipAddress', ''),
        'createTime': acc_in.get('createTime', ''),
    }
    hdx = generate_hdx_token()
    SESSION_STORE[hdx] = {
        'hdxToken': hdx, 'account': account, 'vip': vip_data,
        'tokens': {'accessToken': access, 'jwtToken': jwt},
    }
    return jsonify({'success': True, 'api_version': API_VERSION, 'hdxToken': hdx,
                    'account': account, 'vip': vip_data,
                    'tokens': {'accessToken': access, 'jwtToken': jwt}})


@app.route('/api/huydaixuvn/lc79/me', methods=['GET'])
def hdx_lc79_me():
    record, err = get_session_by_token()
    if err:
        return err
    try:
        record['vip'] = fetch_vippoint(record['tokens']['accessToken'], record['tokens']['jwtToken'],
                                       record['vip'].get('level', 1), record['vip'].get('ranks'))
    except Exception:
        pass
    return jsonify({'success': True, 'api_version': API_VERSION, 'hdxToken': record['hdxToken'],
                    'account': record['account'], 'vip': record['vip'], 'tokens': record['tokens']})


@app.route('/api/huydaixuvn/lc79/login', methods=['GET'])
def hdx_lc79_login():
    record, err = get_session_by_token()
    if err:
        return err
    try:
        record['vip'] = fetch_vippoint(record['tokens']['accessToken'], record['tokens']['jwtToken'],
                                       record['vip'].get('level', 1), record['vip'].get('ranks'))
    except Exception:
        pass
    compact = build_compact_vip_payload(record)
    return app.response_class(response=json.dumps(compact, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')


@app.route('/api/huydaixuvn/lc79/jwt', methods=['GET'])
def hdx_lc79_jwt():
    record, err = get_session_by_token()
    if err:
        return err
    payload = {'trang_thai': True, 'api_version': API_VERSION,
               'tai_khoan': record['account'].get('nickname', ''),
               'access_token': record['tokens'].get('accessToken', ''),
               'jwt_token': record['tokens'].get('jwtToken', '')}
    return app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')


@app.route('/api/huydaixuvn/lc79/vippoint', methods=['GET'])
def hdx_lc79_vippoint():
    record, err = get_session_by_token()
    if err:
        return err
    try:
        record['vip'] = fetch_vippoint(record['tokens']['accessToken'], record['tokens']['jwtToken'],
                                       record['vip'].get('level', 1), record['vip'].get('ranks'))
    except Exception:
        pass
    compact = build_compact_vip_payload(record)
    return app.response_class(response=json.dumps(compact, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')


@app.route('/api/huydaixuvn/lc79/giftcode', methods=['GET', 'POST'])
def hdx_lc79_giftcode():
    record, err = get_session_by_token()
    if err:
        return err
    if request.method == 'GET':
        code = (request.args.get('code') or '').strip()
    else:
        body = request.get_json(silent=True) or {}
        code = (body.get('code') or request.args.get('code') or '').strip()
    if not code:
        return jsonify({'trang_thai': False, 'loi': 'Thieu tham so code'}), 400
    try:
        res = redeem_giftcode(record['tokens']['accessToken'], record['tokens']['jwtToken'], code)
        payload = {'trang_thai': bool(res.get('success')), 'api_version': API_VERSION,
                   'ma_code': code.upper(), 'status_code': res.get('statusCode'),
                   'thong_bao': res.get('message', ''),
                   'loi': res.get('error', '') or ('' if res.get('success') else res.get('message', ''))}
        return app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                                  status=200, mimetype='application/json; charset=utf-8')
    except requests.RequestException as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi kết nối: {exc}'}), 502
    except Exception as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi xử lý: {exc}'}), 500


@app.route('/api/huydaixuvn/lc79/banks', methods=['GET'])
def hdx_lc79_banks():
    record, err = get_session_by_token()
    if err:
        return err
    res = fetch_list_banks(record['tokens']['accessToken'], record['tokens']['jwtToken'])
    if not res.get('success'):
        return jsonify({'trang_thai': False, 'loi': res.get('error', 'Lỗi tải list bank'), 'ngan_hang': []}), 502
    banks = res.get('data', [])
    payload = {'trang_thai': True, 'api_version': API_VERSION, 'so_luong': len(banks), 'ngan_hang': banks}
    return app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')


@app.route('/api/huydaixuvn/lc79/wallets', methods=['GET'])
def hdx_lc79_wallets():
    record, err = get_session_by_token()
    if err:
        return err
    res = fetch_linked_wallets(record['tokens']['accessToken'], record['tokens']['jwtToken'])
    if not res.get('success'):
        return jsonify({'trang_thai': False, 'loi': res.get('error', 'Lỗi tải ví'), 'vi_da_lien_ket': []}), 502
    wallets = res.get('data', [])
    payload = {'trang_thai': True, 'api_version': API_VERSION, 'so_luong': len(wallets), 'vi_da_lien_ket': wallets}
    return app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')


@app.route('/api/huydaixuvn/lc79/withdraw', methods=['GET', 'POST'])
def hdx_lc79_withdraw():
    record, err = get_session_by_token()
    if err:
        return err
    if request.method == 'GET':
        bank_type = (request.args.get('type') or request.args.get('bank') or '').strip()
        number = (request.args.get('number') or '').strip()
        name = (request.args.get('name') or '').strip()
        amount_raw = request.args.get('amount') or '0'
        otp = (request.args.get('otp') or '').strip()
    else:
        body = request.get_json(silent=True) or {}
        bank_type = (body.get('type') or body.get('bank') or request.args.get('type') or '').strip()
        number = (body.get('number') or request.args.get('number') or '').strip()
        name = (body.get('name') or request.args.get('name') or '').strip()
        amount_raw = body.get('amount') or request.args.get('amount') or '0'
        otp = (body.get('otp') or request.args.get('otp') or '').strip()
    try:
        amount = int(float(str(amount_raw).replace(',', '').replace('.', '') or 0))
    except (TypeError, ValueError):
        amount = 0
    if not bank_type or not number or not name or amount <= 0:
        return jsonify({'trang_thai': False, 'loi': 'Thieu thong tin rut tien'}), 400
    try:
        res = perform_withdraw(record['tokens']['accessToken'], record['tokens']['jwtToken'],
                               bank_type, number, name, amount, otp)
        payload = {'trang_thai': bool(res.get('success')), 'api_version': API_VERSION,
                   'code': res.get('code'), 'thong_bao': res.get('message', ''),
                   'current_money': res.get('current_money'),
                   'loi': '' if res.get('success') else res.get('message', ''),
                   'chi_tiet': res.get('raw', {})}
        return app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                                  status=200, mimetype='application/json; charset=utf-8')
    except requests.RequestException as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi kết nối: {exc}'}), 502
    except Exception as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi xử lý: {exc}'}), 500


@app.route('/api/huydaixuvn/lc79/cashin', methods=['GET', 'POST'])
def hdx_lc79_cashin():
    record, err = get_session_by_token()
    if err:
        return err
    if request.method == 'GET':
        amount_raw = request.args.get('amount') or '0'
    else:
        body = request.get_json(silent=True) or {}
        amount_raw = body.get('amount') or request.args.get('amount') or '0'
    try:
        amount = int(float(str(amount_raw).replace(',', '').replace('.', '') or 0))
    except (TypeError, ValueError):
        amount = 0
    if amount <= 0:
        return jsonify({'trang_thai': False, 'loi': 'Thieu tham so amount'}), 400
    try:
        res = perform_cashin(record['tokens']['accessToken'], record['tokens']['jwtToken'], amount)
        data = res.get('data') or {}
        qr_b64 = data.get('qr_base64') or data.get('qr') or ''
        qr_image_url = qr_b64 if str(qr_b64).startswith('data:image') else (f'data:image/png;base64,{qr_b64}' if qr_b64 else '')
        payload = {'trang_thai': bool(res.get('success')), 'api_version': API_VERSION,
                   'so_tien': amount, 'code': res.get('code'),
                   'thong_bao': res.get('message', ''),
                   'loi': '' if res.get('success') else res.get('message', ''),
                   'ngan_hang': data.get('type', ''),
                   'so_tai_khoan': data.get('receiver', ''),
                   'ten_tai_khoan': data.get('name', ''),
                   'noi_dung': data.get('msg', ''),
                   'qr_base64': qr_b64, 'qr_image_url': qr_image_url,
                   'url': data.get('url', ''), 'qr_link': data.get('qr_link', ''),
                   'random_number': data.get('random_number'),
                   'list_bank': data.get('list_bank', []),
                   'het_han': data.get('expired', 0), 'chi_tiet': data}
        return app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                                  status=200, mimetype='application/json; charset=utf-8')
    except requests.RequestException as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi kết nối: {exc}'}), 502
    except Exception as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi xử lý: {exc}'}), 500


# ---------------- TÀI XỈU (FIXED) ----------------

def _extract_tx_payload(target, yi, record, history_key):
    """Shared builder for TX / TXMD5 flat response."""
    dices = target.get('dices') if isinstance(target.get('dices'), list) else []
    d = (list(dices) + [0, 0, 0])[:3]
    d1, d2, d3 = int(d[0] or 0), int(d[1] or 0), int(d[2] or 0)
    dice_sum = d1 + d2 + d3
    raw_result = str(target.get('resultTruyenThong') or '').upper()
    ket_qua_vn = 'TÀI' if raw_result == 'TAI' else ('XỈU' if raw_result == 'XIU' else raw_result)

    bets = target.get('bets') if isinstance(target.get('bets'), list) else []
    tai_players = set()
    xiu_players = set()
    tong_tai = 0
    tong_xiu = 0
    max_bet = 0
    for idx, b in enumerate(bets):
        if not isinstance(b, dict):
            continue
        amt = int(b.get('realBetAmount', b.get('amount', 0)) or 0)
        btype = str(b.get('type') or '').upper()
        nick = b.get('nickname') or b.get('userName') or f'_idx{idx}'
        if btype == 'TAI':
            tong_tai += amt
            tai_players.add(nick)
        elif btype == 'XIU':
            tong_xiu += amt
            xiu_players.add(nick)
        if amt > max_bet:
            max_bet = amt

    return {
        'dices': d, 'd1': d1, 'd2': d2, 'd3': d3,
        'dice_sum': dice_sum,
        'raw_result': raw_result, 'ket_qua_vn': ket_qua_vn,
        'tongsonguoidattai': len(tai_players),
        'tongsonguoidatxiu': len(xiu_players),
        'tong_tai': tong_tai, 'tong_xiu': tong_xiu,
        'bet_count': len(bets),
        'max_bet': max_bet,
    }


@app.route('/api/huydaixuvn/lc79/taixiu', methods=['GET'])
def hdx_lc79_taixiu():
    record, err = get_session_by_token()
    if err:
        return err
    timeout = 8.0
    try:
        timeout = max(2.0, min(float(request.args.get('timeout') or 8.0), 15.0))
    except (TypeError, ValueError):
        timeout = 8.0
    res = fetch_socket_game_info(TX_WS_HOST, TX_WS_PATH, TX_WS_ORIGIN, TX_NAMESPACE,
                                 record['tokens']['jwtToken'], timeout=timeout,
                                 want_current_session=False, history_key='tx')
    if not res.get('success'):
        return jsonify({'trang_thai': False, 'api_version': API_VERSION,
                        'loi': res.get('error', 'Không lấy được phiên TX')}), 502

    si = res.get('session_info') or {}
    ns = res.get('newest_settled') or {}
    yi = res.get('your_info') or {}

    # Target = newest settled if available, else current session
    if ns.get('dices') and ns.get('resultTruyenThong'):
        target = ns
    elif si.get('dices') and si.get('resultTruyenThong'):
        target = si
    else:
        target = ns if ns else si

    info = _extract_tx_payload(target, yi, record, 'tx')

    # Ensure target is saved in history
    if target.get('id') is not None and info['dices'] and info['raw_result']:
        add_to_history('tx', {
            'id': target.get('id'),
            'dices': info['dices'],
            'resultTruyenThong': info['raw_result'],
            'isWinJackpot': bool(target.get('isWinJackpot', False)),
            'bets': target.get('bets', []),
        })

    payload = {
        'trang_thai': True,
        'api_version': API_VERSION,
        # --- FLAT FIELDS theo yêu cầu (phiên mới nhất đã có kết quả) ---
        'phien': target.get('id'),
        'xuc_xac_1': info['d1'],
        'xuc_xac_2': info['d2'],
        'xuc_xac_3': info['d3'],
        'tong': info['dice_sum'],
        'ket_qua': info['raw_result'],
        'ket_qua_vn': info['ket_qua_vn'],
        'tongsonguoidatxiu': info['tongsonguoidatxiu'],
        'tongsonguoidattai': info['tongsonguoidattai'],
        # --- Detailed info ---
        'phien_hien_tai': {
            'id': si.get('id'),
            'xuc_xac': info['dices'],
            'xuc_xac_1': info['d1'],
            'xuc_xac_2': info['d2'],
            'xuc_xac_3': info['d3'],
            'tong_xuc_xac': info['dice_sum'],
            'tong': info['dice_sum'],
            'ket_qua': info['raw_result'],
            'ket_qua_vn': info['ket_qua_vn'],
            'trang_thai_phien': si.get('state', ''),
            'jackpot': bool(target.get('isWinJackpot', False)),
            'settled_balance': target.get('settledBalance', 0),
            'so_nguoi_dat': info['bet_count'],
            'tongsonguoidattai': info['tongsonguoidattai'],
            'tongsonguoidatxiu': info['tongsonguoidatxiu'],
            'tong_dat_tai': info['tong_tai'],
            'tong_dat_xiu': info['tong_xiu'],
            'tong_cuoc': info['tong_tai'] + info['tong_xiu'],
        },
        'tai_khoan': {
            'balance': yi.get('balance', 0),
            'nickname': yi.get('nickname', record['account'].get('nickname', '')),
            'avatar': yi.get('avatar', 0),
        },
        'lich_su': serialize_history('tx', 20),
    }
    return app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')


# ---------------- TÀI XỈU MD5 (FIXED) ----------------

@app.route('/api/huydaixuvn/lc79/taixiumd5', methods=['GET'])
def hdx_lc79_taixiumd5():
    record, err = get_session_by_token()
    if err:
        return err
    timeout = 8.0
    try:
        timeout = max(2.0, min(float(request.args.get('timeout') or 8.0), 15.0))
    except (TypeError, ValueError):
        timeout = 8.0
    res = fetch_socket_game_info(TXMD5_WS_HOST, TXMD5_WS_PATH, TXMD5_WS_ORIGIN, TXMD5_NAMESPACE,
                                 record['tokens']['jwtToken'], timeout=timeout,
                                 want_current_session=True, history_key='txmd5')
    if not res.get('success'):
        return jsonify({'trang_thai': False, 'api_version': API_VERSION,
                        'loi': res.get('error', 'Không lấy được phiên TXMD5')}), 502

    si = res.get('session_info') or {}
    ns = res.get('newest_settled') or {}
    yi = res.get('your_info') or {}
    cs = res.get('your_current_session') or {}

    if ns.get('dices') and ns.get('resultTruyenThong'):
        target = ns
    elif si.get('dices') and si.get('resultTruyenThong'):
        target = si
    else:
        target = ns if ns else si

    info = _extract_tx_payload(target, yi, record, 'txmd5')

    if target.get('id') is not None and info['dices'] and info['raw_result']:
        add_to_history('txmd5', {
            'id': target.get('id'),
            'dices': info['dices'],
            'resultTruyenThong': info['raw_result'],
            'isWinJackpot': bool(target.get('isWinJackpot', False)),
            'bets': target.get('bets', []),
        })

    payload = {
        'trang_thai': True,
        'api_version': API_VERSION,
        # --- FLAT FIELDS ---
        'phien': target.get('id'),
        'xuc_xac_1': info['d1'],
        'xuc_xac_2': info['d2'],
        'xuc_xac_3': info['d3'],
        'tong': info['dice_sum'],
        'ket_qua': info['raw_result'],
        'ket_qua_vn': info['ket_qua_vn'],
        'tongsonguoidatxiu': info['tongsonguoidatxiu'],
        'tongsonguoidattai': info['tongsonguoidattai'],
        # --- Detailed info ---
        'phien_hien_tai': {
            'id': si.get('id'),
            'trang_thai_phien': si.get('state', ''),
            'md5': si.get('md5', ''),
            'sub_tick': si.get('subTick'),
            'xuc_xac': info['dices'],
            'xuc_xac_1': info['d1'],
            'xuc_xac_2': info['d2'],
            'xuc_xac_3': info['d3'],
            'tong_xuc_xac': info['dice_sum'],
            'tong': info['dice_sum'],
            'ket_qua': info['raw_result'],
            'ket_qua_vn': info['ket_qua_vn'],
            'jackpot': bool(target.get('isWinJackpot', False)),
            'settled_balance': target.get('settledBalance', 0),
            'so_nguoi_dat': info['bet_count'],
            'tongsonguoidattai': info['tongsonguoidattai'],
            'tongsonguoidatxiu': info['tongsonguoidatxiu'],
            'tong_dat_tai': info['tong_tai'],
            'tong_dat_xiu': info['tong_xiu'],
            'tong_cuoc': info['tong_tai'] + info['tong_xiu'],
            'cuoc_lon_nhat': info['max_bet'],
        },
        'phien_cua_ban': {
            'sessionId': cs.get('sessionId', si.get('id')),
            'betAmount': cs.get('betAmount', 0),
            'refundAmount': cs.get('refundAmount', 0),
            'type': cs.get('type'),
            'won': cs.get('won', 0),
            'wonJackpot': cs.get('wonJackpot', 0),
            'streakType': cs.get('streakType', ''),
            'streakLength': cs.get('streakLength', 0),
            'dices': cs.get('dices'),
        },
        'tai_khoan': {
            'balance': yi.get('balance', 0),
            'nickname': yi.get('nickname', record['account'].get('nickname', '')),
            'avatar': yi.get('avatar', 0),
        },
        'lich_su': serialize_history('txmd5', 20),
    }
    return app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')


if __name__ == '__main__':
    print(f'HuyDaiXuVN LC79 Server v{API_VERSION} chạy tại: http://127.0.0.1:5000')
    app.run(host='0.0.0.0', port=5000, debug=False)