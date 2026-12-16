"""LC79 endpoint: hdx_lc79_withdraw"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("hdx_lc79_withdraw", __name__)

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
        return current_app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                                  status=200, mimetype='application/json; charset=utf-8')
    except requests.RequestException as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi kết nối: {exc}'}), 502
    except Exception as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi xử lý: {exc}'}), 500

