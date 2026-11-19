# Kế hoạch demo Watch (bản tin sáng và chi tiết cảnh báo)

- Ngày: 19/11/2026
- Người phụ trách: Đức Anh
- Dữ liệu: **dữ liệu tổng hợp (synthetic)**, không có dữ liệu khách hàng thật. Mọi số dưới đây lấy từ kết quả chạy thật của `build_brief` và `issue_file` ngày 19/11/2026, không từ mô hình ngôn ngữ.

Mục đích: chọn 3 ngày chạy để demo hai màn hình của Watch (wireframe 01 bản tin sáng, 02 chi tiết cảnh báo) và ghi rõ từng thành phần của wireframe đã có hay chưa có trong issue file. Ba ngày được chọn vì mỗi ngày cho thấy một trạng thái khác nhau của màn 02: thẻ đầy đủ, thác nước một NPP chiếm gần hết, và nguyên nhân chưa đủ chắc.

## Tóm tắt

| Ngày chạy | Màn hình | Cho thấy gì | Cảnh báo để mở |
|---|---|---|---|
| 16/11/2026 | 01 bản tin sáng | 3 cảnh báo, dòng dữ liệu đã loại NPP-HCMC-01, các dòng khuyến mãi ghi nhận, 74 tín hiệu chưa đủ chắc | Hanoi MT (PWD-BAG285): 3/3 mức nền, nguyên nhân rõ (điểm bán có mua), có việc nên làm |
| 28/09/2026 | 02 thẻ đầy đủ | North TT (4 SKU RTD): 3/3 mức nền, nguyên nhân rõ, có việc nên làm, thác nước có NPP đứng đầu và "NPP khác" | Cảnh báo 1, North TT |
| 30/03/2026 | 02 thác nước "một NPP chiếm gần hết" | North TT (PWD-SACH22): NPP-North-01 gánh gần hết mức giảm, nguyên nhân chưa đủ chắc (trạng thái trung thực, không có việc nên làm) | Cảnh báo 1, North TT |

## 1. Ngày 16/11/2026 (màn 01)

Bản tin như engine tạo ra:

> Bản tin sáng 16/11/2026 — tuần 09/11–15/11/2026. Nguồn: Doanh số đến 15/11.
> Số liệu đã loại NPP-HCMC-01 (TP.HCM, Kênh truyền thống) do thiếu dữ liệu bán ra ngày 14–15/11/2026.
> 1. Doanh số Southeast TT (3 SKU) tuần 09/11–15/11 giảm 68,8% so với mức nền, đang mở từ tuần 02/11. Nguyên nhân chưa đủ chắc để kết luận (...).
> 2. Doanh số HCMC MT (RTD-CAN240) ... tăng 45,6% so với mức nền ... Nguyên nhân chưa đủ chắc để kết luận (...).
> 3. Doanh số Hanoi MT (PWD-BAG285) tuần 09/11–15/11 giảm 47,0% so với mức nền, chủ yếu do số điểm bán có mua giảm, đang mở từ tuần 05/10. Việc gợi ý: Kiểm tra tồn kho và giao hàng tại đầu mối kênh (gửi RSM/ASM vùng).
> 74 tín hiệu chưa đủ chắc ... Đã ghi nhận, không cảnh báo (khớp khuyến mãi): HCMC, Hanoi, Mekong eCommerce, doanh số tăng 21,8% / 25,9% / 25,5%.

Dòng dữ liệu thứ hai trong bản tin: NPP-HCMC-01 thiếu dữ liệu nhập hàng ngày 14–15/11/2026; ngoài ra 11 lỗi dữ liệu cũ hơn đã được loại.

Khớp đáp án (`data/answer_key/incidents.csv`): cảnh báo 1 = I17 (hết hàng NPP-Southeast-01, `distribution`), 2 = I18 (giảm giá ngoài kế hoạch, `price`), 3 = I16 (mất niêm yết Hanoi MT, `distribution`). Cả ba đều đang mở ở cuối dữ liệu.

Cảnh báo để mở: Hanoi MT, id `W-20261119-0003` (alerts[2]).

| Thành phần wireframe | Đường dẫn trong issue file | Giá trị thật | Trạng thái |
|---|---|---|---|
| Thẻ cảnh báo | `alerts[2].scope`, `deviation_pct`, `baselines`, `cause`, `action` | Hanoi MT, PWD-BAG285; -47,0%; 3/3 (`yoy`, `l4w`, `seasonal`); "chủ yếu do số điểm bán có mua giảm" (`cause_split.main` = `outlets`, `clear` = true); việc: "Kiểm tra tồn kho và giao hàng tại đầu mối kênh", gửi RSM/ASM vùng | có |
| ① xu hướng 12 tuần | `alerts[2].charts.trend` | 2026-W35 đến 2026-W46; thực tế 3,41 tỷ đến 1,65 tỷ; mức nền 3,23 tỷ đến 3,12 tỷ | có |
| ② bảng 3 mức nền | `alerts[2].baseline_items` | Cùng kỳ năm trước 3,06 tỷ (-46,1%); 4 tuần gần nhất 3,40 tỷ (-51,5%); Mùa vụ 2,88 tỷ (-42,6%); cả 3 đồng ý | có |
| ③ thác nước | `alerts[2].charts.breakdown` | Mức nền 4 tuần 3,40 tỷ, PWD-BAG285 -1,75 tỷ, Thực tế 1,65 tỷ (chỉ một bước, không có "khác" vì chỉ có một SKU) | có |
| ④ số gốc + CSV | không có (`evidence`) | | chưa có |
| ⑤ việc nên làm | `alerts[2].action` | như trên | có |
| Dòng tín hiệu yếu | `weak_signals`, `weak_signal_ids` | 74 | có |
| Ngày nguồn | `sources[]` | `sales_daily` đến 2026-11-15, `stale` = false | có |

## 2. Ngày 28/09/2026 (màn 02, thẻ đầy đủ)

Cảnh báo 1 như engine tạo ra:

> Doanh số North TT (4 SKU) tuần 21/09–27/09 giảm 19,2% so với mức nền, chủ yếu do sản lượng mỗi điểm bán giảm, đang mở từ tuần 07/09. Việc gợi ý: Kiểm tra khuyến mãi đối thủ, giá bán tại điểm bán (gửi ASM, brand team).

Bản tin ngày này có 3 cảnh báo, 63 tín hiệu chưa đủ chắc, 13 lỗi dữ liệu cũ đã loại và 13 dòng khuyến mãi ghi nhận (MT, Mekong TT). Khớp đáp án: cảnh báo 1 và 3 (Hanoi TT, 2 SKU, giảm 17,7%) khớp I14 (khuyến mãi back-to-school của đối thủ B, `rate_of_sale`); cảnh báo 2 (Hanoi OOH, RTD-180, tăng 81,1%) không khớp dòng nào, tức là cảnh báo giả.

| Thành phần wireframe | Đường dẫn trong issue file | Giá trị thật | Trạng thái |
|---|---|---|---|
| Thẻ cảnh báo | `alerts[0]` | North TT, 4 SKU (RTD-110, RTD-180, RTD-180LS, RTD-CAN240); -19,2%; 3/3; "chủ yếu do sản lượng mỗi điểm bán giảm" (`main` = `per_outlet`, `clear` = true); việc: "Kiểm tra khuyến mãi đối thủ, giá bán tại điểm bán", gửi ASM, brand team | có |
| ① xu hướng 12 tuần | `charts.trend` | 2026-W28 đến 2026-W39; thực tế 14,41 tỷ đến 13,11 tỷ; mức nền 13,75 tỷ đến 16,23 tỷ | có |
| ② bảng 3 mức nền | `baseline_items` | Cùng kỳ 15,61 tỷ (-16,0%); 4 tuần 16,50 tỷ (-20,6%); Mùa vụ 16,57 tỷ (-20,9%) | có |
| ③ thác nước | `charts.breakdown` | Mức nền 4 tuần 15,54 tỷ; NPP-North-01 -1,38 tỷ; NPP khác -1,05 tỷ; Thực tế 13,11 tỷ | có |
| ④ số gốc + CSV | không có (`evidence`) | | chưa có |
| ⑤ việc nên làm | `action` | như trên | có |
| Dòng tín hiệu yếu | `weak_signals` | 63 | có |
| Ngày nguồn | `sources[]` | `sales_daily` đến 2026-11-15 (cuối dữ liệu, không phải ngày chạy) | có |

## 3. Ngày 30/03/2026 (màn 02, một NPP chiếm gần hết)

Cảnh báo 1 như engine tạo ra:

> Doanh số North TT (PWD-SACH22) tuần 23/03–29/03 giảm 42,8% so với mức nền, đang mở từ tuần 23/03. Nguyên nhân chưa đủ chắc để kết luận (số điểm bán có mua 82,9%, sản lượng mỗi điểm bán 21,0%, giá thuần -3,9%).

Khớp đáp án: I08 (hết hàng NPP-North-01, SKU bột gói PWD-SACH22, 23/03 đến 31/03, `true_driver` = `distribution`). Thác nước đúng hướng (NPP-North-01 gánh gần hết), nhưng tách nguyên nhân không đủ chắc (`main` = null), nên không có việc nên làm. Đây là điểm cần kể thật khi demo. Bản tin ngày này còn 2 cảnh báo không khớp dòng đáp án nào (Mekong TT tăng 14,8%, Central TT tăng 15,2%), 36 tín hiệu chưa đủ chắc, 6 dòng khuyến mãi MT ghi nhận.

| Thành phần wireframe | Đường dẫn trong issue file | Giá trị thật | Trạng thái |
|---|---|---|---|
| Thẻ cảnh báo | `alerts[0]` | North TT, PWD-SACH22; -42,8%; 3/3; `cause_split.main` = null, `clear` = false (outlets 82,9%, per_outlet 21,0%, price -3,9%); `action` = null | có (không có việc nên làm) |
| ① xu hướng 12 tuần | `charts.trend` | 2026-W02 đến 2026-W13; thực tế 4,93 tỷ đến 2,49 tỷ; mức nền 4,60 tỷ đến 4,36 tỷ | có |
| ② bảng 3 mức nền | `baseline_items` | Cùng kỳ 3,98 tỷ (-37,4%); 4 tuần 4,95 tỷ (-49,6%); Mùa vụ 4,15 tỷ (-40,0%) | có |
| ③ thác nước | `charts.breakdown` | Mức nền 4 tuần 4,95 tỷ; NPP-North-01 -2,31 tỷ; NPP khác -0,14 tỷ; Thực tế 2,49 tỷ | có |
| ④ số gốc + CSV | không có (`evidence`) | | chưa có |
| ⑤ việc nên làm | `action` | null | chưa có |
| Dòng tín hiệu yếu | `weak_signals` | 36 | có |
| Ngày nguồn | `sources[]` | `sales_daily` đến 2026-11-15 | có |

## Cách tạo ra hôm nay (chưa có API)

Chạy từ gốc repo, `PYTHONUTF8=1`, ghi vào thư mục tạm (không ghi vào `logs/` hay `data/processed`):

```python
import tempfile
from datetime import date
from pathlib import Path
from app.share.settings import config
from app.share.store import Store
from app.watch.brief import build_brief
from app.watch.issues import write_issue_file

with tempfile.TemporaryDirectory() as tmp:
    brief = build_brief(Store(), date(2026, 9, 28), config()["watch"], log_dir=Path(tmp), lang="vi")
    print(write_issue_file(brief, Path(tmp)))  # <tmp>/2026-09-28.json
```

Khi có API: `GET /api/v1/brief?date=YYYY-MM-DD` cho màn 01 và `GET /api/v1/alerts/{id}` cho màn 02. Xem [docs/api-docs/api-contract.md](../api-docs/api-contract.md) và [ADR 0010](../adr/0010-dashboard-contract.md).

## Lưu ý khi demo

- Id cảnh báo mang ngày giờ máy lúc chạy (ví dụ `W-20261119-0001`), không phải ngày chạy; ba ngày đều có id `W-20261119-0001` đến `-0003`, nên mỗi ngày phải tạo trong thư mục nhật ký riêng.
- Thác nước bắt đầu từ mức nền 4 tuần, không phải mức nền của thẻ (ADR 0010 mục C): con số đầu thác nước khác `baseline` của thẻ.
- Các tuần khác có cảnh báo giả: ngày 28/09 và 30/03 đều có cảnh báo không khớp đáp án. Xem bảng chấm điểm `tests/eval/results/watch_scorecard_2026-11-19.md`.
- Chưa có màn hình và chưa có API; chỉ có issue file.
- ④ số gốc và tải CSV chưa xây (`evidence` không có trong issue file).
- Nguyên nhân thường là "chưa đủ chắc" (trong 3 ngày này: 4 trên 9 cảnh báo có nguyên nhân rõ), cần kể thật.
- Dữ liệu tổng hợp; ngày nguồn luôn là 15/11/2026 dù ngày chạy là ngày cũ.

## Nguồn

- [ADR 0009](../adr/0009-issue-file-format.md): định dạng issue file.
- [ADR 0010](../adr/0010-dashboard-contract.md): hợp đồng dashboard.
- [docs/api-docs/api-contract.md](../api-docs/api-contract.md): API.
- [scripts/dac-ta-ban-tin-sang.md](../../scripts/dac-ta-ban-tin-sang.md): dữ liệu và bản tin sáng.
