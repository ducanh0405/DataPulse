# Thuật ngữ và từ điển chỉ số

Cập nhật 12/11/2026. Định nghĩa dưới đây là cách hiểu thông dụng trong ngành FMCG. Nestlé có thể định nghĩa khác, nên mọi công thức cần xác nhận với team Milo ở giai đoạn 0 của pilot. Từ điển này là nguồn cho file `metrics.yaml` khi code.

## 1. Thuật ngữ

### Kênh và chuỗi phân phối

| Thuật ngữ | Nghĩa |
|---|---|
| NPP (nhà phân phối) | Doanh nghiệp mua hàng từ Nestlé và bán lại cho điểm bán trong một khu vực |
| Sell-in | Nestlé bán cho NPP |
| Sell-out | NPP bán cho điểm bán. Có nơi dùng "sell-out" cho điểm bán bán cho người mua; ở đây gọi phần đó là offtake |
| Offtake | Điểm bán bán cho người tiêu dùng. Thường chỉ biết qua retail audit |
| GT (general trade, kênh truyền thống) | Tạp hóa, sạp chợ, đại lý |
| MT (modern trade, kênh hiện đại) | Siêu thị, đại siêu thị, cửa hàng tiện lợi |
| eCom | Sàn thương mại điện tử (Shopee, Lazada, TikTok Shop) |
| DMS | Hệ thống quản lý bán hàng của NPP: đơn hàng, điểm bán, viếng thăm |
| DSA (distributor stock availability) | Tồn kho đủ bán ở NPP. Đề SC-3 dự báo khi nào DSA hỏng |
| SKU | Một mã hàng cụ thể, ví dụ Milo hộp 180ml lốc 4 |

### Người và bộ phận

| Thuật ngữ | Nghĩa |
|---|---|
| Brand team | Team nhãn hàng Milo: kế hoạch, ngân sách, chương trình |
| RSM | Regional Sales Manager, quản lý bán hàng một vùng |
| ASM | Area Sales Manager, quản lý một khu vực nhỏ hơn trong vùng |
| Sales rep (nhân viên bán hàng) | Đi tuyến, viếng thăm và lấy đơn ở điểm bán |
| CDT | Customer Development Team, phát triển khách hàng và kênh |
| CMI | Consumer & Market Insights, nghiên cứu thị trường |
| BU | Business Unit, đơn vị kinh doanh theo ngành hàng |

### Nguồn dữ liệu thị trường

| Thuật ngữ | Nghĩa |
|---|---|
| Retail audit | Công ty nghiên cứu (ví dụ NielsenIQ) đo doanh số và độ phủ trên một mẫu cửa hàng, suy ra toàn thị trường. Nguồn chính của thị phần |
| Household panel | Công ty nghiên cứu (ví dụ Worldpanel) theo dõi một mẫu hộ gia đình ghi lại mọi lần mua. Nguồn chính của tỷ lệ hộ mua |
| Tonic food drink (TFD) | Ngành thức uống dinh dưỡng, nơi Milo và Ovaltine cạnh tranh. Cách định nghĩa ngành làm thay đổi con số thị phần |

### Phân tích

| Thuật ngữ | Nghĩa |
|---|---|
| Mức nền (baseline) | Mức "bình thường" để so: cùng kỳ năm trước, trung bình 4 tuần gần nhất, hoặc mức theo mùa vụ |
| YoY | So với cùng kỳ năm trước |
| L4W | Trung bình 4 tuần gần nhất (last 4 weeks) |
| Tuần | Tính từ thứ Hai đến Chủ nhật (tuần ISO). "Tuần này" là tuần đầy đủ gần nhất, để không so một tuần chưa hết với một tuần trọn. Quy ước nháp, chốt lại với Nestlé ở pilot. |
| Bất thường | Chỉ số lệch khỏi mức nền nhiều hơn mức dao động thường thấy |
| Cổng tin cậy | Luật quyết định gửi hay không gửi cảnh báo, trả lời hay từ chối (xem [datapulse.md](datapulse.md)) |
| λ | Chi phí của một cảnh báo giả so với lợi ích của một cảnh báo đúng. λ = 2 nghĩa là một cảnh báo giả hại gấp đôi một cảnh báo đúng có lợi; khi đó chỉ gửi khi xác suất đúng từ 2/3 trở lên |

## 2. Từ điển chỉ số

### 2.1 Doanh số và sản lượng

| Mục | Nội dung |
|---|---|
| Tên | Doanh số (value sales), sản lượng (volume) |
| Công thức | Tổng giá trị bán (VND); tổng số đơn vị hoặc kg bán |
| Chiều phân tích | Ngày, tuần, tháng; vùng, tỉnh; kênh; SKU; NPP |
| Tần suất | Hằng ngày |
| Nguồn thật | Sell-in từ hệ thống Nestlé, sell-out từ DMS (cần xác nhận) |
| Ví dụ | Doanh số Milo miền Tây tuần 45 là 12,4 tỷ đồng, tăng 6% YoY |

### 2.2 Độ phủ (distribution)

Có hai kiểu, cần hỏi Nestlé dùng kiểu nào.

| Mục | Độ phủ số (numeric distribution, ND) | Độ phủ có trọng số (weighted distribution, WD) |
|---|---|---|
| Công thức | Số cửa hàng có bán SKU / tổng số cửa hàng trong phạm vi × 100 | Doanh số ngành của các cửa hàng có bán SKU / doanh số ngành của tất cả cửa hàng × 100 |
| Ý nghĩa | Bao nhiêu phần trăm cửa hàng có hàng | Có hàng ở những cửa hàng bán nhiều hay bán ít |
| Ví dụ | 6.000 / 10.000 tạp hóa có Milo hộp 180ml → ND 60% | 6.000 tạp hóa đó chiếm 80% doanh số ngành → WD 80% |
| Nguồn | Retail audit; hoặc nội bộ là số điểm bán có mua hàng trong kỳ (active outlets) từ DMS |
| Tần suất | Retail audit: hằng tháng hoặc hai tháng; DMS: hằng tuần |

Cho demo: dùng **số điểm bán có mua hàng trong tuần** từ DMS giả lập, vì đây là thứ có được hằng tuần.

### 2.3 Tỷ lệ hộ mua (penetration)

| Mục | Nội dung |
|---|---|
| Công thức | Số hộ mua Milo ít nhất một lần trong kỳ / tổng số hộ × 100 |
| Chỉ số đi kèm | Tần suất mua (số lần mua mỗi hộ mua), lượng mỗi lần mua |
| Nguồn | Household panel |
| Tần suất | Hằng tháng, thường là số cộng dồn 12 tuần hoặc 52 tuần |
| Ví dụ | 45% hộ thành thị mua Milo trong 52 tuần qua |

### 2.4 Thị phần (market share)

| Mục | Nội dung |
|---|---|
| Công thức | Doanh số Milo / doanh số toàn ngành trong cùng phạm vi × 100. Có thị phần theo giá trị và theo sản lượng |
| Lưu ý | Ngành gồm những gì (chỉ TFD, hay cả sữa có hương vị) thay đổi kết quả rất nhiều |
| Nguồn | Retail audit |
| Tần suất | Hằng tháng hoặc hai tháng |

### 2.5 Chỉ số suy ra dùng để giải thích

| Chỉ số | Công thức | Dùng để |
|---|---|---|
| Doanh số mỗi điểm bán (rate of sale) | Doanh số / số điểm bán có mua hàng | Tách doanh số giảm do mất điểm bán hay do mỗi điểm bán bán ít đi |
| Giá bình quân | Doanh số / sản lượng | Phát hiện doanh số đổi do giá hay do lượng |

Hai cách phân rã chính:

- **Từ dữ liệu bán hàng:** doanh số = số điểm bán có mua hàng × doanh số mỗi điểm bán. Nếu doanh số giảm 10% mà số điểm bán giảm 9% thì nguyên nhân chủ yếu là mất điểm bán (độ phủ), không phải sức mua.
- **Từ dữ liệu hộ gia đình:** doanh số = số hộ × tỷ lệ hộ mua × tần suất mua × lượng mỗi lần × giá. Dùng khi có dữ liệu panel.

## 3. Mức nền và luật gắn cờ (bản nháp)

| Mức nền | Cách tính | Bắt được gì |
|---|---|---|
| YoY | Cùng tuần năm trước. Tuần Tết so với tuần Tết năm trước theo lịch âm, không theo số tuần | Lệch so với năm ngoái |
| L4W | Trung bình 4 tuần trước | Thay đổi đột ngột |
| Mùa vụ | Mức kỳ vọng theo mùa (Tết, tựu trường, khuyến mãi trong lịch) | Lệch dù đã tính mùa vụ |

Luật nháp: gắn cờ khi ít nhất 2 trong 3 mức nền cùng cho thấy chỉ số lệch quá ngưỡng, cùng chiều. Ngưỡng và λ chốt khi có dữ liệu demo và chỉnh lại với Nestlé ở pilot.

## 4. Từ nguyên nhân đến việc nên làm (bản nháp)

Đề MILO-2 yêu cầu gợi ý việc ưu tiên. Để hệ thống không tự bịa việc, mỗi kiểu nguyên nhân gắn với một việc do team Milo duyệt:

| Nguyên nhân phát hiện được | Việc gợi ý | Gửi ai |
|---|---|---|
| Số điểm bán giảm ở một NPP | Kiểm tra tồn kho và giao hàng của NPP đó | RSM/ASM vùng |
| Doanh số mỗi điểm bán giảm, số điểm bán giữ nguyên | Kiểm tra khuyến mãi đối thủ, giá bán tại điểm bán | ASM, brand team |
| Thị phần giảm ở kênh MT | Rà chương trình trưng bày và khuyến mãi tại chuỗi | CDT, brand team |
| Tỷ lệ hộ mua giảm | Rà truyền thông và chương trình dùng thử | Brand team |
| Tăng đột biến khớp lịch khuyến mãi | Không cảnh báo; ghi là đúng kỳ vọng | Không gửi |
