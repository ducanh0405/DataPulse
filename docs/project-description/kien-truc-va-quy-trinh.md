# Kiến trúc hệ thống và quy trình

Cập nhật 14/11/2026. Ba sơ đồ dưới đây không gắn với công nghệ cụ thể: phần xử lý viết bằng Python, còn giao diện chưa chọn công nghệ. Sơ đồ vẽ bằng Mermaid, hiển thị trực tiếp trên GitHub. Thiết kế chi tiết nằm ở [datapulse.md](datapulse.md) và [demo-tro-ly-giong-noi.md](demo-tro-ly-giong-noi.md).

## 1. Kiến trúc hệ thống

```mermaid
flowchart TD
    subgraph IN["Dữ liệu vào"]
        S["Doanh số<br/>hằng ngày"]
        D["Độ phủ<br/>hằng tuần"]
        B["Sức khỏe thương hiệu<br/>hằng tháng"]
        C["Lịch Tết, khuyến mãi<br/>và tài liệu công ty"]
    end
    subgraph CORE["Lõi dùng chung"]
        Q["Kiểm tra chất lượng<br/>nguồn lỗi bị loại và báo"]
        M["Từ điển chỉ số"]
        BL["Ba mức nền"]
        CS["Phân rã nguyên nhân<br/>theo vùng, kênh, SKU"]
    end
    W["Watch mode<br/>chạy mỗi sáng"]
    A["Ask mode<br/>giọng nói hoặc chữ"]
    G{{"Cổng tin cậy<br/>chỉ nói khi đủ chắc"}}
    O1["Bản tin sáng<br/>tối đa 3 cảnh báo"]
    O2["Câu trả lời<br/>chữ, biểu đồ, nguồn, giọng nói"]
    L[("Nhật ký kiểm toán<br/>mọi cảnh báo và câu trả lời")]

    IN --> CORE
    CORE --> W
    CORE --> A
    W --> G
    A --> G
    G --> O1
    G --> O2
    O1 --> L
    O2 --> L
```

Nguyên tắc: hàm đã kiểm thử tính số, lời văn là mẫu câu trong code; mô hình chỉ điền form ở bước hiểu câu hỏi của Ask. Dữ liệu lỗi không bao giờ thành cảnh báo.

## 2. Watch mode: chạy mỗi sáng

```mermaid
flowchart LR
    A["Nạp dữ liệu mới"] --> B{"Kiểm tra<br/>chất lượng"}
    B -- "lỗi" --> X["Loại nguồn lỗi<br/>báo thành một dòng"]
    X --> C
    B -- "đạt" --> C["So với 3 mức nền<br/>cùng kỳ, 4 tuần, mùa vụ"]
    C --> D{"Ít nhất 2 trong 3<br/>mức nền đồng ý?"}
    D -- "không" --> N["Không cảnh báo"]
    D -- "có" --> E["Giải thích nguyên nhân<br/>theo vùng, kênh, SKU"]
    E --> F{"Qua cổng<br/>tin cậy?"}
    F -- "không" --> Y["Im lặng<br/>chỉ ghi nhật ký"]
    F -- "có" --> G["Bản tin sáng<br/>tối đa 3 cảnh báo"]
    G --> H[("Nhật ký")]
    Y --> H
```

Cổng tin cậy cho qua khi xác suất đúng từ λ/(1+λ) trở lên. Với λ = 2, ngưỡng là 2/3, tức ít nhất 2 trong 3 mức nền đồng ý.

## 3. Ask mode: hỏi bằng giọng nói hoặc chữ

```mermaid
flowchart LR
    Q["Câu hỏi<br/>giọng nói hoặc chữ"] --> S["Chuyển giọng nói<br/>thành chữ"]
    S --> U["Hiểu câu hỏi<br/>mô hình điền form, mã kiểm lại"]
    U --> V{"Trong phạm vi<br/>và hợp lệ?"}
    V -- "không" --> R1["Từ chối<br/>nói rõ lý do"]
    V -- "có" --> T["Chạy hàm tính<br/>code tính số"]
    T --> G{"Qua cổng<br/>tin cậy?"}
    G -- "không" --> R2["Từ chối<br/>bằng chứng yếu"]
    G -- "có" --> A["Trả lời<br/>chữ, biểu đồ, giọng nói"]
    A --> L[("Nhật ký")]
    R1 --> L
    R2 --> L
```

Mô hình chỉ được gọi ở bước hiểu câu hỏi: điền một form có trường cố định (`app/ask/understand.py`, `app/share/llm.py`), không gọi công cụ, không viết SQL, không tính số, không viết câu trả lời. Câu trả lời là mẫu câu trong code với số từ `query_metric`; tài liệu công ty tìm bằng BM25, không qua mô hình. Khi mô hình lỗi thì Ask từ chối với `service_unavailable`. `explain_change` (nối vào Ask) và `make_report` là dự kiến.

## 4. Các tầng và quy tắc phụ thuộc

Tầng trên chỉ gọi tầng dưới, không gọi ngược.

| Tầng | File | Việc |
|---|---|---|
| Giao diện | `dashboard/` | Hiển thị, không tính toán |
| API | `api.py`, `schemas.py` | Nhận yêu cầu, trả JSON theo hợp đồng |
| Điều phối | `ask/assistant.py`, `watch/brief.py` | Ghép các bước. Chỉ Ask gọi mô hình (bước hiểu câu hỏi); `watch/brief.py` không gọi mô hình |
| Cửa ra | `gate.py` | Quyết định nói hay im lặng, ghi nhật ký |
| Tính toán | `tools.py`, `charts.py` | Mọi con số và mô tả biểu đồ |
| Dữ liệu và cấu hình | `store.py`, `settings.py` | Nơi duy nhất chạm vào DuckDB và đọc cấu hình |

Hợp đồng API nằm ở [api-contract.md](../api-docs/api-contract.md).

## 5. Đổi gì thì sửa ở đâu

Thiết kế nhắm tới việc mỗi thay đổi chỉ chạm một chỗ.

| Muốn đổi | Sửa ở đâu |
|---|---|
| Mô hình ngôn ngữ, ví dụ Gemini sang Azure OpenAI | `llm.py` và `config/` |
| Dịch vụ giọng nói | `speech.py` và `config/` |
| Nguồn dữ liệu | `store.py` |
| Ngưỡng, λ, ngày chạy | `config/demo.toml` |
| Thêm chỉ số | `metrics.yaml` |
| Giao diện | `dashboard/` |
| Thêm trường hoặc điểm gọi API | `schemas.py` và `api.py`, chỉ thêm, không sửa nghĩa cũ |

Lý do và cách quay lại của từng quyết định nằm ở [docs/adr/](../adr/README.md).

## 6. Chưa có trong sơ đồ

- Dịch vụ ngoài có thể thay (mô hình ngôn ngữ, giọng nói): là `llm.py` và `speech.py`, mô tả ở [app/README.md](../../app/README.md).
- Phân quyền theo nhóm và gửi qua Teams: thuộc giai đoạn pilot.
- Giao diện: đề xuất web thuần cho bản demo, chờ duyệt (ADR 0005). Wireframe nằm ở `dashboard/wireframes/`.
