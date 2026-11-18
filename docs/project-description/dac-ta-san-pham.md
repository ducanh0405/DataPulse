# Đặc tả sản phẩm DataPulse (bản demo)

Cập nhật 12/11/2026. Tài liệu này định nghĩa demo phải làm gì và thế nào là xong. Thiết kế kỹ thuật nằm ở [demo-tro-ly-giong-noi.md](demo-tro-ly-giong-noi.md), định nghĩa chỉ số ở [tu-dien-chi-so.md](tu-dien-chi-so.md), dữ liệu ở [dac-ta-ban-tin-sang.md](../../scripts/dac-ta-ban-tin-sang.md) (đặc tả [dac-ta-du-lieu-demo.md](dac-ta-du-lieu-demo.md) là bộ cũ).

## 1. Mục tiêu

Trong khoảng 3 phút video, chứng minh với Nestlé rằng DataPulse:

1. Tự phát hiện đúng các bất thường cài sẵn trong dữ liệu Milo giả lập, và không báo nhầm mùa Tết.
2. Giải thích nguyên nhân bằng số liệu và gợi ý việc nên làm.
3. Trả lời câu hỏi bằng giọng nói tiếng Việt, kèm số gốc và biểu đồ.
4. Từ chối khi câu hỏi ngoài dữ liệu dự án hoặc không đủ chắc.

## 2. Người dùng

| Người dùng | Cần gì | Dùng thế nào trong demo |
|---|---|---|
| Brand manager Milo (văn phòng) | Biết mỗi sáng chỉ số nào lệch, vì sao; hỏi tiếp trong họp | Xem bản tin sáng, hỏi bằng chữ hoặc giọng nói, tạo báo cáo |
| RSM/ASM (ngoài thị trường) | Biết vùng mình có gì bất thường; hỏi rảnh tay | Hỏi bằng giọng nói, nghe trả lời ngắn |

## 3. Tính năng

Mức ưu tiên cho demo: **Phải có** (thiếu thì không nộp), **Nên có** (làm nếu kịp), **Để sau** (chỉ nhắc trong đơn).

| Mã | Tính năng | Ưu tiên |
|---|---|---|
| F1 | Nạp dữ liệu và kiểm tra chất lượng | Phải có |
| F2 | Từ điển chỉ số | Phải có |
| F3 | Phát hiện bất thường | Phải có |
| F4 | Giải thích nguyên nhân | Phải có |
| F5 | Gợi ý việc nên làm | Nên có |
| F6 | Bản tin sáng | Nên có |
| F7 | Hỏi số liệu | Phải có |
| F8 | Biểu đồ | Phải có |
| F9 | Hỏi tài liệu công ty | Phải có |
| F10 | Giọng nói (nghe và đọc) | Phải có |
| F11 | Báo cáo theo yêu cầu | Nên có |
| F12 | Từ chối có lý do | Phải có |
| F13 | Nhật ký | Phải có |
| F14 | Ghi chú giọng nói từ thị trường | Để sau |
| F15 | Gửi qua Teams, phân quyền | Để sau |

### F1. Nạp dữ liệu và kiểm tra chất lượng

- **Vào:** các file CSV trong `data/`.
- **Ra:** bảng trong DuckDB, hoặc báo lỗi dữ liệu.
- **Kiểm tra:** thiếu ngày, dòng trùng, số âm hoặc vô lý, mã vùng hoặc SKU không có trong danh mục.
- **Xong khi:** file sạch nạp được; file có lỗi cài sẵn bị loại và báo đúng loại lỗi, đúng dòng.

### F2. Từ điển chỉ số

- **Nội dung:** mỗi chỉ số có tên Việt, tên Anh, từ đồng nghĩa (ví dụ "độ phủ", "phân phối", "distribution"), công thức, chiều phân tích, tần suất. Lấy từ [tu-dien-chi-so.md](tu-dien-chi-so.md).
- **Xong khi:** mọi tham số trợ lý dùng đều được kiểm tra với từ điển; tên lạ bị từ chối hoặc hỏi lại.

### F3. Phát hiện bất thường

- **Vào:** dữ liệu đã nạp, ngày chạy.
- **Ra:** danh sách cảnh báo: chỉ số, phạm vi (vùng, kênh, SKU), mức lệch, các mức nền đồng ý.
- **Xong khi:** bắt đủ các sự cố cài sẵn trong file đáp án `data/answer_key/incidents.csv` (bộ hiện hành); không gắn cờ tuần Tết; không gắn cờ đợt tăng nằm trong lịch khuyến mãi.

### F4. Giải thích nguyên nhân

- **Ra:** phân rã doanh số thành số điểm bán × sản lượng mỗi điểm bán × giá thuần, rồi theo vùng, kênh, SKU, NPP; chỉ ra phần đóng góp lớn nhất.
- **Xong khi:** với mỗi bất thường cài sẵn, phần đóng góp lớn nhất trùng với nguyên nhân ghi trong file đáp án `data/answer_key/incidents.csv`.

### F5. Gợi ý việc nên làm

- **Cách làm:** tra bảng nguyên nhân → việc trong [tu-dien-chi-so.md](tu-dien-chi-so.md) mục 4. Mô hình không tự nghĩ ra việc.
- **Xong khi:** mỗi cảnh báo có một việc gợi ý và người nhận.

### F6. Bản tin sáng

- **Ra:** tối đa 3 cảnh báo quan trọng nhất, mỗi cái 1–2 câu và một việc gợi ý; bản đọc thành tiếng khoảng 30–60 giây.
- **Xong khi:** mở app là thấy bản tin của ngày chạy demo.

### F7. Hỏi số liệu

- **Vào:** câu hỏi tiếng Việt (chữ hoặc giọng nói).
- **Ra:** câu đã hiểu (chỉ số, thời gian, bộ lọc), câu trả lời, bảng số, biểu đồ, nguồn.
- **Hỏi tiếp:** giữ ngữ cảnh câu trước ("còn miền Bắc thì sao?").
- **Xong khi:** các câu số liệu trong kịch bản ra đúng số, khớp với số tính tay bằng SQL.

### F8. Biểu đồ

- **Luật:** có thời gian → đường; một chiều phân loại → cột ngang; phân rã → thác nước; một số → thẻ số lớn.
- **Xong khi:** mỗi câu trả lời số liệu có đúng loại biểu đồ, số trên biểu đồ khớp bảng.

### F9. Hỏi tài liệu công ty

- **Vào:** câu hỏi về kế hoạch, khuyến mãi, định nghĩa, danh sách NPP.
- **Ra:** câu trả lời kèm tên tài liệu.
- **Xong khi:** câu hỏi khuyến mãi trong kịch bản trả lời đúng và có tên tài liệu; câu hỏi không có trong tài liệu bị từ chối.

### F10. Giọng nói

- **Nghe:** ghi âm trong trình duyệt → văn bản tiếng Việt có dấu.
- **Đọc:** câu trả lời ngắn được đọc bằng giọng nữ tiếng Việt.
- **Xong khi:** nhận dạng đúng ý ít nhất 8/10 câu thử (do 2 người khác nhau nói); thời gian từ lúc nói xong đến lúc bắt đầu nghe trả lời dưới khoảng 8 giây (mục tiêu, đo khi dựng).

### F11. Báo cáo theo yêu cầu

- **Ra:** một trang gồm 4 chỉ số của vùng, các cảnh báo, 2–3 biểu đồ; tải về được.
- **Xong khi:** "Làm báo cáo tuần cho miền Tây" ra được trang đó.

### F12. Từ chối có lý do

- **Khi nào:** câu hỏi ngoài dữ liệu và tài liệu dự án; chỉ số hoặc bộ lọc không có trong từ điển; dữ liệu không đủ; bằng chứng yếu.
- **Xong khi:** câu ngoài phạm vi trong kịch bản bị từ chối và lý do được nói rõ.

### F13. Nhật ký

- **Ghi:** thời điểm, văn bản đã nhận dạng, tham số truy vấn, kết quả, câu trả lời, phiên bản code.
- **Xong khi:** mỗi lượt hỏi và mỗi cảnh báo có một dòng log truy ngược được.

## 4. Yêu cầu chung

- Giao diện tiếng Việt, gọn, dùng được ngay không cần hướng dẫn.
- Mọi con số do hàm tính; mô hình không có đường nào tự tạo số.
- Chỉ dùng dữ liệu tự tạo. Không có dữ liệu thật của Nestlé hay của ai trong repo.
- Mỗi dịch vụ ngoài (mô hình, giọng nói) nằm trong một file riêng để đổi sang Azure khi pilot.

## 5. Ngoài phạm vi demo

Gửi qua Teams, phân quyền, ghi chú giọng nói từ thị trường, kết nối dữ liệu thật, đăng nhập, chạy theo lịch tự động (demo bấm chạy tay cho một ngày cố định).

## 6. Demo xong khi

- Tất cả tính năng "Phải có" đạt điều kiện "Xong khi".
- Kịch bản 6 câu ở mục 6 của [demo-tro-ly-giong-noi.md](demo-tro-ly-giong-noi.md) chạy trọn bằng giọng nói, hai lần liên tiếp không lỗi.
- Có video khoảng 3 phút.
