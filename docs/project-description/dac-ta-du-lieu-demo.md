# Đặc tả dữ liệu demo

> Đã cũ từ 15/11/2026. Tài liệu này mô tả bộ dữ liệu cũ A1–A6 (5 vùng, kênh GT/MT/eCom, 11/11/2024 đến 10/11/2026); bộ đó không còn file nào trên đĩa. Dữ liệu hiện hành chạy từ 01/01/2024 đến Chủ nhật 15/11/2026, có 18 sự cố kinh doanh và 5 vấn đề dữ liệu Q1–Q5. Xem [scripts/dac-ta-ban-tin-sang.md](../../scripts/dac-ta-ban-tin-sang.md) mục 2 và [data/README.md](../../data/README.md).

Cập nhật 12/11/2026. Toàn bộ dữ liệu demo là **dữ liệu tự tạo**, không phải số liệu thật của Nestlé hay của thị trường. Tên SKU, NPP và mọi con số chỉ để minh họa. Định nghĩa chỉ số theo [tu-dien-chi-so.md](tu-dien-chi-so.md).

## 1. Khung chung

| Mục | Giá trị |
|---|---|
| Khoảng thời gian | 11/11/2024 đến 10/11/2026 (2 năm, theo ngày) |
| Ngày chạy demo | Giả lập sáng 11/11/2026, dữ liệu mới nhất là ngày 10/11/2026 |
| Tết | 29/01/2025 và 17/02/2026 (mùng 1 Tết) |
| Mùa tựu trường | 15/08 đến 15/09 mỗi năm |
| Hạt giống ngẫu nhiên | Cố định (ví dụ 42), chạy lại ra đúng dữ liệu cũ |
| Định dạng | CSV UTF-8, dấu phẩy, ngày dạng `YYYY-MM-DD`, tiền là VND số nguyên |

Tên tỉnh dùng tên sau sáp nhập tỉnh từ 01/07/2025 cho cả hai năm, để không phải xử lý đổi tên giữa chừng. Dữ liệu thật của Nestlé có thể có vấn đề này; ghi lại như một câu hỏi.

## 2. Danh mục

### Vùng và tỉnh

| Vùng | Tỉnh |
|---|---|
| Miền Bắc | Hà Nội, Hải Phòng, Bắc Ninh |
| Miền Trung | Nghệ An, Đà Nẵng, Khánh Hòa |
| TP.HCM | TP.HCM |
| Đông Nam Bộ | Đồng Nai, Tây Ninh |
| Miền Tây | Cần Thơ, An Giang, Đồng Tháp |

### Kênh

| Kênh | Tỷ trọng doanh số giả lập | Ghi chú |
|---|---|---|
| GT | khoảng 70% | Bán qua NPP, có số điểm bán |
| MT | khoảng 22% | Bán trực tiếp cho chuỗi |
| eCom | khoảng 8% | Bán trên sàn |

### SKU (tên minh họa)

| Mã | Tên | Nhóm |
|---|---|---|
| UHT180-4 | Milo hộp 180ml lốc 4 | Sữa nước |
| UHT110-4 | Milo hộp 110ml lốc 4 | Sữa nước |
| UHT180-48 | Milo thùng 48 hộp 180ml | Sữa nước |
| POW400 | Milo bột hũ 400g | Bột |
| POW1K | Milo bột túi 1kg | Bột |
| 3IN1-15 | Milo 3in1 hộp 15 gói | Bột pha sẵn |

### NPP

Mỗi tỉnh 1 NPP, riêng TP.HCM và Hà Nội 2 NPP. Mã dạng `NPP-<tỉnh>-<số>`, ví dụ `NPP-CT-01`. Mỗi NPP có tổng số điểm bán trong phạm vi (universe), ví dụ TP.HCM khoảng 20.000, tỉnh nhỏ khoảng 3.000–6.000.

## 3. Các file

| File | Cột | Số dòng ước tính |
|---|---|---|
| `regions.csv` | region, province, province_code | 12 |
| `skus.csv` | sku, sku_name, group, pack_size | 6 |
| `distributors.csv` | distributor_id, province, universe_outlets | 14 |
| `calendar.csv` | date, week_start, tet_offset_days, is_tet_period, is_back_to_school | 730 |
| `promotions.csv` | promo_id, name, start_date, end_date, region, channel, sku, mechanic, expected_uplift_pct | 15–25 |
| `distribution_weekly.csv` | week_start, region, province, distributor_id, sku, active_outlets, universe_outlets | khoảng 9.000 (104 tuần × 14 NPP × 6 SKU) |
| `sales_daily.csv` | date, region, province, channel, distributor_id (chỉ GT), sku, value_vnd, volume_units | khoảng 170.000 (730 ngày × 228 tổ hợp) |
| `penetration_monthly.csv` | month, region, area_type (thành thị/nông thôn), penetration_pct_52w, frequency, units_per_trip | khoảng 240 |
| `share_monthly.csv` | month, region, channel, brand (Milo, Đối thủ A, Đối thủ B, Khác), value_share_pct | khoảng 1.400 |
| `anomalies_truth.csv` | id, metric, scope, start_date, end_date, cause, should_flag, expected_action | 6 |

Quy tắc nhất quán:

- Doanh số GT = số điểm bán có mua hàng × sản lượng mỗi điểm bán × giá thuần. Sinh độ phủ trước, rồi sinh doanh số từ đó, để phân rã ở F4 có ý nghĩa.
- Thị phần mỗi tháng, mỗi vùng, mỗi kênh cộng lại bằng 100%.
- Lịch khuyến mãi trong `promotions.csv` và tài liệu `kb/lich-khuyen-mai-2026.md` sinh từ cùng một nguồn, không được lệch nhau.

## 4. Cách sinh số

Doanh số một ngày = mức gốc (tỉnh, kênh, SKU) × xu hướng × mùa vụ × thứ trong tuần × khuyến mãi × bất thường × nhiễu.

| Thành phần | Giả lập |
|---|---|
| Xu hướng | Tăng nhẹ khoảng 3% một năm |
| Tết | Tăng dần 3 tuần trước Tết (đỉnh khoảng +40%), tuần Tết giảm mạnh (khoảng −60%), hồi lại sau 2 tuần |
| Tựu trường | Khoảng +15% |
| Thứ trong tuần | Cuối tuần MT cao hơn, GT gần như đều |
| Khuyến mãi | Theo `expected_uplift_pct` trong lịch |
| Nhiễu | Ngẫu nhiên khoảng ±8% |

## 5. Bất thường cài sẵn

Ghi trong `anomalies_truth.csv` để chấm F3 và F4.

| Mã | Chuyện gì xảy ra | Chỉ số | Phạm vi và thời gian | Hệ thống phải |
|---|---|---|---|---|
| A1 | NPP hết hàng | Độ phủ −35%, kéo doanh số giảm | Cần Thơ, `NPP-CT-01`, UHT180-4, GT; từ 20/10/2026, 3 tuần | Gắn cờ; chỉ ra số điểm bán giảm ở NPP này; gợi ý RSM kiểm tra tồn kho NPP |
| A2 | Đối thủ khuyến mãi | Sản lượng mỗi điểm bán −18%, giá thuần và số điểm bán gần như giữ nguyên; thị phần tháng 10 giảm khoảng 2 điểm | TP.HCM, MT, các SKU sữa nước; từ 27/10/2026, 2 tuần | Gắn cờ; chỉ ra sức bán giảm chứ không phải mất điểm bán; gợi ý kiểm tra khuyến mãi đối thủ |
| A3 | Ngày sale 10.10 | Doanh số eCom +60% | Hà Nội, eCom; 09–11/10/2026; có trong lịch khuyến mãi | **Không** gắn cờ; ghi là đúng kỳ vọng |
| A4 | Tết lệch ngày giữa hai năm | Tuần cùng số năm trước không phải tuần Tết | Toàn quốc; tháng 1–2/2026 | **Không** gắn cờ khi so YoY |
| A5 | Tỷ lệ hộ mua giảm chậm | Penetration −3 điểm trong 3 tháng | Miền Bắc, nông thôn; tháng 8–10/2026 | Gắn cờ; nói rõ dữ liệu không đủ để chỉ ra nguyên nhân |
| A6 | File lỗi | Một ngày bị trùng, một dòng doanh số âm | File riêng `data/raw/broken/sales_daily_broken.csv` | F1 loại nguồn lỗi và báo đúng lỗi |

## 6. Tài liệu công ty giả lập (`kb/`)

Mỗi file có dòng đầu "TÀI LIỆU GIẢ LẬP CHO DEMO".

| File | Nội dung |
|---|---|
| `ke-hoach-thuong-hieu-milo-2026.md` | Mục tiêu năm, vùng ưu tiên, ngân sách theo quý (đều giả lập) |
| `lich-khuyen-mai-2026.md` | Danh sách chương trình, khớp `promotions.csv` |
| `danh-muc-vung-npp.md` | Vùng, tỉnh, NPP, người phụ trách (tên giả) |
| `dinh-nghia-chi-so.md` | Bản ngắn của [tu-dien-chi-so.md](tu-dien-chi-so.md) |

## 7. Kiểm tra dữ liệu sau khi sinh

- Số dòng mỗi file nằm trong khoảng ước tính.
- Không thiếu ngày, không trùng khóa (trừ file lỗi A6).
- Thị phần cộng bằng 100%.
- Tính tay bằng SQL: doanh số Cần Thơ GT UHT180-4 ba tuần từ 20/10/2026 thấp hơn rõ so với 4 tuần trước.
- Vẽ nhanh doanh số toàn quốc theo tuần: thấy hai đỉnh Tết đúng ngày âm lịch và đợt tựu trường.
