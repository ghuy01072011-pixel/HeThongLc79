"""LC79 endpoint: api_restore"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("api_restore", __name__)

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

