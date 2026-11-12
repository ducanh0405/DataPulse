# Demo DataPulse: trợ lý dữ liệu bằng giọng nói

Cập nhật 12/11/2026. Đây là thiết kế cho bản demo dựng ngày 15–19/11, trước hạn nộp đơn MILO-2 ngày 22/11. Bối cảnh và lý do có voice nằm ở [milo2-thuc-te-va-voice.md](milo2-thuc-te-va-voice.md). Thiết kế tổng thể nằm ở [datapulse.md](datapulse.md).

## 1. Demo cho người xem thấy gì

Người dùng nói hoặc gõ câu hỏi bằng tiếng Việt. Trợ lý:

- **Hỏi số liệu:** tự truy vấn dữ liệu, trả lời ngắn bằng giọng nói, đồng thời hiện bảng số, biểu đồ và nguồn trên màn hình.
- **Hỏi thông tin công ty:** trả lời từ tài liệu nội bộ của dự án (kế hoạch thương hiệu, lịch khuyến mãi, định nghĩa chỉ số), có trích tên tài liệu.
- **Tạo báo cáo theo yêu cầu:** gộp nhiều truy vấn và biểu đồ thành một trang báo cáo ngắn.
- **Câu hỏi ngoài phạm vi hoặc không đủ chắc:** nói rõ là không trả lời được và vì sao.

Ví dụ câu hỏi:

| Loại | Câu hỏi | Trợ lý làm gì |
|---|---|---|
| Số liệu | "Doanh số Milo miền Tây tuần này so với cùng kỳ năm trước thế nào?" | Truy vấn, đọc kết quả, vẽ biểu đồ đường theo tuần |
| Số liệu, hỏi tiếp | "Còn miền Bắc thì sao?" | Giữ chỉ số và thời gian của câu trước, đổi vùng |
| Giải thích | "Vì sao độ phủ ở Cần Thơ giảm?" | Phân rã theo kênh và SKU, chỉ ra phần giảm lớn nhất |
| Thông tin công ty | "Tháng này Milo có chương trình khuyến mãi nào?" | Trả lời từ lịch khuyến mãi, ghi tên tài liệu |
| Báo cáo | "Làm báo cáo tuần cho miền Tây" | Một trang: 4 chỉ số, cảnh báo, 2–3 biểu đồ |
| Ngoài phạm vi | "Giá cổ phiếu Nestlé hôm nay bao nhiêu?" | Từ chối: không có trong dữ liệu dự án |

## 2. Quy tắc

1. **Chỉ dùng thông tin của dự án.** Mỗi câu trả lời phải dựa trên một kết quả truy vấn hoặc một đoạn tài liệu của dự án. Không có thì từ chối, không dùng kiến thức chung của mô hình.
2. **Hàm tính, mô hình diễn giải.** Mô hình không tự viết SQL tự do. Mô hình chỉ điền tham số có cấu trúc (chỉ số, thời gian, vùng, kênh, SKU, kiểu so sánh), được kiểm tra với từ điển chỉ số, rồi hàm đã kiểm thử dựng truy vấn và tính số.
3. **Biểu đồ vẽ từ số đã tính.** Mô hình không vẽ và không bịa số trên biểu đồ.
4. **Nói ngắn, màn hình đầy đủ.** Giọng nói đọc 1–3 câu với số đã làm tròn. Màn hình hiện số đầy đủ, biểu đồ và nguồn.
5. **Nhắc lại câu đã hiểu.** Trước câu trả lời, trợ lý hiện (và đọc nhanh) câu hỏi đã nhận dạng, ví dụ "Doanh số, miền Tây, tuần 46 so với tuần 46 năm ngoái". Người dùng thấy ngay nếu nhận dạng sai.
6. **Ghi log mọi lượt:** văn bản đã nhận dạng, tham số truy vấn, kết quả, câu trả lời, thời điểm.

## 3. Luồng xử lý

```
 Mic / ô chat
      |
  Nhận dạng giọng nói (STT)  ->  văn bản
      |
  Mô hình phân loại + điền tham số (tool calling)
      |
   +--------------------+----------------------+-----------------+
   | Hỏi số liệu        | Hỏi thông tin công ty | Ngoài phạm vi   |
   | kiểm tham số với   | đọc tài liệu dự án    | từ chối có lý do|
   | từ điển chỉ số     | trích tên tài liệu    |                 |
   | hàm dựng truy vấn  |                       |                 |
   | DuckDB tính số     |                       |                 |
   | luật chọn biểu đồ  |                       |                 |
   +--------------------+----------------------+-----------------+
      |
  Mô hình viết câu trả lời từ số và đoạn tài liệu
      |
  Màn hình: câu trả lời + bảng + biểu đồ + nguồn
  Loa: bản ngắn đọc bằng TTS
```

Mô hình có bốn công cụ (tool):

| Công cụ | Đầu vào | Đầu ra |
|---|---|---|
| `query_metric` | chỉ số, khoảng thời gian, bộ lọc (vùng, kênh, SKU), chiều nhóm, kiểu so sánh | Bảng số |
| `explain_change` | chỉ số, khoảng thời gian, bộ lọc | Phân rã theo vùng, kênh, SKU: phần nào đóng góp nhiều nhất |
| `search_docs` | câu hỏi | Đoạn tài liệu kèm tên file |
| `make_report` | vùng, khoảng thời gian | Danh sách truy vấn và biểu đồ cho một trang báo cáo |

Luật chọn biểu đồ (viết bằng code, không để mô hình chọn):

- Có chiều thời gian: biểu đồ đường, có đường mức nền nếu có so sánh.
- Một chiều phân loại (vùng, kênh, SKU): biểu đồ cột ngang, sắp giảm dần.
- Phân rã nguyên nhân: biểu đồ thác nước (waterfall).
- Chỉ một con số: thẻ số lớn kèm mức thay đổi.

## 4. Công nghệ cho demo

Chọn thứ dựng nhanh nhất. Mỗi dịch vụ ngoài nằm trong một file riêng, để khi pilot chỉ đổi file đó sang Azure.

| Phần | Demo | Khi pilot ở Nestlé |
|---|---|---|
| Giao diện | Streamlit, theme tùy chỉnh theo màu deck | Giữ, hoặc chuyển vào Teams |
| Biểu đồ | Plotly | Giữ |
| Dữ liệu | DuckDB trên file CSV tự tạo | DuckDB hoặc kết nối dữ liệu của Nestlé |
| Mô hình ngôn ngữ | Gemini (datastorm đã dùng, có sẵn key) | Azure OpenAI |
| Nhận dạng giọng nói | Gemini nhận file âm thanh từ `st.audio_input`, chép lại thành văn bản | Azure AI Speech (STT) |
| Đọc thành tiếng | `edge-tts`, giọng vi-VN-HoaiMyNeural (cùng họ giọng với Azure) | Azure AI Speech (TTS) |
| Tài liệu công ty | Ít file, đưa thẳng vào prompt | Tìm kiếm tài liệu (Azure AI Search) khi tài liệu nhiều |

Ghi chú:

- `edge-tts` dùng dịch vụ đọc của trình duyệt Edge, không phải API chính thức. Đủ cho demo, không dùng cho pilot.
- Dữ liệu demo là dữ liệu tự tạo, nên việc gửi lên Gemini không vi phạm cam kết bảo mật. Khi có dữ liệu thật của Nestlé thì phải đổi sang Azure trước.
- Các điểm cần kiểm khi dựng: Gemini chép tiếng Việt có dấu đủ đúng không; `st.audio_input` chạy được trên trình duyệt dùng để demo không.

## 5. Dữ liệu demo

Đặc tả đầy đủ ở [dac-ta-du-lieu-demo.md](dac-ta-du-lieu-demo.md): 2 năm dữ liệu tự tạo (doanh số theo ngày, độ phủ theo tuần, tỷ lệ hộ mua và thị phần theo tháng), 6 bất thường cài sẵn có file đáp án, và 4 tài liệu công ty giả lập. Dữ liệu sinh bằng script, không lấy bộ FMCG của datastorm vì giấy phép bộ đó chưa rõ.

## 6. Kịch bản demo khoảng 3 phút

1. Mở app: bản tin sáng hiện 2 cảnh báo, trợ lý đọc tóm tắt.
2. Nói: "Vì sao độ phủ miền Tây giảm?" → biểu đồ thác nước, chỉ ra hộp 180ml và một nhà phân phối.
3. Nói: "So với cùng kỳ năm ngoái thì sao?" → biểu đồ đường, hỏi tiếp không cần nhắc lại vùng.
4. Nói: "Tháng này có khuyến mãi gì ở miền Tây?" → trả lời từ lịch khuyến mãi, có tên tài liệu.
5. Nói: "Làm báo cáo tuần cho miền Tây" → một trang báo cáo.
6. Nói: "Giá cổ phiếu Nestlé hôm nay?" → từ chối, giải thích là ngoài dữ liệu dự án.

## 7. Cấu trúc code dự kiến

```
app/
  app.py         giao diện Streamlit: chat, mic, bản tin, biểu đồ
  assistant.py   vòng tool calling, giữ ngữ cảnh hội thoại
  tools.py       query_metric, explain_change, search_docs, make_report
  charts.py      luật chọn biểu đồ, vẽ bằng Plotly
  llm.py         gọi Gemini (đổi sang Azure OpenAI khi pilot)
  speech.py      STT và TTS (đổi sang Azure Speech khi pilot)
  metrics.yaml   từ điển chỉ số
scripts/         script sinh dữ liệu
data/            CSV sinh ra (không commit)
kb/              tài liệu công ty giả lập
tests/           kiểm tra hàm tính số và luật chọn biểu đồ
```

## 8. Lịch dựng

| Ngày | Việc | Xong khi |
|---|---|---|
| 15/11 | Script sinh dữ liệu có bất thường cài sẵn; `metrics.yaml` | Dữ liệu và từ điển chỉ số qua kiểm tra |
| 16/11 | `query_metric` và `explain_change` có test | Gọi hàm ra đúng số, bắt được bất thường cài sẵn |
| 17/11 | Vòng tool calling, `search_docs`, biểu đồ, giao diện chat | Cả 6 câu trong kịch bản chạy bằng chữ |
| 18/11 | Voice (STT, TTS) | Kịch bản chạy bằng giọng nói |
| 19/11 | Bản tin sáng, `make_report`, chỉnh giao diện | Demo hoàn chỉnh; 20/11 quay video |

Nếu không kịp: bỏ `make_report` trước, rồi đến bản tin sáng. Voice và hỏi số liệu là phần phải có.

## 9. Rủi ro

| Rủi ro | Cách xử lý |
|---|---|
| Nhận dạng sai tên SKU, vùng, số | Nhắc lại câu đã hiểu; đưa danh sách tên trong từ điển chỉ số vào prompt nhận dạng |
| Mô hình bịa số | Mô hình không có đường nào để tự tính: mọi số đi qua `tools.py` |
| Mạng chậm khi demo trực tiếp | Quay video dự phòng; bật cache cho TTS các câu trong kịch bản |
| Demo trễ, không kịp quay video và viết đơn | Demo phải xong 19/11; 20–22/11 dành cho video và đơn |
