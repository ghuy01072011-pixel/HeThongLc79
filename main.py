import os
import sys
import json
import time
import uuid
import shutil
import signal
import mimetypes
import subprocess
from pathlib import Path
from threading import Lock

import requests
from flask import Flask, request, jsonify, render_template, send_from_directory, abort

ROOT = Path(__file__).resolve().parent
WORKSPACE = (ROOT / "workspace").resolve()
WORKSPACE.mkdir(exist_ok=True)

app = Flask(__name__, template_folder=str(ROOT))
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
API_BASE = os.getenv("FOSTA_API_BASE", "https://codex.fosta.app/v1").rstrip("/")
API_KEY = os.getenv("FOSTA_API_KEY", "").strip()
DEFAULT_MODEL = os.getenv("FOSTA_MODEL", "gpt-6.2-sol")
RUN_TIMEOUT = int(os.getenv("RUN_TIMEOUT", "12"))
ENABLE_CODE_RUNNER = os.getenv("ENABLE_CODE_RUNNER", "false").lower() in ("1", "true", "yes")
MAX_OUTPUT = 20000
run_lock = Lock()

LANGUAGES = {
    "python": {"cmd": [sys.executable], "ext": ".py"},
    "node": {"cmd": ["node"], "ext": ".js"},
    "php": {"cmd": ["php"], "ext": ".php"},
}

def safe_path(rel):
    rel = (rel or "").replace("\\", "/").lstrip("/")
    if not rel or "\x00" in rel:
        raise ValueError("Đường dẫn không hợp lệ.")
    p = (WORKSPACE / rel).resolve()
    if p != WORKSPACE and WORKSPACE not in p.parents:
        raise ValueError("Không được truy cập ngoài workspace.")
    return p

@app.get("/")
def index():
    return render_template("index.html")

@app.get("/api/health")
def health():
    return jsonify(ok=True, api_configured=bool(API_KEY), workspace=str(WORKSPACE))

@app.get("/api/models")
def models():
    if not API_KEY:
        return jsonify(error="Chưa cấu hình FOSTA_API_KEY trên máy chủ."), 400
    try:
        r = requests.get(
            f"{API_BASE}/models",
            headers={"Authorization": f"Bearer {API_KEY}"},
            timeout=20,
        )
        return (r.text, r.status_code, {"Content-Type": r.headers.get("Content-Type", "application/json")})
    except requests.RequestException as e:
        return jsonify(error=f"Không kết nối được Fosta API: {e}"), 502

@app.get("/api/usage")
def usage():
    if not API_KEY:
        return jsonify(error="Chưa cấu hình FOSTA_API_KEY."), 400
    try:
        r = requests.get(f"{API_BASE}/usage",
                         headers={"Authorization": f"Bearer {API_KEY}"},
                         timeout=20)
        return (r.text, r.status_code, {"Content-Type": r.headers.get("Content-Type", "application/json")})
    except requests.RequestException as e:
        return jsonify(error=str(e)), 502

@app.post("/api/chat")
def chat():
    if not API_KEY:
        return jsonify(error="Chưa cấu hình FOSTA_API_KEY trong môi trường chạy main.py."), 400
    data = request.get_json(silent=True) or {}
    messages = data.get("messages")
    model = (data.get("model") or DEFAULT_MODEL).strip()
    if not isinstance(messages, list) or not messages:
        return jsonify(error="Thiếu messages."), 400
    # Only accept normal chat roles and text content.
    clean = []
    for m in messages[-40:]:
        if not isinstance(m, dict) or m.get("role") not in ("system", "user", "assistant"):
            continue
        content = m.get("content", "")
        if not isinstance(content, str):
            continue
        clean.append({"role": m["role"], "content": content[:30000]})
    if not clean:
        return jsonify(error="Không có nội dung hợp lệ."), 400
    try:
        r = requests.post(
            f"{API_BASE}/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            json={"model": model, "messages": clean, "stream": False},
            timeout=120,
        )
        try:
            payload = r.json()
        except ValueError:
            return jsonify(error=f"API trả về dữ liệu không phải JSON: {r.text[:1000]}"), r.status_code
        if not r.ok:
            return jsonify(error=payload.get("error", {}).get("message", str(payload)) if isinstance(payload.get("error"), dict) else str(payload)), r.status_code
        return jsonify(payload)
    except requests.Timeout:
        return jsonify(error="AI phản hồi quá thời gian chờ."), 504
    except requests.RequestException as e:
        return jsonify(error=f"Lỗi kết nối AI: {e}"), 502

@app.get("/api/files")
def list_files():
    result = []
    for p in sorted(WORKSPACE.rglob("*")):
        if p.is_file() and len(result) < 1000:
            result.append({"path": p.relative_to(WORKSPACE).as_posix(), "size": p.stat().st_size})
    return jsonify(files=result)

@app.get("/api/file")
def read_file():
    try:
        p = safe_path(request.args.get("path", ""))
        if not p.is_file():
            return jsonify(error="Không tìm thấy file."), 404
        if p.stat().st_size > 1_000_000:
            return jsonify(error="File quá lớn để mở trong editor."), 413
        return jsonify(path=p.relative_to(WORKSPACE).as_posix(), content=p.read_text(encoding="utf-8", errors="replace"))
    except ValueError as e:
        return jsonify(error=str(e)), 400

@app.post("/api/file")
def write_file():
    data = request.get_json(silent=True) or {}
    try:
        p = safe_path(data.get("path", ""))
        content = data.get("content", "")
        if not isinstance(content, str) or len(content.encode("utf-8")) > 1_000_000:
            return jsonify(error="Nội dung không hợp lệ hoặc vượt quá 1 MB."), 400
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return jsonify(ok=True, path=p.relative_to(WORKSPACE).as_posix())
    except ValueError as e:
        return jsonify(error=str(e)), 400

@app.post("/api/run")
def run_code():
    if not ENABLE_CODE_RUNNER:
        return jsonify(error="Tính năng chạy code đang bị tắt trên bản live để bảo vệ máy chủ. Hãy bật sandbox riêng trước khi mở công khai."), 403
    data = request.get_json(silent=True) or {}
    language = (data.get("language") or "").lower()
    filename = data.get("filename") or ""
    code = data.get("code", "")
    if language not in LANGUAGES:
        return jsonify(error="Chỉ hỗ trợ chạy Python, Node.js và PHP."), 400
    if not isinstance(code, str) or len(code.encode("utf-8")) > 200_000:
        return jsonify(error="Mã nguồn không hợp lệ hoặc quá lớn (tối đa 200 KB)."), 400

    # The runner executes trusted project code as the same OS user as this server.
    # It is intentionally local-only; it is NOT a secure multi-user sandbox.
    try:
        if filename:
            target = safe_path(filename)
            if target.suffix.lower() != LANGUAGES[language]["ext"]:
                target = target.with_suffix(LANGUAGES[language]["ext"])
        else:
            target = WORKSPACE / f"__run_{uuid.uuid4().hex}{LANGUAGES[language]['ext']}"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(code, encoding="utf-8")
        executable = LANGUAGES[language]["cmd"][0]
        if shutil.which(executable) is None and not Path(executable).exists():
            return jsonify(error=f"Chưa cài {executable}. Hãy cài runtime rồi khởi động lại."), 400
        command = LANGUAGES[language]["cmd"] + [str(target)]
        try:
            with run_lock:
                proc = subprocess.run(
                    command, cwd=str(WORKSPACE), capture_output=True, text=True,
                    timeout=RUN_TIMEOUT, shell=False, env={**os.environ, "PYTHONUNBUFFERED": "1"}
                )
            return jsonify(returncode=proc.returncode,
                           stdout=proc.stdout[-MAX_OUTPUT:],
                           stderr=proc.stderr[-MAX_OUTPUT:],
                           command=" ".join(command[:1] + [target.name]))
        except subprocess.TimeoutExpired as e:
            return jsonify(error=f"Quá thời gian chạy ({RUN_TIMEOUT}s).",
                           stdout=(e.stdout or "")[-MAX_OUTPUT:] if isinstance(e.stdout, str) else "",
                           stderr=(e.stderr or "")[-MAX_OUTPUT:] if isinstance(e.stderr, str) else ""), 408
    except ValueError as e:
        return jsonify(error=str(e)), 400
    except OSError as e:
        return jsonify(error=f"Không chạy được chương trình: {e}"), 500

@app.get("/preview/<path:filename>")
def preview(filename):
    try:
        p = safe_path(filename)
        if not p.is_file():
            abort(404)
        return send_from_directory(str(p.parent), p.name)
    except ValueError:
        abort(400)

if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    print(f"\nHUYDAIXU CODE X: http://{host}:{port}")
    print(f"Workspace: {WORKSPACE}")
    if not API_KEY:
        print("WARNING: Chưa có FOSTA_API_KEY. AI sẽ chưa hoạt động.")
    print(f"Code runner: {'ON' if ENABLE_CODE_RUNNER else 'OFF (safe live default)'}")
    app.run(host=host, port=port, debug=False)
