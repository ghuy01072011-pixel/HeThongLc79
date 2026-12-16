API_VERSION = '2.1'

LOGIN_URL = 'https://apifo88daigia.tele68.com/api'
AUTH_LOGIN_URL = 'https://wlb.tele68.com/v1/lobby/auth/login?cp=R&cl=R&pf=ios&at='
VIPPOINT_URL = 'https://wlb.tele68.com/v1/lobby/vippoint'
GIFTCODE_URL = 'https://gameapi.tele68.com/v1/giftcode/redemption'
LIST_BANK_URL = 'https://wlb.tele68.com/v1/lobby/payment-info/list-bank/cashout'
WALLET_USED_URL = 'https://gameapi.tele68.com/v1/payment-app/wallet-used'
CASHOUT_BANK_URL = 'https://gameapi.tele68.com/v1/payment-app/cash-out/bank'
CASHIN_BANK_URL = 'https://gameapi.tele68.com/v1/payment-app/cash-in/bank'

TX_WS_HOST = 'wtx.tele68.com'
TX_WS_PATH = '/tx/?EIO=4&transport=websocket'
TX_WS_ORIGIN = 'https://wtx.tele68.com'
TX_NAMESPACE = '/tx'

TXMD5_WS_HOST = 'wtxmd52.tele68.com'
TXMD5_WS_PATH = '/txmd5/?EIO=4&transport=websocket'
TXMD5_WS_ORIGIN = 'https://wtxmd52.tele68.com'
TXMD5_NAMESPACE = '/txmd5'

TX_BASIC_AUTH = 'KG51bGwpOihudWxsKQ=='

DEFAULT_RANKS = [0, 10, 50, 100, 500, 1000, 5000, 15000, 50000]

COMMON_HEADERS = {
    'User-Agent': 'Brothers/0 CFNetwork/3896.100.1.2.1 Darwin/27.0.0',
    'Accept': '*/*',
    'Accept-Language': 'vi-VN,vi;q=0.9',
    'Content-Type': 'application/json',
    'Cache-Control': 'no-cache',
    'Connection': 'keep-alive',
    'Accept-Encoding': 'gzip, deflate',
}
