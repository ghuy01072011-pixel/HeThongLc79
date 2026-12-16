"""HuyDaiXuVN LC79 modular launcher. Run: python main.py"""
import os
from flask import Flask, send_from_directory, request
from flask_cors import CORS
from lc79_modular.core import API_VERSION
from lc79_modular.api import BLUEPRINTS
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
def create_app():
    app = Flask(__name__, static_folder=BASE_DIR)
    CORS(app)
    @app.after_request
    def add_no_cache(resp):
        if request.path == "/" or request.path.endswith(".html"):
            resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            resp.headers["Pragma"] = "no-cache"
            resp.headers["Expires"] = "0"
        return resp
    @app.route("/")
    def index():
        return send_from_directory(os.path.join(BASE_DIR, "lc79_modular", "pages"), "index.html")
    for blueprint in BLUEPRINTS: app.register_blueprint(blueprint)
    return app
app = create_app()
if __name__ == "__main__":
    print(f"HuyDaiXuVN LC79 Server v{API_VERSION} chạy tại: http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)
