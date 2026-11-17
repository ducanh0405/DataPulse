# Datastorm và DataPulse: giống và khác

Cập nhật 10/11/2026. Mình chỉ đọc README, docs và báo cáo kỹ thuật của datastorm (`D:\Dự án\datastorm`), chưa mở code. Các con số về mô hình lấy từ báo cáo, chưa chạy lại.

## 1. Datastorm là gì

Nền tảng business intelligence cho bán lẻ FMCG, làm cho cuộc thi DataStorm 2025 (nhóm Lunous). Đầu vào là bộ dữ liệu FMCG hơn 1,1 triệu dòng: ba năm bán hàng theo ngày, 15 nước, hơn 60 thành phố, bốn kênh (Modern Trade, Traditional Trade, Wholesale, E-commerce), hơn 350 SKU có phân loại ABC và XYZ.

Phần lõi là dự báo nhu cầu bằng XGBoost phân vị (7 mức từ Q02 đến Q98), hiệu chỉnh bằng CQR, với R² 0,8587, SMAPE 30,59% và coverage 90,9%. Quanh đó có bảy module: dự báo, tồn kho, định giá động, insight bằng LLM (khung SITUATION-IMPACT-ACTION, có cảnh báo rủi ro), market basket, gợi ý sản phẩm và phân khúc khách hàng. Có dashboard Next.js kèm chatbot Gemini, Neo4j cho đồ thị sản phẩm và một điểm vào duy nhất `src/main_orchestrator.py`.

## 2. Giống nhau

| Điểm | Datastorm | DataPulse (MILO-2) |
|---|---|---|
| Ngành | FMCG | FMCG (nhãn Milo) |
| Dữ liệu | Doanh số theo ngày, SKU, vùng, kênh | Doanh số, độ phủ, hộ mua, thị phần; theo vùng, kênh, SKU |
| Nhịp chạy | Pipeline chạy hằng ngày | Chạy hằng ngày |
| Kiểm tra dữ liệu | Có bước `4_data_validation` | Nguồn không đạt bị loại và báo; nguồn sạch vẫn chạy |
| Giải thích bằng LLM | Module `llm_insights`, có cảnh báo rủi ro | Giải thích bất thường từ số đã tính |
| Hàm tính, mô hình viết | Số do pipeline tính, LLM viết insight | Cùng nguyên tắc |
| Giao diện | Dashboard Next.js có chatbot | Bản demo cần một giao diện tương tự |
| Cách tính tin cậy | Khoảng dự báo có coverage đo được | Cổng tin cậy cần một xác suất đáng tin |

## 3. Khác nhau

| Điểm | Datastorm | DataPulse (MILO-2) |
|---|---|---|
| Mục đích | Lập kế hoạch cung ứng: dự báo, tồn kho, giá | Theo dõi sức khỏe thương hiệu: phát hiện sớm và giải thích |
| Câu hỏi chính | Ngày mai bán bao nhiêu, đặt bao nhiêu hàng? | Hôm nay có gì lệch bất thường, vì sao? |
| Phát hiện bất thường | Chưa có | Là lõi |
| Chỉ số thương hiệu | Không có hộ mua, thị phần; độ phủ chỉ suy ra được | Cần cả bốn chỉ số |
| Hỏi đáp | Chatbot trả lời kiến thức chung; gọi hàm lấy dữ liệu còn ghi là "planned" | Hỏi đáp có nguồn và biết từ chối |
| Dữ liệu vào | Một bộ dữ liệu sạch, cố định | Excel lộn xộn, đến mỗi ngày |
| LLM | Google Gemini | Phải chạy trong môi trường của Nestlé (Azure) |
| Phạm vi | Bảy module | Chỉ phần theo dõi và giải thích |
| Dữ liệu dashboard | Mẫu mô phỏng bằng tiếng Anh, tách khỏi pipeline thật | Cần đọc đúng đầu ra của pipeline |
| Từ chối | Không có | Cổng tin cậy theo chi phí |

## 4. Dùng lại gì, bỏ gì, làm mới gì

**Dùng lại (đề xuất, chưa thử):**

- Dải dự báo Q02–Q98 làm một mức nền trong phát hiện bất thường: số thực tế rơi ngoài dải thì nghi bất thường. Hai mức nền còn lại là cùng kỳ năm trước và trung bình 4 tuần, để có độ đồng thuận cho cổng tin cậy. Bản demo dùng mùa vụ làm mức nền thứ ba (xem [ADR 0002](../adr/0002-confidence-gate.md)); dải Q02–Q98 là phương án để sau.
- Bước kiểm tra chất lượng dữ liệu và khung chạy từ `main_orchestrator.py`.
- Module `llm_insights` làm mẫu cho bản tin giải thích.
- Dashboard Next.js làm khung giao diện demo.
- Bộ dữ liệu FMCG làm dữ liệu nền cho demo, kèm vài bất thường cài sẵn để chứng minh phát hiện đúng.

**Bỏ khỏi đơn MILO-2:** tồn kho, định giá động, market basket, gợi ý sản phẩm, phân khúc khách hàng, Neo4j. Các phần này ngoài phạm vi đề và làm đơn loãng.

**Làm mới:**

- Phát hiện bất thường và phân rã nguyên nhân theo vùng, kênh, SKU.
- Hai chỉ số hộ mua và thị phần: tự tổng hợp cho demo hoặc xin dữ liệu từ Nestlé.
- Cổng tin cậy và ghi vết cho từng cảnh báo.
- Đổi lớp LLM sang mô hình chạy trong môi trường Nestlé.
- Nối dashboard với đầu ra thật của pipeline thay cho dữ liệu mô phỏng.

## 5. Rủi ro

- Datastorm là sản phẩm cuộc thi, không phải khách hàng tham chiếu. Nêu nó như dự án tiền thân, đừng gọi là triển khai thực tế.
- README ghi dashboard dùng dữ liệu mẫu. Nếu Nestlé hỏi "sản phẩm đang chạy", câu trả lời phải rõ phần nào chạy thật.
- Nguồn gốc và giấy phép của bộ dữ liệu FMCG chưa rõ, cần kiểm tra trước khi dùng cho demo thương mại.
- Chưa biết dải dự báo bắt bất thường tốt đến đâu. Một dải có coverage 90,9% sẽ để lọt các lệch nhỏ nằm trong dải.
- Chưa mở code, nên chưa biết tái dùng được bao nhiêu mà không phải viết lại.

## 6. Việc kiểm tra tiếp theo

1. Chạy pipeline datastorm trên một phần dữ liệu, cài sẵn vài bất thường (giảm doanh số một kênh, mất một SKU khỏi một vùng), xem dải Q02–Q98 có bắt được không.
2. Xác nhận giấy phép bộ dữ liệu FMCG.
3. Xem `llm_insights` và dashboard có tách ra dùng riêng được không.
