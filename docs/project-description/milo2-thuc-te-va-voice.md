# MILO-2 ngoài đời thực: bài toán ở Việt Nam và chỗ đứng của voice AI

Cập nhật 12/11/2026. Tài liệu này bổ sung cho [datapulse.md](datapulse.md): đặt đề MILO-2 vào bối cảnh kinh doanh thật ở Việt Nam, liệt kê các đề liên quan trong cùng chương trình, và đề xuất cách thêm giọng nói (voice AI) mà không phá thiết kế hiện có.

Các con số bên dưới đều ghi nguồn và năm. Chỗ nào là suy luận của mình thì ghi rõ là giả thuyết.

## 1. Các đề liên quan trên BeyondPilot

Chương trình Nestlé Vietnam AI Reinvention có 28 đề, hạn nộp chung 22/11/2026. Sắp theo kiểu liên quan, không theo tên:

| Kiểu liên quan | Đề | Liên quan thế nào |
|---|---|---|
| Cùng nỗi đau: tự gom số liệu, chờ báo cáo | CMS-1 Media Intelligence Hub | Chờ và tự gộp báo cáo của agency. Có thể mở rộng sang sau 22/11 (từ điển chỉ số cho media), chưa nằm trong phạm vi hiện tại. |
| | FOOD-1 Insight-to-Action Copilot | Mất thời gian lấy dữ liệu cho mỗi dự án nghiên cứu. |
| | BUC-2.2 Consumer Intelligence Hub | Ra quyết định nhanh hơn, dựa trên bằng chứng người tiêu dùng; gần với chỉ số penetration. |
| Nuôi chỉ số của MILO-2 | SC-3 DSA Predictive Analytics | Dự báo nhà phân phối hết hàng (DSA) trước khi xảy ra, chẩn đoán nguyên nhân, gửi việc cần làm cho RSM qua email hoặc Teams. NPP hết hàng chính là một nguyên nhân làm độ phủ của Milo tụt. |
| | SALES-2 Market Move Radar | Giá kệ và khuyến mãi trên kênh truyền thống, hiện đại và thương mại điện tử, làm mới hằng ngày. Người dùng gồm Branch Sales và CDT. Giải thích được biến động doanh số và thị phần. |
| Giải thích biến động thị phần | NH-2 AI Competitor Radar | Bản tin tuần về đối thủ: ra mắt, giá, khuyến mãi, truyền thông. |
| Cùng thương hiệu, khác bài toán | MILO-1 Hybrid Affiliate Engine | Creator bán Milo trên thương mại điện tử. Không phải bài toán báo cáo, chỉ trùng tên. |
| Tiền lệ voice | DNF-2 "Hey, Filler" | Trợ lý bảo trì máy chiết rót, trang đề ghi "hỏi 'Hey Filler' bằng giọng nói hoặc chat". Đây là đề duy nhất nhắc tới voice trong danh sách và 6 trang chi tiết mình đã đọc; 22 trang còn lại chưa đọc. |

Ý nghĩa cho đơn của mình:

- MILO-2 là chỗ hợp lại của SC-3, SALES-2 và NH-2. Mỗi đề kia trả lời một phần câu "vì sao số của Milo đổi". DataPulse nên nói rõ là nhận được tín hiệu từ các nguồn đó nếu Nestlé có, thay vì làm lại.
- DNF-2 cho thấy chính Nestlé đã muốn trợ lý hỏi bằng giọng nói cho người làm việc không ngồi bàn. Voice trong MILO-2 vì vậy không phải tính năng gắn thêm cho đẹp.
- Các trang chi tiết đã đọc (MILO-2, SC-3, SALES-2, NH-2, DNF-2) đều bị khóa sau phần đầu ("Sign in to keep reading"). Những gì ghi ở trên chỉ lấy từ phần đọc được.

## 2. Bài toán thật ở Việt Nam

### 2.1 Ai đang gặp vấn đề

- **Team nhãn hàng Milo (văn phòng).** Theo dõi doanh số, độ phủ, tỷ lệ hộ mua và thị phần, ra quyết định về chương trình và ngân sách.
- **Team thương mại (ngoài thị trường).** RSM, ASM và Branch Sales quản lý vùng, nhà phân phối và điểm bán. Họ di chuyển nhiều, ít khi ngồi trước Excel hay Power BI (giả định của mình, kể cả việc phần lớn đi bằng xe máy).

Trang đề MILO-2 ghi người dùng là "Milo brand and commercial teams", nên cả hai nhóm đều nằm trong phạm vi.

### 2.2 Thị trường

- **Milo gần như độc chiếm ngành thức uống dinh dưỡng (tonic food drink).** Khoảng 88% thị phần, Ovaltine (FrieslandCampina) đứng thứ hai với khoảng 9% sản lượng. Số này lấy từ case study của WARC và một tài liệu trên Scribd trích Metrics năm 2023, tức là số cũ, cần cập nhật. Vinamilk là đối thủ lớn khác ở mảng sữa và đồ uống cho trẻ em.
- **Hệ quả:** với thị phần cỡ đó, việc chính không phải giành thêm thị phần mà là giữ độ phủ và tỷ lệ hộ mua. Một sụt giảm nhỏ ở một vùng hay một kênh có thể là dấu hiệu sớm của mất hàng hoặc đối thủ khuyến mãi mạnh. Phát hiện chậm vài tuần là mất cả mùa.
- **Kênh truyền thống (tạp hóa) vẫn là chính.** Theo NielsenIQ (B&Company trích, 5/2026), kênh truyền thống chiếm khoảng 70% hoạt động bán lẻ và đóng góp tới 81% doanh số FMCG. Masan Consumer có lúc nói con số này là "hơn một nửa doanh thu ngành". Các nguồn định nghĩa khác nhau nên chỉ nên nói "đa số".
- **Thị trường đang chậm lại.** Kênh truyền thống chỉ tăng khoảng 1% năm 2025, online tăng 20% nhưng chỉ chiếm khoảng 5% (cùng nguồn). Báo cáo Vietnam FMCG Outlook 2026 của Worldpanel ghi nhận sản lượng FMCG của hộ gia đình giảm ở cả thành thị và nông thôn năm 2025 (mình đọc qua kết quả tìm kiếm, chưa mở báo cáo gốc).
- **Mùa vụ mạnh:** Tết, mùa tựu trường, các đợt khuyến mãi. Mức nền phải tính mùa vụ, nếu không thì tháng Tết nào cũng bị gắn cờ.

Vì bán qua rất nhiều tạp hóa và nhiều nhà phân phối, độ phủ và tồn kho dao động liên tục. Đây là chỗ SC-3 và MILO-2 gặp nhau.

### 2.3 Dữ liệu đến với tốc độ khác nhau (giả thuyết, cần Nestlé xác nhận)

| Chỉ số | Nguồn thường gặp | Tần suất thường gặp |
|---|---|---|
| Doanh số (sell-in, sell-out) | Hệ thống bán hàng nội bộ, DMS của nhà phân phối | Hằng ngày |
| Độ phủ (distribution) | DMS, dữ liệu viếng thăm điểm bán, retail audit | Hằng ngày đến hằng tháng |
| Tỷ lệ hộ mua (penetration) | Panel hộ gia đình (Worldpanel, trước là Kantar) | Hằng tháng hoặc hằng quý |
| Thị phần (share) | Retail audit (NielsenIQ) | Hằng tháng hoặc hai tháng một lần |

Nếu đúng như vậy thì "phát hiện ngay trong ngày" chỉ áp dụng được cho doanh số và độ phủ. Penetration và share về chậm hơn, và khi về thì dùng để chỉnh lại mức nền và xác nhận các cảnh báo trước đó. Vấn đề thật không chỉ là thiếu dashboard mà là ghép dữ liệu nhanh với dữ liệu chậm thành một câu chuyện nhất quán.

### 2.4 Chi phí hiện tại

- Mỗi người tự gộp Excel từ nhiều nguồn, mỗi tuần làm lại.
- Họp phải chờ số. Câu hỏi "vì sao miền Tây giảm?" có thể mất vài ngày để có câu trả lời (giả định, cần hỏi team Milo).
- Bất thường được thấy sau vài tuần, khi đã lỡ thời điểm phản ứng.
- Người ngoài thị trường không tra được số khi đang ở điểm bán hay đang chạy xe. Họ gọi điện hoặc nhắn tin về văn phòng và chờ.
- Lý do thực tế (đối thủ tung khuyến mãi, NPP hết hàng, tạp hóa đổi nhà cung cấp) nằm trong đầu người bán hàng, không nằm trong dữ liệu nào.

### 2.5 Phát biểu bài toán

> Team nhãn hàng và team thương mại của Milo cần biết mỗi ngày chỉ số nào của Milo đang lệch khỏi mức bình thường, ở vùng, kênh hay SKU nào, và vì sao, mà không phải tự gom dữ liệu. Dữ liệu doanh số và độ phủ về hằng ngày, còn tỷ lệ hộ mua và thị phần về chậm hơn, nên hệ thống phải ghép được hai loại này và nói rõ mức chắc chắn. Phần mở rộng của mình, không có trong đề: phần lớn team thương mại làm việc ngoài thị trường, không ngồi trước máy tính, nên câu trả lời phải đến được với họ qua kênh họ dùng được ngay, kể cả bằng giọng nói.

### 2.6 Thành công trông như thế nào (đề xuất số đo cho pilot)

- Thời gian từ lúc dữ liệu về đến lúc có cảnh báo: mục tiêu trong ngày, so với vài tuần hiện nay.
- Tỷ lệ bất thường cài sẵn được bắt đúng trong ngày trên dữ liệu thử, và tỷ lệ cảnh báo giả.
- Thời gian trả lời một câu hỏi thường gặp ("doanh số Milo hộp 180ml miền Tây tuần này so với nền?"): từ vài ngày xuống dưới một phút.
- Số câu hỏi được trả lời qua giọng nói mà không cần gọi về văn phòng (cho phần voice).

## 3. Voice AI: ai dùng, dùng gì, gắn vào đâu

### 3.1 Người dùng chính: team thương mại ngoài thị trường

- **Hỏi rảnh tay.** Đang ở điểm bán hoặc dừng xe, hỏi: "Milo vùng Mekong tuần này so với mức nền thế nào?" Nghe câu trả lời ngắn kèm nguồn.
- **Bản tin sáng bằng giọng nói.** Khoảng 60 giây: chỉ số nào lệch trong vùng mình, lý do chính, việc nên làm. Nghe trước khi ra thị trường.
- **Ghi chú giọng nói về lý do.** Khi một cảnh báo về vùng mình, người bán hàng nói một câu: "đối thủ đang tặng kèm ly ở chợ Long Xuyên" hoặc "NPP Đông Nam Bộ hết hàng hộp 180ml từ 06/11". Ghi chú này gắn vào cảnh báo như bằng chứng định tính, có ghi rõ là ý kiến người dùng, không phải số liệu. Dữ liệu một mình không giải thích được những lý do kiểu này.

### 3.2 Người dùng phụ: team nhãn hàng ở văn phòng

- Hỏi tiếp bằng giọng nói trong cuộc họp: "vì sao penetration miền Bắc giảm?"
- Nghe bản tin khi đang di chuyển.
- Thành thật mà nói, Copilot trong Teams đã làm được một phần việc này. Điểm khác của DataPulse không nằm ở giọng nói mà ở câu trả lời đã qua cổng tin cậy và có số gốc đi kèm.

### 3.3 Cách gắn vào thiết kế hiện có

Voice chỉ là một lớp mỏng bọc quanh chế độ Hỏi:

```
Giọng nói -> Nhận dạng tiếng nói (STT) -> Chế độ Hỏi -> Cổng tin cậy -> Câu trả lời có nguồn -> Đọc thành tiếng (TTS)
                     ^                                                         |
            từ điển chỉ số làm danh sách từ                             ghi log như câu hỏi gõ
```

Giữ nguyên các nguyên lý trong [datapulse.md](datapulse.md):

- **Hàm tính, mô hình diễn giải.** Lớp giọng nói không tính gì. Mọi con số đọc ra vẫn do hàm đã kiểm thử tính.
- **Chỉ nói khi đủ chắc.** Bằng chứng yếu thì hệ thống nói ra là chưa đủ chắc, giống bản text.
- **Ghi vết đầy đủ.** Câu hỏi bằng giọng nói được lưu dạng văn bản đã nhận dạng, cùng câu trả lời và số gốc.

### 3.4 Chọn công nghệ

- **Mặc định: Azure AI Speech.** Lý do là điểm mạnh nhất của đơn là dữ liệu không rời môi trường Azure của Nestlé. Trang hỗ trợ ngôn ngữ của Microsoft có liệt kê tiếng Việt (vi-VN). Các giọng đọc tiếng Việt từng được công bố là HoaiMy (nữ) và NamMinh (nam), theo nguồn từ 2020 trở đi. Cần kiểm lại: vi-VN có hỗ trợ nhận dạng tiếng nói (STT) và danh sách từ tùy chỉnh (phrase list) không, vì phần hỏi bằng giọng nói phụ thuộc vào STT chứ không phải TTS; danh sách giọng đọc hiện tại; và vi-VN có ở region Nestlé dùng không.
- **Dự phòng nếu Nestlé không bắt buộc Azure:** FPT.AI, Viettel AI (đứng đầu cuộc thi VLSP 2021–2023). Mình chưa tìm thấy so sánh độc lập nào giữa các bên này với Azure trên tiếng Việt, nên phải tự thử. Dùng hai bên này thì dữ liệu giọng nói sẽ ra khỏi môi trường của Nestlé.
- **Kênh nhận:** Teams, vì Nestlé đã dùng và SC-3 cũng gửi qua Teams. Zalo phổ biến hơn với người bán hàng nhưng đưa dữ liệu ra ngoài môi trường Nestlé, nên chỉ để ngỏ như câu hỏi.

### 3.5 Rủi ro và cách xử lý

| Rủi ro | Cách xử lý |
|---|---|
| Nói lẫn Việt–Anh: "distribution", "penetration", tên SKU | Dùng chính từ điển chỉ số (tên tiếng Việt, tên tiếng Anh) làm danh sách từ tùy chỉnh cho bộ nhận dạng |
| Đọc số sai: "1,2 tỷ", "giảm 3 phẩy 5 phần trăm" | Hệ thống nhắc lại câu hỏi đã hiểu trước khi trả lời. Câu trả lời đọc số đã làm tròn, bản text đi kèm có số đầy đủ |
| Giọng vùng miền, tiếng ồn ngoài đường | Thử trên mẫu giọng ba miền trước pilot. Nhận dạng không chắc thì hỏi lại, không đoán |
| Ghi âm có thể được coi là dữ liệu cá nhân theo quy định bảo vệ dữ liệu của Việt Nam | Mình chưa kiểm chứng. Đưa vào câu hỏi cho Nestlé; mặc định chỉ giữ văn bản đã nhận dạng, không lưu file âm thanh |

### 3.6 Phạm vi

Hạn nộp 22/11, lịch chi tiết ở mục 9 của [datapulse.md](datapulse.md). Vì vậy:

- Trong đơn: voice là giai đoạn 2 của pilot, có sơ đồ và lý do ở mục 3.1 đến 3.5.
- Demo: có voice, hỏi số liệu, biểu đồ và hỏi tài liệu công ty. Thiết kế ở [demo-tro-ly-giong-noi.md](demo-tro-ly-giong-noi.md). Demo dùng tạm Gemini và `edge-tts` trên dữ liệu tự tạo, pilot đổi sang Azure.
- Không làm trong bản đầu: ghi chú giọng nói từ thị trường, gửi qua Zalo.

## 4. Câu hỏi cho Nestlé

Câu hỏi mở, thay cho mục 10 của [datapulse.md](datapulse.md) sau buổi 11/11 (buổi đó chưa trả lời được nguồn dữ liệu và yêu cầu Azure):

- Từng chỉ số (doanh số, độ phủ, penetration, share) đến từ nguồn nào, tần suất bao lâu?
- Có bắt buộc chạy trong tenant Azure không? Azure AI Speech có được dùng không?
- Team thương mại (RSM, ASM, Branch Sales) có tính là người dùng của MILO-2 không, hay chỉ team nhãn hàng?
- Ghi âm giọng nói của nhân viên có cần quy trình đồng ý riêng không? Được lưu ở đâu, bao lâu?
- DataPulse có được nhận tín hiệu từ các đề SC-3, SALES-2, NH-2 nếu những đề đó cũng được triển khai không?

## 5. Đưa DataPulse vào Nestlé để pilot

Phần này cụ thể hóa slide `pilot` trong deck (ba giai đoạn: Set up, Shadow mode, Live advisory) và thêm voice vào. Độ dài từng giai đoạn là đề xuất của mình, cần chốt với Nestlé. Slide `pilot` nói kế hoạch khớp với kế hoạch hành động 30 ngày sau Matching Day 15/12.

### 5.1 Phạm vi pilot (đề xuất)

| Hạng mục | Đề xuất | Lý do |
|---|---|---|
| Thương hiệu | Chỉ Milo | Đúng đề, đủ dữ liệu |
| Vùng | 1–2 vùng, ví dụ TP.HCM và miền Tây | Có cả kênh truyền thống và hiện đại, đủ nhỏ để review từng cảnh báo |
| SKU | Nhóm SKU bán chạy nhất, khoảng 10–20 | Phần lớn doanh số nằm ở đây |
| Chỉ số | Doanh số và độ phủ hằng ngày; penetration và share khi có | Theo tốc độ dữ liệu ở mục 2.3 |
| Người dùng | 3–5 người team nhãn hàng, 5–10 RSM/ASM | Đủ để đo mức sử dụng, đủ ít để hỗ trợ từng người |
| Kênh nhận | Teams (bản tin text), voice cho nhóm RSM/ASM ở giai đoạn cuối | Teams đã có sẵn ở Nestlé |
| Nơi chạy | Một resource group trong tenant Azure của Nestlé | Dữ liệu không rời môi trường Nestlé |

### 5.2 Các giai đoạn

| Giai đoạn | Thời gian (đề xuất) | Việc làm | Đầu ra | Cổng đi tiếp |
|---|---|---|---|---|
| 0. Chuẩn bị | 2 tuần, trong 30 ngày sau Matching Day | Ký NDA và thỏa thuận xử lý dữ liệu; Nestlé IT cấp môi trường Azure; nhận dữ liệu lịch sử 2–3 năm (hoặc dữ liệu tổng hợp nếu chưa duyệt); chốt từ điển chỉ số và chi phí cảnh báo giả λ với team Milo; đo hiện trạng (mất bao lâu làm báo cáo tuần, bao lâu để biết một sự kiện) | Từ điển chỉ số đã duyệt, số đo hiện trạng | Có dữ liệu và quyền truy cập |
| 1. Chạy lại trên dữ liệu cũ | 2 tuần | Chạy DataPulse trên lịch sử; so cảnh báo với các sự kiện team Milo đã biết (đợt hết hàng, khuyến mãi đối thủ, Tết) | Báo cáo: bắt được bao nhiêu sự kiện, sớm hơn bao nhiêu ngày, bao nhiêu cảnh báo giả | Bắt được phần lớn sự kiện đã biết, cảnh báo giả ở mức team chấp nhận |
| 2. Chạy song song (shadow) | 4 tuần | Chạy hằng ngày trên dữ liệu thật; cảnh báo chỉ gửi cho người phụ trách và được review mỗi tuần, chưa dùng để ra quyết định; chỉnh ngưỡng | Nhật ký cảnh báo có đánh giá đúng/sai của team | Tỷ lệ cảnh báo đúng đạt mục tiêu đã chốt ở giai đoạn 0 |
| 3. Dùng thật | 4–6 tuần | Bản tin sáng qua Teams cho toàn bộ người dùng pilot; hỏi đáp bằng text. Từ tuần thứ 2: bật voice cho nhóm RSM/ASM (hỏi bằng giọng nói, bản tin đọc thành tiếng) | Số đo ở mục 5.4 | Quyết định mở rộng |

Tổng khoảng 12–14 tuần. Voice không chặn các giai đoạn trước: nếu nhận dạng tiếng Việt chưa đạt, nhóm RSM/ASM vẫn dùng bản text.

### 5.3 Ai làm gì

| Bên | Việc |
|---|---|
| Nestlé – team Milo | Một người phụ trách nghiệp vụ; duyệt từ điển chỉ số và ngưỡng; 1 giờ mỗi tuần review cảnh báo ở giai đoạn 2 |
| Nestlé – team thương mại | 5–10 RSM/ASM dùng thử; góp mẫu giọng nói và câu hỏi thường gặp trước khi bật voice |
| Nestlé – IT và dữ liệu | Môi trường Azure, quyền đọc dữ liệu, kết nối Teams, duyệt bảo mật |
| Đội mình | Cài đặt, cấu hình, kết nối dữ liệu, chỉnh ngưỡng, hỗ trợ người dùng, báo cáo mỗi giai đoạn, tài liệu bàn giao |

### 5.4 Đo thành công

So với số đo hiện trạng lấy ở giai đoạn 0:

- **Tốc độ:** thời gian từ lúc dữ liệu về đến lúc có cảnh báo (mục tiêu: trong ngày).
- **Độ đúng:** tỷ lệ cảnh báo được team đánh giá là đúng; số sự kiện thật bị bỏ sót.
- **Thời gian tiết kiệm:** giờ làm báo cáo mỗi tuần trước và sau; thời gian trả lời một câu hỏi thường gặp.
- **Mức sử dụng:** số người mở bản tin, số câu hỏi mỗi tuần, số cảnh báo dẫn tới một việc làm cụ thể.
- **Voice:** tỷ lệ câu hỏi được nhận dạng đúng trên bộ câu thử của RSM/ASM; tỷ lệ câu hỏi bằng giọng nói được trả lời mà không cần gọi về văn phòng.

Con số mục tiêu cụ thể chốt cùng Nestlé ở giai đoạn 0, không hứa trước trong đơn.

### 5.5 Rủi ro của pilot

| Rủi ro | Cách xử lý |
|---|---|
| Dữ liệu về chậm hoặc thiếu quyền truy cập | Giai đoạn 1 chạy được trên dữ liệu lịch sử hoặc tổng hợp; không bắt đầu giai đoạn 2 khi chưa có dữ liệu thật |
| Penetration và share chỉ có hằng tháng | Pilot đo tốc độ trên doanh số và độ phủ; penetration và share dùng để xác nhận và chỉnh mức nền |
| Nhiều cảnh báo giả làm team mất tin | Giai đoạn 2 chạy song song, chỉnh ngưỡng trước khi gửi rộng |
| Ít người dùng thật | Chọn người dùng có cam kết ngay từ giai đoạn 0; bản tin đi vào Teams họ đã dùng |
| Nhận dạng giọng nói tiếng Việt kém | Voice là phần thêm, có bản text dự phòng; thử trên mẫu giọng trước khi bật |

### 5.6 Trước khi tới pilot

Chương trình yêu cầu "bản chạy thử hoặc sản phẩm đang chạy". Thứ tự việc của mình: demo DataPulse trên dữ liệu tự tạo (15–19/11 theo lịch trong [datapulse.md](datapulse.md)), nộp đơn trước 22/11, rồi mang kế hoạch ở mục này tới Matching Day 15/12.

## 6. Nguồn

- BeyondPilot, danh sách đề: https://beyondpilot.ai/use-cases (lọc `?program=nestle-vietnam-ai-reinvention`)
- MILO-2: https://beyondpilot.ai/use-cases/abb14abc-3523-4868-92e2-851b5b4622e4
- SALES-2: https://beyondpilot.ai/use-cases/dd36a824-bfb2-4b45-a3b1-1287341e4327
- NH-2: https://beyondpilot.ai/use-cases/65a4d925-b3a4-4c0d-a1ac-5e319a3adeb8
- SC-3: https://beyondpilot.ai/use-cases/790b95cc-1741-4105-867e-e15f904101d0
- DNF-2: https://beyondpilot.ai/use-cases/de765243-55ad-4cc1-8bf9-871bbe118f75
- Kênh truyền thống (NielsenIQ qua B&Company, 5/2026): https://b-company.jp/the-filtering-wave-in-vietnams-general-trade-channel-forecasting-outlet-shifts-after-2026/
- Masan về kênh truyền thống (trang tin Masan Group, chưa xác định đúng bài trích): https://www.masangroup.com/news/masan-news/
- Worldpanel by Numerator, trang tin Việt Nam (FMCG Outlook 2026 đọc qua kết quả tìm kiếm): https://market.worldpanelbynumerator.com/vn/news/FMCG-Monitor-Q2-2025
- Thị phần Milo và Ovaltine (WARC): https://cdn.warc.com/content/article/ovaltine-empower-kids-happy-exploration/129777
- Thị phần Milo 88,24% (Scribd, trích Metrics 2023): https://www.scribd.com/document/887661924/MILO2-docx
- Milo Dynamind, đối thủ Vinamilk và FrieslandCampina (Just Drinks): https://just-drinks.com/newsletters/nestle-tries-again-with-brain-boosting-milo-drink-in-vietnam
- Azure Speech, hỗ trợ ngôn ngữ: https://learn.microsoft.com/azure/ai-services/speech-service/language-support
- Viettel AI và iFLYTEK về voice AI tiếng Việt (4/2026): https://technode.global/2026/04/10/vietnams-viettel-telecom-chinas-iflytek-to-jointly-advance-vietnamese-ai-voice/
- FPT.AI Speech to Text: https://fpt.ai/stt
