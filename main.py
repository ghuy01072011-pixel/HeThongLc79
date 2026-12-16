import base64
import hashlib
import json
import os
import requests
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

LOGIN_URL = 'https://apifo88daigia.tele68.com/api'
AUTH_LOGIN_URL = 'https://wlb.tele68.com/v1/lobby/auth/login?cp=R&cl=R&pf=ios&at='
VIPPOINT_URL = 'https://wlb.tele68.com/v1/lobby/vippoint'
DEFAULT_RANKS = [0, 10, 50, 100, 500, 1000, 5000, 15000, 50000]

COMMON_HEADERS = {
    'User-Agent': 'Brothers/0 CFNetwork/3896.100.1.2.1 Darwin/27.0.0',
    'Accept': '*/*',
    'Accept-Language': 'vi-VN,vi;q=0.9',
    'Content-Type': 'application/json',
    'Cache-Control': 'no-cache',
}

app = Flask(__name__, static_folder='.')
CORS(app)


# --- 1. MODULE LOGIN & DECODE SESSION KEY ---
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


def perform_login(username: str, password: str) -> dict:
    pw_md5 = ensure_md5(password)
    params = {
        'c': '3',
        'un': username.strip(),
        'pw': pw_md5,
        'cp': 'R',
        'cl': 'R',
        'pf': 'ios',
        'at': '',
    }

    resp = requests.get(LOGIN_URL, params=params, headers=COMMON_HEADERS, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    if not data.get('success'):
        return {
            'success': False,
            'errorCode': data.get('errorCode', 'ERR'),
            'message': f"Đăng nhập thất bại (Mã lỗi: {data.get('errorCode', 'N/A')})",
        }

    session_key = data.get('sessionKey', '')
    session_info = decode_session_key(session_key)
    nickname = session_info.get('nickname') or username.strip()

    return {
        'success': True,
        'nickname': nickname,
        'accessToken': data.get('accessToken', ''),
        'sessionKey': session_key,
        'curLevel': data.get('curLevel', 0),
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


# --- 2. MODULE TOKEN (LẤY JWT BEARER) ---
def fetch_jwt_token(nickname: str, access_token: str) -> dict:
    if not nickname or not access_token:
        return {
            'success': False,
            'message': 'Thiếu nickName hoặc accessToken để lấy JWT token.',
        }

    headers = {
        **COMMON_HEADERS,
        'Host': 'wlb.tele68.com',
        'Authorization': 'Bearer null',
    }
    payload = {
        'nickName': nickname,
        'accessToken': access_token,
    }

    resp = requests.post(AUTH_LOGIN_URL, json=payload, headers=headers, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    jwt_token = data.get('token')
    if not jwt_token:
        return {
            'success': False,
            'message': 'Không nhận được JWT token từ /v1/lobby/auth/login.',
            'raw': data,
        }

    return {
        'success': True,
        'jwtToken': jwt_token,
        'raw': data,
    }


# --- 3. MODULE VIPPOINT ---
def fetch_vippoint(access_token: str, jwt_token: str, fallback_level: int = 0, fallback_ranks: list = None) -> dict:
    params = {
        'cp': 'R',
        'cl': 'R',
        'pf': 'ios',
        'at': access_token,
    }
    headers = {
        **COMMON_HEADERS,
        'Host': 'wlb.tele68.com',
        'Authorization': f'Bearer {jwt_token}',
    }

    resp = requests.get(VIPPOINT_URL, params=params, headers=headers, timeout=15)
    resp.raise_for_status()
    vip_json = resp.json()

    cur_level = int(vip_json.get('level', fallback_level or 0))
    point = float(vip_json.get('point', 0))
    point_exchangeable = float(vip_json.get('pointExchangeable', 0))
    ranks = vip_json.get('ranks') or fallback_ranks or DEFAULT_RANKS

    next_level = cur_level + 1
    if next_level < len(ranks):
        current_floor = float(ranks[cur_level]) if cur_level < len(ranks) else 0.0
        next_target = float(ranks[next_level])
        points_needed = max(0.0, next_target - point)
        span = max(1.0, next_target - current_floor)
        progress_pct = min(100.0, max(0.0, ((point - current_floor) / span) * 100.0))
    else:
        next_level = cur_level
        next_target = float(ranks[-1]) if ranks else point
        points_needed = 0.0
        progress_pct = 100.0

    return {
        'level': cur_level,
        'nextLevel': next_level,
        'point': point,
        'pointExchangeable': point_exchangeable,
        'nextTarget': next_target,
        'pointsNeeded': round(points_needed, 5),
        'progressPercent': round(progress_pct, 2),
        'ranks': ranks,
        'bonusAmount': vip_json.get('bonusAmount', []),
        'exchangeRatio': vip_json.get('exchangeRatio', []),
        'bonusClaimed': vip_json.get('bonusClaimed', []),
    }


# --- 4. ROUTES ---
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

        vip_data = fetch_vippoint(
            access_token=login_res['accessToken'],
            jwt_token=token_res['jwtToken'],
            fallback_level=login_res['curLevel'],
            fallback_ranks=login_res['levelRatio'],
        )

        return jsonify({
            'success': True,
            'account': login_res['account'],
            'vip': vip_data,
            'tokens': {
                'accessToken': login_res['accessToken'],
                'jwtToken': token_res['jwtToken'],
            },
        })

    except requests.RequestException as exc:
        return jsonify({
            'success': False,
            'message': 'Lỗi kết nối tới máy chủ LC79.',
            'detail': str(exc),
        }), 502
    except Exception as exc:
        return jsonify({
            'success': False,
            'message': 'Lỗi xử lý dữ liệu hệ thống.',
            'detail': str(exc),
        }), 500


if __name__ == '__main__':
    print('LC79 VIP Server đang chạy tại: http://127.0.0.1:5000')
    app.run(host='0.0.0.0', port=5000, debug=False)