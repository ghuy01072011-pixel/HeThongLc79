import requests
from config import CASHIN_BANK_URL, CASHOUT_BANK_URL, COMMON_HEADERS, GIFTCODE_URL, LIST_BANK_URL, WALLET_USED_URL
from services.session_store import parse_json_safe


def redeem_giftcode(access_token, jwt_token, code):
    code = (code or '').strip().upper()
    if not code:
        return {'success': False, 'statusCode': 400, 'message': 'Vui lòng nhập mã code LC79.', 'error': 'Bad Request'}
    params = {'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': access_token}
    headers = {**COMMON_HEADERS, 'Host': 'gameapi.tele68.com', 'Authorization': f'Bearer {jwt_token}'}
    resp = requests.post(GIFTCODE_URL, params=params, json={'code': code, 'captcha': ''}, headers=headers, timeout=15)
    data, err = parse_json_safe(resp)
    if data is None:
        return {'success': False, 'statusCode': resp.status_code, 'message': f'Phản hồi không hợp lệ ({err})', 'error': 'Invalid Response'}
    status_code = data.get('statusCode', resp.status_code)
    is_ok = (resp.status_code == 200 and status_code in (None, 200) and not data.get('error'))
    return {'success': bool(is_ok), 'statusCode': status_code,
            'message': data.get('message') or ('Nhập mã thành công!' if is_ok else 'Nhập mã thất bại.'),
            'error': data.get('error', '' if is_ok else 'Bad Request'), 'data': data}


def fetch_list_banks(access_token, jwt_token):
    params = {'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': access_token}
    headers = {**COMMON_HEADERS, 'Host': 'wlb.tele68.com'}
    if jwt_token:
        headers['Authorization'] = f'Bearer {jwt_token}'
    try:
        resp = requests.get(LIST_BANK_URL, params=params, headers=headers, timeout=15)
    except requests.RequestException as exc:
        return {'success': False, 'error': f'Lỗi list-bank: {exc}', 'data': []}
    data, err = parse_json_safe(resp)
    if data is None:
        return {'success': False, 'error': f'list-bank: {err}', 'data': []}
    if isinstance(data, list):
        return {'success': True, 'data': data}
    if isinstance(data, dict):
        for k in ('data', 'banks', 'listBank', 'bankList', 'list'):
            if isinstance(data.get(k), list):
                return {'success': True, 'data': data[k]}
    return {'success': False, 'error': 'list-bank: format unknown', 'data': []}


def fetch_linked_wallets(access_token, jwt_token):
    if not jwt_token:
        return {'success': False, 'error': 'Thiếu jwt_token', 'data': []}
    params = {'type': 'bank', 'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': access_token}
    headers = {**COMMON_HEADERS, 'Host': 'gameapi.tele68.com', 'Authorization': f'Bearer {jwt_token}'}
    try:
        resp = requests.get(WALLET_USED_URL, params=params, headers=headers, timeout=15)
    except requests.RequestException as exc:
        return {'success': False, 'error': f'Lỗi wallet-used: {exc}', 'data': []}
    if resp.status_code in (200, 204) and not (resp.text or '').strip():
        return {'success': True, 'data': []}
    data, err = parse_json_safe(resp)
    if data is None:
        return {'success': False, 'error': f'wallet-used: {err}', 'data': []}
    if isinstance(data, list):
        return {'success': True, 'data': data}
    if isinstance(data, dict):
        for k in ('data', 'wallets', 'walletUsed', 'list'):
            if isinstance(data.get(k), list):
                return {'success': True, 'data': data[k]}
    return {'success': False, 'error': 'wallet-used: format unknown', 'data': []}


def perform_withdraw(access_token, jwt_token, bank_type, number, name, amount, otp=''):
    bank_type = (bank_type or '').strip().upper()
    number = (number or '').strip()
    name = (name or '').strip().upper()
    otp = (otp or '').strip()
    if not bank_type or not number or not name or not amount or int(amount) <= 0:
        return {'success': False, 'code': 400, 'message': 'Thiếu thông tin rút tiền.', 'current_money': None}
    params = {'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': access_token}
    headers = {**COMMON_HEADERS, 'Host': 'gameapi.tele68.com', 'Authorization': f'Bearer {jwt_token}'}
    payload = {'type': bank_type, 'number': number, 'name': name, 'amount': int(amount), 'otp': otp}
    try:
        resp = requests.post(CASHOUT_BANK_URL, params=params, json=payload, headers=headers, timeout=15)
    except requests.RequestException as exc:
        return {'success': False, 'code': -1, 'message': f'Lỗi cash-out: {exc}', 'current_money': None, 'raw': {}}
    data, err = parse_json_safe(resp)
    if data is None:
        return {'success': False, 'code': resp.status_code, 'message': f'Phản hồi không hợp lệ ({err})', 'current_money': None, 'raw': {}}
    code = data.get('code')
    message = data.get('message', '')
    current_money = data.get('current_money')
    is_ok = (resp.status_code in (200, 201) and (code is None or (isinstance(code, (int, float)) and code >= 0))
             and not any(bad in (message or '').lower() for bad in ('chưa đủ điều kiện', 'không hợp lệ', 'thất bại', 'lỗi', 'không đủ')))
    return {'success': bool(is_ok), 'code': code,
            'message': message or ('Rút tiền thành công!' if is_ok else 'Rút tiền thất bại.'),
            'current_money': current_money, 'raw': data}


def perform_cashin(access_token, jwt_token, amount):
    if not amount or int(amount) <= 0:
        return {'success': False, 'code': 400, 'message': 'Số tiền nạp phải lớn hơn 0.', 'data': {}}
    params = {'amount': int(amount), 'cp': 'R', 'cl': 'R', 'pf': 'ios', 'at': access_token}
    headers = {**COMMON_HEADERS, 'Host': 'gameapi.tele68.com', 'Authorization': f'Bearer {jwt_token}'}
    try:
        resp = requests.get(CASHIN_BANK_URL, params=params, headers=headers, timeout=15)
    except requests.RequestException as exc:
        return {'success': False, 'code': -1, 'message': f'Lỗi cash-in: {exc}', 'data': {}}
    data, err = parse_json_safe(resp)
    if data is None:
        return {'success': False, 'code': resp.status_code, 'message': f'Phản hồi không hợp lệ ({err})', 'data': {}}
    code = data.get('code')
    message = data.get('message', '')
    payload_data = data.get('data') if isinstance(data.get('data'), dict) else {}
    is_ok = (resp.status_code in (200, 201) and (code == 0 or code is None or (isinstance(code, (int, float)) and code >= 0)) and bool(payload_data))
    return {'success': bool(is_ok), 'code': code,
            'message': message or ('Tạo mã QR thành công!' if is_ok else 'Tạo mã QR thất bại.'),
            'data': payload_data, 'raw': data}
