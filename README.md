# HUYDAIXU CODE X — LIVE

## Deploy live không cần tự chọn port
Dùng Render: push thư mục này lên GitHub, vào Render tạo **New Web Service**, chọn repository. Build command: `pip install -r requirements.txt`; Start command: `gunicorn --workers 2 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT main:app`. Render tự cấp PORT và URL HTTPS. Có thể dùng file `render.yaml` làm Blueprint.

Trong Environment của dịch vụ, thêm `FOSTA_API_KEY` bằng key mới. Không ghi key vào HTML hoặc GitHub.

## Chạy local
`pip install -r requirements.txt` rồi `python main.py`; mặc định mở `http://127.0.0.1:8000`.

## Lưu ý quan trọng
- Bản live mặc định tắt `/api/run` (`ENABLE_CODE_RUNNER=false`) vì endpoint này thực thi mã gửi từ trình duyệt và có thể chiếm quyền máy chủ. Không bật công khai nếu chưa có xác thực, container sandbox, giới hạn CPU/RAM/thời gian và cô lập mạng.
- Render filesystem mặc định có thể mất dữ liệu khi deploy/restart; cần persistent disk hoặc database nếu muốn lưu workspace lâu dài.
- `index.html` nằm cùng cấp `main.py`.
