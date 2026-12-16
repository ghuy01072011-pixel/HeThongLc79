import os
from flask import Flask, request, send_from_directory
from flask_cors import CORS
from config import API_VERSION
from routes.auth_routes import auth_bp
from routes.game_routes import game_bp
from routes.payment_routes import payment_bp

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, static_folder='static', static_url_path='/static')
CORS(app)

app.register_blueprint(auth_bp)
app.register_blueprint(payment_bp)
app.register_blueprint(game_bp)


@app.after_request
def add_no_cache(resp):
    if request.path == '/' or request.path.endswith('.html'):
        resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        resp.headers['Pragma'] = 'no-cache'
        resp.headers['Expires'] = '0'
    return resp


@app.route('/')
def index():
    return send_from_directory(BASE_DIR, 'index.html')


if __name__ == '__main__':
    print(f'HuyDaiXuVN LC79 Server v{API_VERSION} chạy tại: http://127.0.0.1:5000')
    app.run(host='0.0.0.0', port=5000, debug=False)
