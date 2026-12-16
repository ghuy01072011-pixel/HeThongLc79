import requests
from flask import Blueprint, current_app, jsonify, request
from config import API_VERSION
from services.payment import (
    fetch_linked_wallets,
    fetch_list_banks,
    perform_cashin,
    perform_withdraw,
    redeem_giftcode,
)
from services.session_store import get_session_by_token, json_compact_response

payment_bp = Blueprint('payment_bp', __name__)


@payment_bp.route('/api/huydaixuvn/lc79/giftcode', methods=['GET', 'POST'])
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
        return json_compact_response(current_app, payload)
    except requests.RequestException as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi kết nối: {exc}'}), 502
    except Exception as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi xử lý: {exc}'}), 500


@payment_bp.route('/api/huydaixuvn/lc79/banks', methods=['GET'])
def hdx_lc79_banks():
    record, err = get_session_by_token()
    if err:
        return err
    res = fetch_list_banks(record['tokens']['accessToken'], record['tokens']['jwtToken'])
    if not res.get('success'):
        return jsonify({'trang_thai': False, 'loi': res.get('error', 'Lỗi tải list bank'), 'ngan_hang': []}), 502
    banks = res.get('data', [])
    return json_compact_response(current_app, {'trang_thai': True, 'api_version': API_VERSION, 'so_luong': len(banks), 'ngan_hang': banks})


@payment_bp.route('/api/huydaixuvn/lc79/wallets', methods=['GET'])
def hdx_lc79_wallets():
    record, err = get_session_by_token()
    if err:
        return err
    res = fetch_linked_wallets(record['tokens']['accessToken'], record['tokens']['jwtToken'])
    if not res.get('success'):
        return jsonify({'trang_thai': False, 'loi': res.get('error', 'Lỗi tải ví'), 'vi_da_lien_ket': []}), 502
    wallets = res.get('data', [])
    return json_compact_response(current_app, {'trang_thai': True, 'api_version': API_VERSION, 'so_luong': len(wallets), 'vi_da_lien_ket': wallets})


@payment_bp.route('/api/huydaixuvn/lc79/withdraw', methods=['GET', 'POST'])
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
        return json_compact_response(current_app, payload)
    except requests.RequestException as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi kết nối: {exc}'}), 502
    except Exception as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi xử lý: {exc}'}), 500


@payment_bp.route('/api/huydaixuvn/lc79/cashin', methods=['GET', 'POST'])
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
        return json_compact_response(current_app, payload)
    except requests.RequestException as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi kết nối: {exc}'}), 502
    except Exception as exc:
        return jsonify({'trang_thai': False, 'loi': f'Lỗi xử lý: {exc}'}), 500
