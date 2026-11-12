# Môi trường và công cụ

Cập nhật 12/11/2026. Danh sách cần chuẩn bị trước khi code. Chưa cài gì. Phiên bản ghi dưới đây là mức tối thiểu đề xuất; khi cài thì ghi lại phiên bản thật vào `requirements.txt`.

## 1. Việc cần làm trước ngày 15/11

| # | Việc | Ai | Xong khi |
|---|---|---|---|
| 1 | Khởi tạo git cho thư mục dự án (`git init`), commit tài liệu hiện có | Bạn | `git log` có commit đầu |
| 2 | Cài Python 3.11 trở lên | Bạn | `python --version` ra 3.11+ |
| 3 | Tạo môi trường ảo `.venv` trong thư mục dự án | Bạn | Có thư mục `.venv`, đã nằm trong `.gitignore` |
| 4 | Lấy Gemini API key từ Google AI Studio | Bạn | Key nằm trong file `.env`, không nằm trong code |
| 5 | Chuẩn bị trình duyệt Chrome và micro để thử ghi âm | Bạn | Ghi âm thử được trên một trang web bất kỳ |
| 6 | Chốt màu và font giao diện theo deck (Space Grotesk, Inter, màu nền #F6F5F0, màu nhấn #A8521A) | Bạn | Ghi vào `.streamlit/config.toml` khi code |
| 7 | Đọc lại 4 tài liệu đặc tả và đánh dấu chỗ chưa đồng ý | Bạn | Không còn câu hỏi mở về phạm vi demo |

## 2. Thư viện dự kiến

| Thư viện | Dùng cho |
|---|---|
| `streamlit` | Giao diện: chat, ghi âm (`st.audio_input`), bố cục |
| `plotly` | Biểu đồ |
| `duckdb` | Truy vấn dữ liệu CSV |
| `pandas` | Xử lý bảng |
| `pyyaml` | Đọc `metrics.yaml` |
| `google-genai` | Gọi Gemini: tool calling và chép giọng nói |
| `edge-tts` | Đọc câu trả lời thành tiếng |
| `python-dotenv` | Đọc key từ `.env` |
| `pytest` | Kiểm thử hàm tính số và luật biểu đồ |

Cần kiểm khi cài: `st.audio_input` có trong phiên bản Streamlit cài được; `google-genai` nhận file âm thanh cho mô hình định dùng; `edge-tts` có giọng `vi-VN-HoaiMyNeural`.

## 3. Cấu trúc thư mục

```
MILO-2/
  app/            code demo (xem demo-tro-ly-giong-noi.md mục 7)
  dashboard/      giao diện dashboard (vai trò so với app/ chưa chốt)
  config/         cấu hình theo môi trường (demo, pilot)
  scripts/        script sinh dữ liệu
  data/           raw/ (nguồn), interim/ (trung gian), processed/ (bảng cuối); không commit file
  kb/             tài liệu công ty giả lập
  tests/
  docs/           project-description/ (đặc tả), adr/ (quyết định), api-docs/
  deck/
  .env            GEMINI_API_KEY=... (không commit)
  .env.example    mẫu tên biến, không có giá trị
  requirements.txt, pyproject.toml  khai báo thư viện (đang rỗng, điền khi chọn công nghệ)
  .pre-commit-config.yaml  kiểm tra trước khi commit (đang rỗng)
  README.md
```

## 4. Quy tắc làm việc

- Không commit `.env`, key, hay dữ liệu thật của bất kỳ ai.
- Dữ liệu demo sinh bằng script với hạt giống cố định; ai clone repo cũng sinh lại được đúng dữ liệu đó.
- Mỗi dịch vụ ngoài nằm trong một file (`llm.py`, `speech.py`) để đổi sang Azure khi pilot.
- Cách chạy demo sẽ ghi vào README khi có bản chạy đầu tiên: cài thư viện, sinh dữ liệu, `streamlit run app/app.py`.
