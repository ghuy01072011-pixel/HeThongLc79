# HUYDAIXU CODE X

## Cài đặt
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
```

Cài runtime nếu cần:
- Python 3
- Node.js
- PHP CLI

## Cấu hình Fosta API (không dán key vào HTML/Git)
Linux/macOS:
```bash
export FOSTA_API_KEY="YOUR_NEW_ROTATED_KEY"
python main.py
```
Windows PowerShell:
```powershell
$env:FOSTA_API_KEY="YOUR_NEW_ROTATED_KEY"
python main.py
```

Mở http://127.0.0.1:8000

Các file dự án được lưu trong `workspace/`.

## Lưu ý bảo mật
Runner chạy code tin cậy bằng quyền của user đang chạy Flask; đây không phải sandbox bảo mật. Chỉ bind localhost, không public port/không deploy công khai nếu chưa triển khai container sandbox, auth và giới hạn tài nguyên. Không dùng để chạy code không tin cậy.
