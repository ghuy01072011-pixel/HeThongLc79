"""LC79 endpoint: hdx_lc79_cashin"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("hdx_lc79_cashin", __name__)

def hdx_lc79_cashin():
    record, err = get_session_by_token()
    if err:
        return err
    if request.method == 'GET':
        amount_raw = request.args.get('amount') or '0'
    else:
        body = request.get_json(silent=True) or {}
        amount_raw = body.get('amount') or request.args.get('amount') or '0'
    try:
        amount = int(float(str(amount_raw).replace(',', '').replace('.', '') or 0))
    except (TypeError, ValueError):
        amount = 0
    if amount <= 0:
        return jsonify({'trang_thai': False, 'loi': 'Thieu tham so amount'}), 400
    try:
        res = perform_cashin(record['tokens']['accessToken'], record['tokens']['jwtToken'], amount)
        data = res.get('data') or {}
        qr_b64 = data.get('qr_base64') or data.get('qr') or ''
        qr_image_url = qr_b64 if str(qr_b64).startswith('data:image') else (f'data:image/png;base64,{qr_b64}' if qr_b64 else '')
        payload = {'trang_thai': bool(res.get('success')), 'api_version': API_VERSION,
                   'so_tien': amount, 'code': res.get('code'),
                   'thong_bao': res.get('message', ''),
                   'loi': '' if res.get('success') else res.get('message', ''),
                   'ngan_hang': data.get('type', ''),
                   'so_tai_khoan': data.get('receiver', ''),
                   'ten_tai_khoan': data.get('name', ''),
                   'noi_dung': data.get('msg', ''),
                   'qr_base64': qr_b64, 'qr_image_url': qr_image_url,
                   'url': data.get('url', ''), 'qr_link': data.get('qr_link', ''),
                   'random_number': data.get('random_number'),
                   'list_bank': data.get('list_bank', []),
                   'het_han': data.get('expired', 0), 'chi_tiet': data}
        return current_app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                                  status=200, mimetype='application/json; charset=utf-8')
    except requests.RequestException as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi kết nối: {exc}'}), 502
    except Exception as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi xử lý: {exc}'}), 500

