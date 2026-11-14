# Môi trường và công cụ

Cập nhật 14/11/2026. Danh sách cần chuẩn bị trước khi code. Phiên bản ghi dưới đây là mức tối thiểu đề xuất. Phiên bản thật được khóa trong `uv.lock`.

## 1. Việc cần làm trước ngày 15/11

| # | Việc | Ai | Xong khi |
|---|---|---|---|
| 1 | Khởi tạo git cho thư mục dự án (`git init`), commit tài liệu hiện có | Bạn | Đã xong 12/11 |
| 2 | Cài uv, rồi chạy `uv sync` trong thư mục dự án (uv tự tải Python 3.11 trở lên và tạo `.venv`) | Bạn | Có thư mục `.venv`, đã nằm trong `.gitignore` |
| 3 | Lấy Gemini API key từ Google AI Studio | Bạn | Key nằm trong file `.env`, không nằm trong code |
| 4 | Chuẩn bị trình duyệt Chrome và micro để thử ghi âm | Bạn | Ghi âm thử được trên một trang web bất kỳ |
| 5 | Chọn công nghệ giao diện và ngôn ngữ thiết kế | Bạn | Chốt trước hết ngày 17/11 |
| 6 | Đọc lại 4 tài liệu đặc tả và đánh dấu chỗ chưa đồng ý | Bạn | Không còn câu hỏi mở về phạm vi demo |

## 2. Thư viện dự kiến

Thư viện chỉ được thêm vào `pyproject.toml` khi bước dùng tới nó bắt đầu.

| Thư viện | Dùng cho | Khi nào thêm |
|---|---|---|
| uv, ruff, pytest, pre-commit | Quản lý môi trường, định dạng và kiểm tra code, kiểm thử, chạy kiểm tra trước khi commit | Ngay bây giờ |
| `duckdb` | Truy vấn dữ liệu CSV | Bước 2 và 3 |
| `pyyaml` | Đọc `metrics.yaml` | Bước 2 và 3 |
| `pydantic` | Kiểm tra tham số có cấu trúc | Bước 2 và 3 |
| `fastapi`, `uvicorn` | API cho phần xử lý | Bước 5 |
| `google-genai` | Gọi Gemini: tool calling và chép giọng nói | Bước 6 |
| `python-dotenv` | Đọc key từ `.env` | Bước 6 |
| `edge-tts` | Đọc câu trả lời thành tiếng | Bước 8 |
| `pandas`, `numpy` | Sinh dữ liệu, chỉ cho `scripts/make_data.py` | Khi viết script sinh dữ liệu |

Cần kiểm khi cài: `google-genai` nhận file âm thanh cho mô hình định dùng; `edge-tts` có giọng `vi-VN-HoaiMyNeural`.

## 3. Cấu trúc thư mục

Cây thư mục nằm ở [README.md](../../README.md). Danh sách module nằm ở [app/README.md](../../app/README.md).

## 4. Quy tắc làm việc

- Không commit `.env`, key, hay dữ liệu thật của bất kỳ ai.
- Dữ liệu demo sinh bằng script với hạt giống cố định; ai clone repo cũng sinh lại được đúng dữ liệu đó.
- Mỗi dịch vụ ngoài nằm trong một file (`llm.py`, `speech.py`) để đổi sang Azure khi pilot.
- Cách chạy: `uv sync`, sinh dữ liệu bằng `uv run python scripts/make_data.py`, rồi chạy API. Lệnh cụ thể sẽ ghi vào README khi có bản chạy đầu tiên.
