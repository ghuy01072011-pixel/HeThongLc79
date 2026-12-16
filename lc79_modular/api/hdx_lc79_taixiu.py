"""LC79 endpoint: hdx_lc79_taixiu"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("hdx_lc79_taixiu", __name__)

def hdx_lc79_taixiu():
    record, err = get_session_by_token()
    if err:
        return err
    max_wait = 15.0
    try:
        max_wait = max(3.0, min(float(request.args.get('timeout') or 15.0), 20.0))
    except (TypeError, ValueError):
        max_wait = 15.0

    res = fetch_socket_game_info(TX_WS_HOST, TX_WS_PATH, TX_WS_ORIGIN, TX_NAMESPACE,
                                 record['tokens']['jwtToken'], max_wait=max_wait,
                                 want_current_session=False, history_key='tx')
    if not res.get('success'):
        return jsonify({'trang_thai': False, 'api_version': API_VERSION,
                        'loi': res.get('error', 'Không lấy được phiên TX')}), 502

    si = res.get('session_info') or {}
    yi = res.get('your_info') or {}

    dices = si.get('dices') if isinstance(si.get('dices'), list) else []
    dice_sum = sum(int(x) for x in dices if isinstance(x, (int, float)))
    raw_result = str(si.get('resultTruyenThong') or '').upper()
    ket_qua_vn = 'TÀI' if raw_result == 'TAI' else ('XỈU' if raw_result == 'XIU' else raw_result)

    bets = si.get('bets') if isinstance(si.get('bets'), list) else []
    tong_tai = 0
    tong_xiu = 0
    for b in bets:
        if not isinstance(b, dict):
            continue
        amt = b.get('realBetAmount', b.get('amount', 0)) or 0
        btype = str(b.get('type') or '').upper()
        if btype == 'TAI':
            tong_tai += int(amt)
        elif btype == 'XIU':
            tong_xiu += int(amt)
    counts = compute_bet_counts(bets)

    latest = build_tx_latest_payload('tx')

    payload = {
        'trang_thai': True, 'api_version': API_VERSION,
        # === YÊU CẦU MỚI: top-level phiên mới nhất đã có kết quả ===
        'phien': latest['phien'],
        'xuc_xac_1': latest['xuc_xac_1'],
        'xuc_xac_2': latest['xuc_xac_2'],
        'xuc_xac_3': latest['xuc_xac_3'],
        'tong': latest['tong'],
        'ket_qua': latest['ket_qua'],
        'tongsonguoidatxiu': latest['tongsonguoidatxiu'],
        'tongsonguoidattai': latest['tongsonguoidattai'],
        # === Phiên hiện tại ===
        'phien_hien_tai': {
            'id': si.get('id'),
            'xuc_xac': dices,
            'tong_xuc_xac': dice_sum,
            'ket_qua': raw_result,
            'ket_qua_vn': ket_qua_vn,
            'trang_thai_phien': si.get('state', ''),
            'jackpot': bool(si.get('isWinJackpot', False)),
            'settled_balance': si.get('settledBalance', 0),
            'so_nguoi_dat': len(bets),
            'tongsonguoidattai': counts['tai'],
            'tongsonguoidatxiu': counts['xiu'],
            'tong_dat_tai': tong_tai,
            'tong_dat_xiu': tong_xiu,
            'tong_cuoc': tong_tai + tong_xiu,
        },
        'tai_khoan': {
            'balance': yi.get('balance', 0),
            'nickname': yi.get('nickname', record['account'].get('nickname', '')),
            'avatar': yi.get('avatar', 0),
        },
        'lich_su': serialize_history('tx', 30),
    }
    return current_app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')

