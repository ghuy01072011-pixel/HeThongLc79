"""LC79 endpoint: hdx_lc79_jwt"""
from flask import Blueprint, current_app
from ..core import *
bp = Blueprint("hdx_lc79_jwt", __name__)

def hdx_lc79_jwt():
    record, err = get_session_by_token()
    if err:
        return err
    payload = {'trang_thai': True, 'api_version': API_VERSION,
               'tai_khoan': record['account'].get('nickname', ''),
               'access_token': record['tokens'].get('accessToken', ''),
               'jwt_token': record['tokens'].get('jwtToken', '')}
    return current_app.response_class(response=json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                              status=200, mimetype='application/json; charset=utf-8')

