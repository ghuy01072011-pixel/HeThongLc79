"""LC79 endpoint: hdx_lc79_wallets"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("hdx_lc79_wallets", __name__)

def hdx_lc79_wallets():
    record, err = get_session_by_token()
    if err:
        return err
    res = fetch_linked_wallets(record['tokens']['accessToken'], record['tokens']['jwtToken'])
    if not res.get('success'):
        return jsonify({'trang_thai': False, 'loi': res.get('error', 'Lỗi tải ví'), 'vi_da_lien_ket': []}), 502
    wallets = res.get('data', [])
    payload = {'trang_thai': True, 'api_version': API_VERSION, 'so_luong': len(wallets), 'vi_da_lien_ket': wallets}
    return current_app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')

