# Đặc tả dữ liệu demo và bản tin sáng

Ngày quyết định: 15/11/2026.

## 1. Mục đích và phạm vi

Tài liệu này đặc tả hai thứ:

- Dữ liệu demo do `scripts/gendata.py` sinh ra.
- Quy tắc của bản tin sáng (Watch).

Ask và giọng nói nằm ngoài tài liệu này.

Toàn bộ dữ liệu là dữ liệu tự tạo, không phải số liệu thật của Nestlé hay của thị trường.

`scripts/gendata.py` đã thay `make_data.py` cũ, đã xóa sau lần nộp 16/11/2026.

## 2. Dữ liệu

### 2.1 Khung chung

| Mục | Giá trị |
|---|---|
| Khoảng ngày | 01/01/2024 đến Chủ nhật 15/11/2026 |
| Ngày chạy demo | Thứ Hai 16/11/2026, chạy tay |
| Mức dữ liệu | Nestlé/Milo và NPP. Không có mức cửa hàng |
| Vùng | 6 |
| Kênh | 4: TT, MT, eCommerce, OOH |
| SKU | 7, như script cũ |
| NPP | 12, chỉ ở kênh TT |

### 2.2 NPP

- Mỗi vùng có 2 NPP. Mã dạng `NPP-<vùng>-01` và `NPP-<vùng>-02`.
- Điểm bán của vùng chia 60/40 cho hai NPP.
- Lý do có mức NPP: khi một NPP có vấn đề, vùng chỉ giảm một phần. Bản tin phải chỉ ra đúng NPP.

### 2.3 Ai giữ dữ liệu nào

Đây là thông lệ ngành, chưa xác nhận với Nestlé.

| Dữ liệu | Bảng/file | Ai giữ | Ghi chú |
|---|---|---|---|
| Sell-in Nestlé → NPP, tồn kho NPP | `sellin_daily` | Nestlé | Theo NPP × SKU |
| NPP bán cho tạp hóa ở TT | `sales_daily` | NPP | Có `npp_id` |
| MT, eCommerce, OOH | `sales_daily` | Nestlé, mức tổng hợp | `npp_id` trống |
| Thị phần, penetration | file riêng, mỗi loại một file | Đơn vị đo bên ngoài | Có `published_date` |
| Giá niêm yết | `price_changes` | Nestlé đặt | |
| Dữ liệu gốc | `dim_date`, `dim_product`, `dim_region_channel`, `dim_distributor` | Nestlé | |

### 2.4 Khuyến mãi

- `promotions.csv` chỉ chứa chương trình có kế hoạch.
- Cột `funded_by` nhận `nestle` hoặc `chain_joint`. `chain_joint` chỉ xuất hiện ở MT.
- Giảm giá ngoài kế hoạch (NPP hay chuỗi tự giảm) không nằm trong `promotions.csv`.
- Giảm giá ngoài kế hoạch chỉ thể hiện qua giá thuần trong `sales_daily`, với `promo_id` trống. Đây là tín hiệu bản tin phải bắt.

### 2.5 Vấn đề kinh doanh cài sẵn

- Gồm I01 đến I18, trừ I13 (đã bỏ), và S01.
- Vấn đề kênh TT I01, I04, I05, I08, I09, I15, I17 gán cho `NPP-<vùng>-01`.
- I07 và I14 áp cho mọi NPP trong vùng.
- I16, I17, I18 kéo dài đến 15/11 và đang mở.
- I12: mỗi dòng của ngày 14/07/2026 (Southeast, eCommerce) xuất hiện hai lần với cùng khóa; bản tin phải bắt bằng kiểm tra dòng trùng.
- Không có khuyến mãi nào chồng lên cửa sổ nạp hàng cuối quý (I05, I15) cùng vùng và SKU.

### 2.6 Vấn đề dữ liệu Q1 đến Q5

Cài ở bước ghi file. Có trong answer key với `true_driver` = `data_quality`.

| Mã | Mô tả | Bản tin phải làm | Trạng thái |
|---|---|---|---|
| Q1 | NPP-HCMC-01 thiếu dữ liệu ngày 14 và 15/11/2026 | Báo "thiếu dữ liệu NPP", không báo "vùng giảm" | Đang mở |
| Q2 | Một NPP ghi mã SKU lạ thay cho RTD-180 trong 3 tuần | Bản tin nêu mã lạ. Tuần nào có ít nhất một ngày mang mã lạ thì vùng và kênh đó (mọi SKU, mọi NPP) "chưa đánh giá được" trong tuần ấy và không dùng làm lịch sử, nên không báo giảm giả của RTD-180 (đổi 18/11). Giới hạn: loại cả vùng và kênh vì chưa có bảng ánh xạ mã lạ sang SKU. Ask không đổi: dòng mã lạ vẫn ở lại trong tổng | Đã đóng |
| Q3 | Một NPP ghi sản lượng theo thùng (chia 24) trong 2 tuần, doanh thu giữ nguyên. `dim_product` có `units_per_case` = 24 | Chặn giá mỗi đơn vị nhảy gấp 24 | Đã đóng |
| Q4 | Trong 3 tuần, NPP thứ hai báo thêm điểm bán, làm tổng điểm bán hoạt động của vùng vượt tổng điểm bán | Phát hiện ở mức vùng | Đã đóng |
| Q5 | Trong 4 tuần, một NPP chỉ gửi dòng Chủ nhật cộng cả tuần | Không đọc ngày thiếu thành sụt giảm | Đã đóng |

Q2 đến Q5 nằm trong năm 2026.

Ngày cuối (15/11/2026) có 4 vấn đề mở: I16, I17, I18, Q1.

## 3. Bản tin sáng (Watch)

### 3.1 Mức nền

Mức nền tính theo tuần, từ ba nguồn:

1. Cùng tuần năm trước. Tuần Tết căn theo lịch âm.
2. Trung bình 4 tuần gần nhất.
3. Mùa vụ: Tết, tựu trường, khuyến mãi.

Cổng tin cậy: gửi cảnh báo khi ít nhất 2 trên 3 mức nền đồng ý (λ = 2, theo ADR 0002).

### 3.2 Kỳ so sánh

So tuần trọn vẹn gần nhất. Với demo ngày 16/11, đó là tuần 09 đến 15/11/2026. Tuần này chứa I16, I17, I18.

### 3.3 Tách nguyên nhân

Tách thành 3 nhân tố, theo log:

> số điểm bán đang mua × sản lượng mỗi điểm bán × giá thuần

Sau đó đào theo vùng, kênh, SKU, NPP.

### 3.4 Gom thành sự cố

Gom các cảnh báo cùng (vùng, kênh, chỉ số, hướng, tuần bắt đầu) thành một sự cố, trước khi xếp hạng; khóa gom không có nguyên nhân (đổi 17/11). Ví dụ: I17 chạm 3 SKU là một sự cố. Nguyên nhân tính một lần ở cấp nhóm, trên số cộng của các SKU trong nhóm; nếu chưa rõ thì in "Nguyên nhân chưa đủ chắc để kết luận" kèm tỷ trọng từng nhân tố (số điểm bán có mua, sản lượng mỗi điểm bán, giá thuần, theo phần trăm), vẫn không in việc gợi ý (đổi 18/11); nếu thiếu tuần nền thì in "Nguyên nhân chưa đủ chắc để kết luận." không kèm tỷ trọng vì chưa tính được, và không in việc gợi ý (đổi 17/11). Các dòng "Đã ghi nhận, không cảnh báo" (khớp khuyến mãi) gom theo (vùng, kênh, chỉ số, hướng).

### 3.5 Xếp hạng

- Tiền đang nằm trong rủi ro = |thực tế − mức nền| của một tuần, cộng qua các SKU của sự cố; không nhân với số ngày đã mở (đổi 18/11). Đơn vị VND.
- Bản tin hiện tối đa 3 sự cố.

### 3.6 Trạng thái sự cố

- Tính từ dữ liệu, không lưu giữa các lần chạy.
- Lùi từng tuần đến khi hết lệch để ra "tuần bắt đầu". Bản tin ghi "đang mở từ tuần X".
- Lưu trạng thái thật để dành cho pilot.

### 3.7 Lỗi dữ liệu

- Kiểm tra theo từng NPP.
- Nguồn lỗi bị loại riêng và báo thành một dòng.
- Nguồn sạch vẫn chạy tiếp. Cách này thay cho việc dừng cả lần chạy.

### 3.8 Lời cảnh báo

- Là đoạn mẫu điền số, không dùng LLM.
- Bản tin ra tiếng Việt hoặc tiếng Anh (đổi 18/11): chọn bằng tham số `lang` của `build_brief`; không truyền thì lấy `[language] default` trong `config/demo.toml` (cùng nguồn với Ask), thiếu thì `vi`; giá trị khác `vi`/`en` thì báo lỗi. Con số giống hệt nhau ở hai ngôn ngữ, chỉ chữ khác. Ngôn ngữ ghi trong `Brief.lang` và `params.lang` của bản ghi `B-`.
- Ví dụ: "Doanh số {phạm vi} tuần {tuần} giảm {x}% so với mức nền, chủ yếu do {nhân tố}. Việc gợi ý: {việc}."
- Việc gợi ý tra từ bảng nguyên nhân → việc.
- Khi nguyên nhân chưa rõ: "Doanh số {phạm vi} tuần {tuần} giảm {x}% so với mức nền, đang mở từ tuần {tuần bắt đầu}. Nguyên nhân chưa đủ chắc để kết luận (số điểm bán có mua {a}%, sản lượng mỗi điểm bán {b}%, giá thuần {c}%)." Không có việc gợi ý (đổi 18/11).
- Bản tiếng Anh (`lang="en"`), nguyên văn từ code:
  - Có nguyên nhân rõ: "Sales value {phạm vi} ({SKU}), week {tuần}, fell {x}% vs baseline, mainly because outlet purchases fell, open since the week of {tuần bắt đầu}. Suggested action: Check stock and delivery at the channel's focal point (send to Regional RSM/ASM)."
  - Chưa rõ: "Sales value {phạm vi} ({SKU}), week {tuần}, fell {x}% vs baseline, open since the week of {tuần bắt đầu}. The cause is not clear enough to conclude (outlet purchases {a}%, rate of sale {b}%, average net price {c}%)."
  - Dòng đầu, nguồn và tín hiệu yếu: "Morning brief 16 Nov 2026 — week 9 Nov–15 Nov 2026", "Source: Sales value through 15 Nov", "Weak signals not alerted: 74, log IDs W-…, W-…, W-… … see log".
  - Việc gợi ý (bảng ở `tu-dien-chi-so.md` mục 4) nằm trong `app/watch/cause.py` (`_actions`); số kiểu Anh (1,066.5), ngày "9 Nov".

### 3.9 Cách chạy

Demo chạy tay cho một ngày cố định.

## 4. Ngoài phạm vi và để sau

- Ask.
- Giọng nói.
- Mức cửa hàng.
- Knowledge graph.
- XYZ/WAPE (để sau khi `gate.py` chạy).
- Lưu trạng thái sự cố.
- Hai nguyên nhân chồng nhau.
- Tồn kho quá mức.

## 5. Việc còn mở

- Tên kênh chuẩn. Tài liệu này dùng TT/MT/eCommerce/OOH.
- D7: định dạng file vấn đề.
- Các tài liệu cũ còn ghi "19 vấn đề". Cần cập nhật.
- Luồng dữ liệu thật của Nestlé. Cần hỏi Nestlé.
