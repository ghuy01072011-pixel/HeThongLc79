"""LC79 endpoint: hdx_lc79_me"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("hdx_lc79_me", __name__)

def hdx_lc79_me():
    record, err = get_session_by_token()
    if err:
        return err
    try:
        record['vip'] = fetch_vippoint(record['tokens']['accessToken'], record['tokens']['jwtToken'],
                                       record['vip'].get('level', 1), record['vip'].get('ranks'))
    except Exception:
        pass
    return jsonify({'success': True, 'api_version': API_VERSION, 'hdxToken': record['hdxToken'],
                    'account': record['account'], 'vip': record['vip'], 'tokens': record['tokens']})

