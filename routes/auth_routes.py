import requests
from flask import Blueprint, current_app, jsonify, request
from config import API_VERSION, DEFAULT_RANKS
from services.auth_vip import build_fallback_vip, fetch_jwt_token, fetch_vippoint, perform_login
from services.session_store import (
    SESSION_STORE,
    build_compact_vip_payload,
    generate_hdx_token,
    get_session_by_token,
    json_compact_response,
)

auth_bp = Blueprint('auth_bp', __name__)


@auth_bp.route('/api/login', methods=['POST'])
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


@auth_bp.route('/api/restore', methods=['POST'])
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


@auth_bp.route('/api/huydaixuvn/lc79/me', methods=['GET'])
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


@auth_bp.route('/api/huydaixuvn/lc79/login', methods=['GET'])
def hdx_lc79_login():
    record, err = get_session_by_token()
    if err:
        return err
    try:
        record['vip'] = fetch_vippoint(record['tokens']['accessToken'], record['tokens']['jwtToken'],
                                       record['vip'].get('level', 1), record['vip'].get('ranks'))
    except Exception:
        pass
    return json_compact_response(current_app, build_compact_vip_payload(record))


@auth_bp.route('/api/huydaixuvn/lc79/jwt', methods=['GET'])
def hdx_lc79_jwt():
    record, err = get_session_by_token()
    if err:
        return err
    payload = {'trang_thai': True, 'api_version': API_VERSION,
               'tai_khoan': record['account'].get('nickname', ''),
               'access_token': record['tokens'].get('accessToken', ''),
               'jwt_token': record['tokens'].get('jwtToken', '')}
    return json_compact_response(current_app, payload)


@auth_bp.route('/api/huydaixuvn/lc79/vippoint', methods=['GET'])
def hdx_lc79_vippoint():
    record, err = get_session_by_token()
    if err:
        return err
    try:
        record['vip'] = fetch_vippoint(record['tokens']['accessToken'], record['tokens']['jwtToken'],
                                       record['vip'].get('level', 1), record['vip'].get('ranks'))
    except Exception:
        pass
    return json_compact_response(current_app, build_compact_vip_payload(record))
