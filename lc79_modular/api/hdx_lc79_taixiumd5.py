"""LC79 endpoint: hdx_lc79_taixiumd5"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("hdx_lc79_taixiumd5", __name__)

def hdx_lc79_taixiumd5():
    record, err = get_session_by_token()
    if err:
        return err
    max_wait = 15.0
    try:
        max_wait = max(3.0, min(float(request.args.get('timeout') or 15.0), 20.0))
    except (TypeError, ValueError):
        max_wait = 15.0

    res = fetch_socket_game_info(TXMD5_WS_HOST, TXMD5_WS_PATH, TXMD5_WS_ORIGIN, TXMD5_NAMESPACE,
                                 record['tokens']['jwtToken'], max_wait=max_wait,
                                 want_current_session=True, history_key='txmd5')
    if not res.get('success'):
        return jsonify({'trang_thai': False, 'api_version': API_VERSION,
                        'loi': res.get('error', 'Không lấy được phiên TXMD5')}), 502

    si = res.get('session_info') or {}
    yi = res.get('your_info') or {}
    cs = res.get('your_current_session') or {}

    dices = si.get('dices') if isinstance(si.get('dices'), list) else []
    dice_sum = sum(int(x) for x in dices if isinstance(x, (int, float)))
    raw_result = str(si.get('resultTruyenThong') or '').upper()
    ket_qua_vn = 'TÀI' if raw_result == 'TAI' else ('XỈU' if raw_result == 'XIU' else raw_result)

    bets = si.get('bets') if isinstance(si.get('bets'), list) else []
    tong_tai = 0
    tong_xiu = 0
    max_bet = 0
    top_bets = []
    for b in bets:
        if not isinstance(b, dict):
            continue
        amt = int(b.get('realBetAmount', b.get('amount', 0)) or 0)
        btype = str(b.get('type') or '').upper()
        if btype == 'TAI':
            tong_tai += amt
        elif btype == 'XIU':
            tong_xiu += amt
        if amt > max_bet:
            max_bet = amt
        if len(top_bets) < 5:
            top_bets.append({'nickname': b.get('nickname', ''), 'type': btype, 'amount': amt})
    top_bets.sort(key=lambda x: -x['amount'])
    counts = compute_bet_counts(bets)

    latest = build_tx_latest_payload('txmd5')

    payload = {
        'trang_thai': True, 'api_version': API_VERSION,
        # === YÊU CẦU MỚI ===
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
            'trang_thai_phien': si.get('state', ''),
            'md5': si.get('md5', ''),
            'sub_tick': si.get('subTick'),
            'xuc_xac': dices,
            'tong_xuc_xac': dice_sum,
            'ket_qua': raw_result,
            'ket_qua_vn': ket_qua_vn,
            'jackpot': bool(si.get('isWinJackpot', False)),
            'settled_balance': si.get('settledBalance', 0),
            'so_nguoi_dat': len(bets),
            'tongsonguoidattai': counts['tai'],
            'tongsonguoidatxiu': counts['xiu'],
            'tong_dat_tai': tong_tai,
            'tong_dat_xiu': tong_xiu,
            'tong_cuoc': tong_tai + tong_xiu,
            'cuoc_lon_nhat': max_bet,
            'top_cuoc': top_bets,
        },
        'tai_khoan': {
            'balance': yi.get('balance', 0),
            'nickname': yi.get('nickname', record['account'].get('nickname', '')),
            'avatar': yi.get('avatar', 0),
        },
        'phien_cua_ban': {
            'sessionId': cs.get('sessionId', si.get('id')),
            'betAmount': cs.get('betAmount', 0),
            'refundAmount': cs.get('refundAmount', 0),
            'type': cs.get('type'),
            'won': cs.get('won', 0),
            'wonJackpot': cs.get('wonJackpot', 0),
            'streakType': cs.get('streakType', ''),
            'streakLength': cs.get('streakLength', 0),
            'dices': cs.get('dices'),
        },
        'lich_su': serialize_history('txmd5', 30),
    }
    return current_app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')

