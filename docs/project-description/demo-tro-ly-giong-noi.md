# Demo DataPulse: trợ lý dữ liệu bằng giọng nói

Cập nhật 14/11/2026. Đây là thiết kế cho bản demo dựng ngày 15–19/11, trước hạn nộp đơn MILO-2 ngày 22/11. Bối cảnh và lý do có voice nằm ở [milo2-thuc-te-va-voice.md](milo2-thuc-te-va-voice.md). Thiết kế tổng thể nằm ở [datapulse.md](datapulse.md).

## 1. Demo cho người xem thấy gì

Người dùng nói hoặc gõ câu hỏi bằng tiếng Việt. Trợ lý:

- **Hỏi số liệu:** tự truy vấn dữ liệu, trả lời ngắn bằng giọng nói, đồng thời hiện bảng số, biểu đồ và nguồn trên màn hình.
- **Hỏi thông tin công ty:** trả lời từ tài liệu nội bộ của dự án (kế hoạch thương hiệu, lịch khuyến mãi, định nghĩa chỉ số), có trích tên tài liệu.
- **Tạo báo cáo theo yêu cầu (dự kiến, chưa làm):** gộp nhiều truy vấn và biểu đồ thành một trang báo cáo ngắn.
- **Câu hỏi ngoài phạm vi hoặc không đủ chắc:** nói rõ là không trả lời được và vì sao.

Ví dụ câu hỏi:

| Loại | Câu hỏi | Trợ lý làm gì |
|---|---|---|
| Số liệu | "Doanh số Milo miền Tây tuần này so với cùng kỳ năm trước thế nào?" | Truy vấn, đọc kết quả, vẽ biểu đồ đường theo tuần |
| Số liệu, hỏi tiếp | "Còn miền Bắc thì sao?" | Giữ chỉ số và thời gian của câu trước, đổi vùng |
| Giải thích | "Vì sao độ phủ ở Đông Nam Bộ giảm?" | Phân rã theo kênh, SKU và NPP, chỉ ra phần giảm lớn nhất (dự kiến: tách nguyên nhân chưa nối vào Ask) |
| Thông tin công ty | "Tháng này Milo có chương trình khuyến mãi nào?" | Trả lời từ lịch khuyến mãi, ghi tên tài liệu |
| Báo cáo | "Làm báo cáo tuần cho Đông Nam Bộ" | Một trang: 4 chỉ số, cảnh báo, 2–3 biểu đồ (dự kiến, chưa làm) |
| Ngoài phạm vi | "Giá cổ phiếu Nestlé hôm nay bao nhiêu?" | Từ chối: không có trong dữ liệu dự án |

## 2. Quy tắc

1. **Chỉ dùng thông tin của dự án.** Mỗi câu trả lời phải dựa trên một kết quả truy vấn hoặc một đoạn tài liệu của dự án. Không có thì từ chối, không dùng kiến thức chung của mô hình.
2. **Hàm tính, mô hình chỉ điền form.** Mô hình không tự viết SQL tự do và không viết câu trả lời. Mô hình chỉ điền một form có trường cố định (chỉ số, thời gian, vùng, kênh, SKU, kiểu so sánh), mã kiểm lại với từ điển chỉ số, rồi hàm đã kiểm thử `query_metric` tính số. Câu trả lời là mẫu câu trong code, số lấy từ kết quả truy vấn.
3. **Biểu đồ vẽ từ số đã tính.** Mô hình không vẽ và không bịa số trên biểu đồ.
4. **Nói ngắn, màn hình đầy đủ.** Giọng nói đọc 1–3 câu với số đã làm tròn. Màn hình hiện số đầy đủ, biểu đồ và nguồn.
5. **Nhắc lại câu đã hiểu.** Trước câu trả lời, trợ lý hiện (và đọc nhanh) câu hỏi đã nhận dạng, ví dụ "Doanh số, miền Tây, tuần 45 so với tuần 45 năm ngoái". Người dùng thấy ngay nếu nhận dạng sai.
6. **Ghi log mọi lượt:** văn bản đã nhận dạng, tham số truy vấn, kết quả, câu trả lời, thời điểm.

## 3. Luồng xử lý

```
 Mic / ô chat
      |
  Nhận dạng giọng nói (STT)  ->  văn bản
      |
  Mô hình điền form có cấu trúc (structured output, Gemini); mã kiểm lại
      |
   +--------------------+----------------------+-----------------+
   | Hỏi số liệu        | Hỏi thông tin công ty | Ngoài phạm vi   |
   | kiểm tham số với   | tìm bằng BM25         | từ chối có lý do|
   | từ điển chỉ số     | trích tên tài liệu    |                 |
   | hàm dựng truy vấn  |                       |                 |
   | DuckDB tính số     |                       |                 |
   | luật chọn biểu đồ  |                       |                 |
   +--------------------+----------------------+-----------------+
      |
  Mã dựng câu trả lời từ mẫu câu, số lấy từ kết quả truy vấn (không qua mô hình)
      |
  Màn hình: câu trả lời + bảng + biểu đồ + nguồn
  Loa: bản ngắn đọc bằng TTS
```

Mô hình không gọi công cụ. Mô hình chỉ điền form (`app/ask/understand.py`, qua `app/share/llm.py`); từ form, mã chọn đường đi và gọi các hàm sau:

| Hàm | Đầu vào | Đầu ra | Trạng thái |
|---|---|---|---|
| `query_metric` | chỉ số, khoảng thời gian, bộ lọc (vùng, kênh, SKU), chiều nhóm, kiểu so sánh | Bảng số | Có |
| `explain_change` | chỉ số, khoảng thời gian, bộ lọc | Phân rã theo vùng, kênh, SKU: phần nào đóng góp nhiều nhất | Lõi tách nguyên nhân có ở `app/watch/cause.py`; chưa nối vào Ask (dự kiến) |
| Tìm tài liệu (`app/ask/docs.py`, `doc_answer.py`) | câu hỏi | Đoạn tài liệu trích nguyên văn, kèm tên file; tìm bằng BM25, không qua mô hình | Có |
| `make_report` | vùng, khoảng thời gian | Danh sách truy vấn và biểu đồ cho một trang báo cáo | Dự kiến, chưa làm |

Khi mô hình lỗi (không có key, hết hạn mức, mạng) thì Ask từ chối với lý do `service_unavailable`.

Luật chọn biểu đồ (viết bằng code, không để mô hình chọn):

- Có chiều thời gian: biểu đồ đường, có đường mức nền nếu có so sánh.
- Một chiều phân loại (vùng, kênh, SKU): biểu đồ cột ngang, sắp giảm dần.
- Phân rã nguyên nhân: biểu đồ thác nước (waterfall).
- Chỉ một con số: thẻ số lớn kèm mức thay đổi.

## 4. Công nghệ cho demo

Chọn thứ dựng nhanh nhất. Mỗi dịch vụ ngoài nằm trong một file riêng, để khi pilot chỉ đổi file đó sang Azure.

| Phần | Demo | Khi pilot ở Nestlé |
|---|---|---|
| Phần xử lý | Python, API bằng FastAPI | Giữ |
| Giao diện | Chưa chọn (web, Flutter hoặc Rust). Wireframe ở `dashboard/wireframes/` | Web hoặc Teams |
| Biểu đồ | Python trả mô tả biểu đồ (loại và bảng số), giao diện vẽ | Giữ |
| Dữ liệu | DuckDB trên file CSV tự tạo | DuckDB hoặc kết nối dữ liệu của Nestlé |
| Mô hình ngôn ngữ | Gemini | Azure OpenAI |
| Nhận dạng giọng nói | Gemini nhận file âm thanh gửi qua API, chép lại thành văn bản | Azure AI Speech (STT) |
| Đọc thành tiếng | `edge-tts`, giọng vi-VN-HoaiMyNeural (tiếng Việt) và en-US-AvaNeural (tiếng Anh) | Azure AI Speech (TTS) |
| Tài liệu công ty | Cắt theo tiêu đề, xếp hạng bằng BM25 (`app/ask/docs.py`), không qua mô hình | Tìm kiếm tài liệu (Azure AI Search) khi tài liệu nhiều |

Ghi chú:

- `edge-tts` dùng dịch vụ đọc của trình duyệt Edge, không phải API chính thức. Đủ cho demo, không dùng cho pilot.
- Dữ liệu demo là dữ liệu tự tạo, nên việc gửi lên Gemini không vi phạm cam kết bảo mật. Khi có dữ liệu thật của Nestlé thì phải đổi sang Azure trước.
- Các điểm cần kiểm khi dựng: Gemini chép tiếng Việt có dấu đủ đúng không; ghi âm trong giao diện được chọn có chạy không.
- Đã kiểm 19/11/2026 (`app/share/speech.py`, `tests/test_voice.py`): Gemini chép đúng từng chữ câu hỏi tiếng Việt có dấu và tiếng Anh, kể cả khi lẫn tiếng ồn; không dịch. Hai điều phải chặn bằng code: (1) với một tiếng "bíp" đều, Gemini tự bịa một câu hỏi, nên bản ghi không có nhịp lên xuống của tiếng nói thì không gửi cho mô hình; (2) đưa tên chỉ số và sản phẩm vào lời nhắc thì Gemini "sửa" lời người nói ("hộp 180" thành "RTD carton 180 ml"), nên chỉ đưa các từ viết tắt. `edge-tts` hay không trả âm thanh ở lần gọi đầu sau một lúc nghỉ: thử lại sau vài giây; âm thanh được giữ theo nội dung, nên chạy thử kịch bản demo một lần là có sẵn âm thanh khi quay; trang giọng nói đọc bằng giọng của trình duyệt nếu dịch vụ lỗi.

## 5. Dữ liệu demo

Đặc tả hiện hành ở [dac-ta-ban-tin-sang.md](../../scripts/dac-ta-ban-tin-sang.md) mục 2 (bộ cũ A1–A6 ở [dac-ta-du-lieu-demo.md](dac-ta-du-lieu-demo.md) đã bỏ): 2 năm 10 tháng dữ liệu tự tạo (01/01/2024 đến 15/11/2026: doanh số theo ngày, sell-in và tồn kho NPP, thị phần và tỷ lệ hộ mua theo tháng), 18 sự cố kinh doanh và 5 vấn đề dữ liệu Q1–Q5 với file đáp án `data/answer_key/incidents.csv`, và các tài liệu công ty giả lập trong `kb/`. Dữ liệu sinh bằng script, không lấy bộ FMCG của datastorm vì giấy phép bộ đó chưa rõ.

## 6. Kịch bản demo khoảng 3 phút

1. Mở app (ngày chạy 16/11/2026): bản tin sáng hiện tối đa 3 sự cố (I16, I17, I18) và một dòng lỗi dữ liệu (NPP-HCMC-01 thiếu 14–15/11), trợ lý đọc tóm tắt.
2. Nói: "Vì sao độ phủ Đông Nam Bộ giảm?" → biểu đồ thác nước, chỉ ra hộp 180ml và NPP-Southeast-01 (I17, hết hàng từ 06/11).
3. Nói: "So với cùng kỳ năm ngoái thì sao?" → biểu đồ đường, hỏi tiếp không cần nhắc lại vùng.
4. Nói: "Tháng này có khuyến mãi gì ở Đông Nam Bộ?" → trả lời từ lịch khuyến mãi, có tên tài liệu.
5. Nói: "Làm báo cáo tuần cho Đông Nam Bộ" → một trang báo cáo (dự kiến).
6. Nói: "Giá cổ phiếu Nestlé hôm nay?" → từ chối, giải thích là ngoài dữ liệu dự án.

## 7. Cấu trúc code dự kiến

Danh sách module, việc của từng module và thứ tự dựng nằm ở [app/README.md](../../app/README.md).

## 8. Lịch dựng

Thứ tự dựng các module nằm ở [app/README.md](../../app/README.md); lịch tổng nằm ở [datapulse.md](datapulse.md) mục 9.

Nếu không kịp: bỏ `make_report` trước, rồi đến bản đọc thành tiếng của bản tin sáng. Hỏi số liệu, phát hiện bất thường và giọng nói là phần phải có.

## 9. Rủi ro

| Rủi ro | Cách xử lý |
|---|---|
| Nhận dạng sai tên SKU, vùng, số | Nhắc lại câu đã hiểu; đưa danh sách tên trong từ điển chỉ số vào prompt nhận dạng |
| Mô hình bịa số | Mô hình không viết câu trả lời và không tính: mọi số đi qua `tools.py`, câu trả lời là mẫu câu trong code |
| Mạng chậm khi demo trực tiếp | Quay video dự phòng; bật cache cho TTS các câu trong kịch bản |
| Demo trễ, không kịp quay video và viết đơn | Demo phải xong 19/11; 20–22/11 dành cho video và đơn |
