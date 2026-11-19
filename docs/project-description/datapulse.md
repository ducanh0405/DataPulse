# DataPulse: đơn MILO-2 của Nestlé

Cập nhật 14/11/2026. Đề MILO-2, "AI Brand Performance Command Center", thuộc chương trình Nestlé Vietnam AI Reinvention trên BeyondPilot. Dự án chỉ tập trung vào Nestlé, không làm cuộc thi Zalo nữa. Thiết kế demo nằm ở [demo-tro-ly-giong-noi.md](demo-tro-ly-giong-noi.md). Dự án đi trước dùng làm nền nằm ở [datastorm-so-sanh.md](datastorm-so-sanh.md). Bối cảnh thị trường Việt Nam, các đề liên quan và phần voice AI nằm ở [milo2-thuc-te-va-voice.md](milo2-thuc-te-va-voice.md). Phần xử lý viết bằng Python, giao diện chưa chọn công nghệ (xem [ADR 0001](../adr/0001-python-core-ui-deferred.md)).

Thứ tự đọc để nắm dự án trước khi code:

1. [milo2-thuc-te-va-voice.md](milo2-thuc-te-va-voice.md): bài toán thật, vì sao có voice, kế hoạch pilot.
2. [tu-dien-chi-so.md](tu-dien-chi-so.md): thuật ngữ và 4 chỉ số.
3. [dac-ta-san-pham.md](dac-ta-san-pham.md): demo làm gì, thế nào là xong.
4. [demo-tro-ly-giong-noi.md](demo-tro-ly-giong-noi.md): cách làm kỹ thuật.
5. [dac-ta-du-lieu-demo.md](dac-ta-du-lieu-demo.md): dữ liệu demo.
6. [moi-truong-va-cong-cu.md](moi-truong-va-cong-cu.md): việc chuẩn bị trước 15/11.
7. [demo-watch.md](demo-watch.md): kế hoạch demo Watch (3 ngày chạy, màn 01 và 02).

## 1. Chủ đề đã chốt

DataPulse có hai chế độ. Chế độ Theo dõi (Watch): mỗi sáng kiểm tra dữ liệu mới, so từng chỉ số với mức nền, gắn cờ biến động bất thường, giải thích nguyên nhân bằng số liệu và gửi một bản tin ngắn. Khi bằng chứng yếu thì hệ thống nói là chưa đủ chắc, không đoán. Chế độ Hỏi (Ask): người dùng hỏi bằng chữ hoặc giọng nói, hệ thống truy vấn dữ liệu, trả lời kèm số gốc và biểu đồ.

Câu hỏi nghiên cứu chính, giữ nguyên từ bản báo cáo gốc:

> Một hệ thống có thể hỗ trợ người dùng trong việc quản lý các files excel phân tích dữ liệu và báo cáo các biến động có thể tự động chạy hằng ngày , ...

Câu này chưa hoàn chỉnh (còn dấu ba chấm ở cuối), mình chưa sửa.

Ba câu hỏi phụ:

1. Quy tắc chỉ nói khi đủ chắc có chọn đúng giữa gửi và không gửi cảnh báo, giữa trả lời và từ chối không?
2. Một từ điển chỉ số có làm nền được cho phát hiện bất thường theo lịch không?
3. Dữ liệu đến mỗi ngày thường lộn xộn. Bước kiểm tra chất lượng nên đặt ở đâu để lỗi dữ liệu không thành cảnh báo giả?

## 2. Đề bài nói gì

**Hiện trạng.** Team nhãn hàng Milo và team thương mại tự gom số liệu, tự làm báo cáo. Họp thường phải chờ dữ liệu, và vấn đề bị phát hiện chậm, có khi vài tuần sau.

**Nestlé muốn gì.** Một góc nhìn hằng ngày về doanh số, độ phủ điểm bán (distribution), tỷ lệ hộ mua (penetration) và thị phần (share). AI tự gắn cờ biến động bất thường, giải thích nguyên nhân và gợi ý việc ưu tiên, để phát hiện ngay trong ngày thay vì vài tuần sau.

**Thông tin trên trang đề.** Người dùng là team Milo brand và team thương mại. Công nghệ gắn thẻ là AI tạo sinh và học máy. Ngân sách chưa xác định, thời gian triển khai do nhà cung cấp đề xuất. Microsoft Azure và Copilot được hoan nghênh nhưng không bắt buộc, yêu cầu tích hợp còn "chưa xác định". Nestlé có thể cấp dữ liệu tổng hợp sau khi duyệt, nhiều khả năng là sau khi được chọn.

**Yêu cầu của chương trình.** Phải có bản chạy thử hoặc sản phẩm đang chạy, trả lời rõ về bảo mật dữ liệu, và pilot được tại Việt Nam. Trang đề liệt kê các tiêu chí sàng lọc là bảo vệ dữ liệu, tích hợp hệ thống, khách hàng tham chiếu và sẵn sàng pilot tại Việt Nam, không có thang điểm công bố. Không có giải tiền mặt, người nộp giữ quyền sở hữu trí tuệ.

**Mốc thời gian.** 11/11 buổi giới thiệu online (15:00–16:00), 22/11 lúc 23:59 hạn nộp đơn, 27/11 có kết quả, 15/12 Matching Day tại TP.HCM.

**Dữ liệu.** MILO-2 cần chỉ số ở cấp thương hiệu. Doanh số và độ phủ suy ra được từ dữ liệu giao dịch. Tỷ lệ hộ mua và thị phần thì không, vì chúng đến từ dữ liệu panel hoặc kiểm kê bán lẻ. Đây là suy luận của mình, chưa kiểm chứng. Bộ dữ liệu bán lẻ công khai cũng thường thiếu hai chỉ số này, nên phải tự tổng hợp hoặc hỏi Nestlé.

## 3. Cách DataPulse làm

Luồng chạy hằng ngày có sáu bước:

1. Nạp dữ liệu mới (Excel, CSV hoặc bảng).
2. Kiểm tra chất lượng: thiếu ngày, trùng dòng, số vô lý. Nguồn không đạt bị loại và báo thành một dòng; nguồn sạch vẫn chạy tiếp.
3. Tính chỉ số và so với các mức nền độc lập: cùng kỳ năm trước, trung bình 4 tuần, mùa vụ. Dải dự báo phân vị Q02–Q98 lấy từ datastorm là phương án để sau, không nằm trong bản demo.
4. Gắn cờ khi các mức nền cùng thấy lệch.
5. Giải thích: doanh số bằng số điểm bán (lượt điểm bán có mua) nhân sản lượng mỗi điểm bán nhân giá thuần, rồi khoan sâu theo vùng, kênh và SKU. Cách phân rã này là thông lệ ngành, đề không ghi sẵn.
6. Gửi bản tin ngắn. Người dùng hỏi thêm bằng ngôn ngữ thường.

Kiến trúc: một lõi (hồ sơ dữ liệu, kiểm tra chất lượng, từ điển chỉ số, liên kết thực thể) nuôi hai chế độ là Theo dõi và Hỏi. Cả hai đi qua cổng tin cậy trước khi ra kết quả.

Từ điển chỉ số định nghĩa mỗi chỉ số một lần (tên tiếng Việt, tên tiếng Anh, công thức, chiều phân tích). Thêm thương hiệu hay lĩnh vực mới thì thêm từ điển, không sửa code.

Ba nguyên lý giữ thiết kế đứng vững:

1. **Ngưỡng do chi phí quyết định.** Cảnh báo giả làm người dùng mất tin, bỏ sót thì trễ một vấn đề thật. Chỉ gửi cảnh báo khi xác suất bất thường thật p ≥ λ/(1 + λ), với λ là chi phí tương đối của một cảnh báo giả. Trong bản demo, p là tỷ lệ mức nền đồng ý, nên với λ = 2 cảnh báo được gửi khi ít nhất 2 trong 3 mức nền đồng ý (xem [ADR 0002](../adr/0002-confidence-gate.md)).
2. **Hàm tính, mô hình diễn giải.** Mọi con số do hàm đã kiểm thử tính. Mô hình chỉ điền form chọn chỉ số, phạm vi và kỳ; lời văn (cả Ask lẫn bản tin) là mẫu câu trong code, số điền từ hàm. Mỗi cảnh báo truy ngược được về số gốc.
3. **Nguồn lỗi bị loại, nguồn sạch vẫn chạy.** Ngày thiếu hoặc số vô lý thì nguồn đó không được tính chỉ số và được báo thành một dòng; các nguồn sạch vẫn chạy và bản tin vẫn ra.

Các điểm giữ cho hệ thống ổn định: chạy lại được và không ghi trùng khi lỗi giữa chừng, gộp cảnh báo trùng, đặt ngưỡng tối thiểu, ghi log và có báo cáo trạng thái mỗi lần chạy.

Ý tưởng phụ cần thử:

- Chế độ Theo dõi chạy bằng chính đường đi của chế độ Hỏi: một tập câu hỏi cố định như "doanh số tuần này lệch bao nhiêu so với mức nền?" được hỏi theo lịch.
- Từ điển chỉ số mang theo mẫu diễn giải, để câu trả lời và cảnh báo cùng một giọng văn.
- Mỗi lần hệ thống từ chối một câu hỏi, ghi lại thành một ca kiểm thử.

## 4. Khác gì Copilot

Nestlé đã có Microsoft Copilot, vốn cũng hỏi đáp được trên Excel và Power BI. Đơn phải nói rõ DataPulse khác ở bốn điểm:

- Tự phát hiện bất thường mà không cần ai hỏi.
- Giải thích nguyên nhân bằng phân rã có số liệu.
- Biết từ chối thay vì bịa.
- Đọc được Excel lộn xộn mà không cần dựng mô hình dữ liệu trước.

## 5. Phạm vi bản đầu

**Làm:** lớp đọc dữ liệu, từ điển chỉ số, phát hiện bất thường và giải thích, cổng tin cậy, log; một bản demo trên dữ liệu tự tạo.

**Chưa làm:** đề CMS-1 (Media Intelligence Hub), gửi cảnh báo qua Teams hoặc Copilot. Có thể quay lại sau 22/11.

## 6. Đơn Nestlé: sáu câu hỏi

| Câu hỏi của Nestlé | Ý tưởng hiện tại | Tình trạng |
|---|---|---|
| Hiểu bài toán thế nào? | Team Milo tự gom số liệu, họp phải chờ, vấn đề phát hiện chậm vài tuần | Sẵn sàng, lấy từ trang đề |
| Pilot chứng minh điều gì? | Phát hiện đúng bất thường cài sẵn trong ngày; rút ngắn thời gian từ lúc có dữ liệu đến lúc có cảnh báo; giảm thời gian trả lời câu hỏi | Cần định nghĩa số đo cụ thể |
| Giải pháp là gì? | Pipeline hằng ngày (kiểm tra chất lượng, bất thường, giải thích) cộng hỏi–đáp biết từ chối | Có thiết kế, chưa có sản phẩm |
| Cần dữ liệu và tích hợp nào? | Nhận file hoặc kết nối theo từ điển chỉ số; chưa biết nguồn thật | Chờ buổi giới thiệu 11/11 |
| Đã thử ở đâu? | Datastorm 2025 (dự báo FMCG, dashboard, insight bằng LLM) làm tiền thân; demo trên dữ liệu tổng hợp | Yếu nhất: chưa có khách hàng hay lần chạy thật |
| Nestlé giữ lại năng lực gì? | Từ điển chỉ số và luật cảnh báo do Nestlé sở hữu, log, tài liệu bàn giao | Cần chốt cách bàn giao |

Điểm mạnh nên nhấn: chạy được offline, dữ liệu không rời môi trường của Nestlé, hiểu tiếng Việt. Điểm yếu cần xử lý: khách hàng tham chiếu và "sản phẩm đang chạy". Nên tìm một người dùng thử thật cho pipeline, dù chỉ là một cửa hàng nhỏ.

## 7. Bảo mật

- Chạy trong môi trường đám mây của khách (Microsoft Azure với Nestlé). Mô hình ngôn ngữ cũng chạy trong đó, không gọi dịch vụ ngoài. Datastorm hiện dùng Gemini nên lớp này phải đổi.
- Phân quyền theo vai trò: mỗi team chỉ thấy thương hiệu được cấp.
- Ghi vết đầy đủ cho từng cảnh báo và câu trả lời: dòng nguồn, phiên bản code, thời điểm.
- Trong giai đoạn phát triển chỉ dùng dữ liệu tổng hợp.

## 8. Điểm chưa xác minh

- Nguồn dữ liệu thật của MILO-2 (Nielsen, Kantar hay hệ thống nội bộ), định dạng và tần suất cập nhật.
- Phạm vi pilot và yêu cầu chi tiết, vì phần này nằm sau trang đăng nhập.
- Có bắt buộc chạy trong tenant Azure của Nestlé không, có được dùng LLM ngoài Azure OpenAI không.
- Một bản chạy tốt trên dữ liệu tổng hợp có được tính là "sản phẩm đang chạy" không.
- Dải Q02–Q98 của datastorm có bắt được bất thường cài sẵn không. Chưa chạy thử.
- Luật Chow và độ đồng thuận giữa nhiều phương án là kiến thức nền của mình, chưa tra nguồn.
- Giả thuyết trung tâm, một cổng tin cậy dùng được cho cả cảnh báo và hỏi đáp, chưa được thử.

## 9. Lịch

| Ngày | Việc |
|---|---|
| 11/11 | Đã dự buổi giới thiệu; nguồn dữ liệu và yêu cầu Azure chưa được xác nhận |
| 12–14/11 | Thiết lập dự án, chưa code: chốt phạm vi, từ điển chỉ số, đặc tả dữ liệu demo, tài khoản và công cụ. Đã xong, bắt đầu dựng khung ngày 14/11 |
| 15–19/11 | Dựng demo theo thứ tự module trong [app/README.md](../../app/README.md) |
| 20/11 | Quay video demo |
| 21/11 | Viết và nộp đơn |
| 22/11 23:59 | Hạn nộp đơn (ngày dự phòng) |
| 27/11 | Có kết quả |
| 15/12 | Matching Day tại TP.HCM |

## 10. Câu hỏi cho buổi giới thiệu 11/11

- Dữ liệu MILO-2 đến từ Nielsen, Kantar hay hệ thống bán hàng nội bộ? Định dạng và tần suất cập nhật?
- Nestlé có cấp dữ liệu tổng hợp không, khi nào?
- Có bắt buộc chạy trong tenant Azure không? Có được dùng LLM ngoài Azure OpenAI không?
- Một bản chạy tốt trên dữ liệu tổng hợp có được tính là "sản phẩm đang chạy" không?
