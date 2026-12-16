"""LC79 endpoint: api_login"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("api_login", __name__)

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

