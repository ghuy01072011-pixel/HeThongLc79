"""LC79 endpoint: hdx_lc79_banks"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("hdx_lc79_banks", __name__)

def hdx_lc79_banks():
    record, err = get_session_by_token()
    if err:
        return err
    res = fetch_list_banks(record['tokens']['accessToken'], record['tokens']['jwtToken'])
    if not res.get('success'):
        return jsonify({'trang_thai': False, 'loi': res.get('error', 'Lỗi tải list bank'), 'ngan_hang': []}), 502
    banks = res.get('data', [])
    payload = {'trang_thai': True, 'api_version': API_VERSION, 'so_luong': len(banks), 'ngan_hang': banks}
    return current_app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')

