import base64
import hashlib
import json
import requests
from config import AUTH_LOGIN_URL, COMMON_HEADERS, DEFAULT_RANKS, LOGIN_URL, VIPPOINT_URL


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
