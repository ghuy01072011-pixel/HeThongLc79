"""LC79 endpoint: hdx_lc79_giftcode"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("hdx_lc79_giftcode", __name__)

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
        return current_app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                                  status=200, mimetype='application/json; charset=utf-8')
    except requests.RequestException as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi kết nối: {exc}'}), 502
    except Exception as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi xử lý: {exc}'}), 500

