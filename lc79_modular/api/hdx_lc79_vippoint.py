"""LC79 endpoint: hdx_lc79_vippoint"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("hdx_lc79_vippoint", __name__)

def hdx_lc79_vippoint():
    record, err = get_session_by_token()
    if err:
        return err
    try:
        record['vip'] = fetch_vippoint(record['tokens']['accessToken'], record['tokens']['jwtToken'],
                                       record['vip'].get('level', 1), record['vip'].get('ranks'))
    except Exception:
        pass
    compact = build_compact_vip_payload(record)
    return current_app.response_class(response=json.dumps(compact, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')

