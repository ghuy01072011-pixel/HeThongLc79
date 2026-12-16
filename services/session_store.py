import json
import secrets
from flask import jsonify, request
from config import API_VERSION

SESSION_STORE = {}
HISTORY_STORE = {'tx': [], 'txmd5': []}


def generate_hdx_token() -> str:
    return f"hdx-{secrets.token_hex(20)}"


def parse_json_safe(resp):
    text = (resp.text or '').strip()
    if not text:
        return None, 'Empty response body'
    try:
        return resp.json(), None
    except ValueError as exc:
        return None, f'Non-JSON response (status={resp.status_code}): {text[:160]}'


def get_session_by_token():
    token = (request.args.get('token') or request.headers.get('X-HDX-Token') or '').strip()
    if not token:
        return None, (jsonify({'trang_thai': False, 'loi': 'Thieu tham so token', 'success': False}), 400)
    record = SESSION_STORE.get(token)
    if not record:
        return None, (jsonify({'trang_thai': False, 'loi': 'Token khong hop le hoac het phien', 'success': False}), 401)
    return record, None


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


def json_compact_response(app, payload, status=200):
    return app.response_class(
        response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
        status=status,
        mimetype='application/json; charset=utf-8'
    )
