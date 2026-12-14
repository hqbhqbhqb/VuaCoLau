# Workshop #2 · ghi chú PO-05

**Bản chuẩn bị trước buổi.** Lịch Vòng 2 hiển thị 19:00 ngày 14/12/2026 (GMT+7), giờ còn chờ Ban tổ chức xác nhận. Duy ghi chú và điểm danh khi tham dự. Bảo duyệt bản sau buổi. [Lịch Vòng 2](https://buildtolaunch.org/org/hack4biz/programs/round-2-mvp)

## Cần xác nhận với VPBank và BTC

| Chủ đề | Câu cần xác nhận | Ảnh hưởng nếu có trả lời mới |
|---|---|---|
| Kỳ vọng với đề xuất kênh | VPBank muốn thấy sản phẩm hoặc tiêu chí so sánh nào cho nhóm merchant nhỏ bán qua COD và chuyển khoản/QR? | Minh đối chiếu với BA-05. Duy cập nhật REC-01 và ADR-002 nếu tiêu chí làm thay đổi phân khúc hoặc kênh trọng tâm. |
| Phí và thời gian tiền về (Q13) | Có nguồn chính thức cho phí hoặc SLA của VPBank không? Với thông tin thiếu, đội có thể dùng giả định có lý do và ghi nhãn rõ không? | Trước khi có câu trả lời, dùng nguồn công khai có ngày. Nếu thiếu, ghi `[GIẢ ĐỊNH]` và lý do, không dùng phí sandbox. |
| Các câu hỏi đội đã gửi | Kiểm tra có phản hồi mới cho Q01–Q03 về đối soát hoặc Q14 về quyền truy cập repo dự thi không. | Chuyển nguyên ý đã xác nhận vào nhật ký Q&A. Báo chủ task liên quan nếu cần đổi cách tính, kiểm thử hoặc bàn giao. |

## Ghi sau buổi

- **Điểm mới và nguồn:** ghi người hoặc đơn vị xác nhận, nội dung, và link hoặc mốc thời gian.
- **Ảnh hưởng phạm vi:** đối chiếu với ADR-001 và ADR-002. Nếu có thay đổi, ghi quyết định đã được Duy và Bảo chốt để đưa vào PO-06.
- **Việc cần đổi:** cập nhật mục “Theo dõi trả lời” trong [nhật ký Q&A](qa_questions.md), ghi người thực hiện và hạn cho từng thay đổi. Cập nhật [ADR](../DECISIONS.md) khi có quyết định được xác nhận.
- **Điểm danh:** chờ Duy tham dự và xác nhận trên trang Vòng 2.

## Kết quả buổi 14/12/2026 (19:24–19:58, ghi từ transcript)

**Diễn giả:** chuyên gia phát triển giải pháp AI của VPBank. **Nguồn:** bản ghi buổi webinar "Hack4Biz x VPBank – Into the Banking World with AI". Đây là ý kiến chia sẻ trong buổi, **chưa phải clarifications log** của BTC. Bảo tổng hợp, Duy rà lại.

### Điều VPBank nói, và đội đã khớp hay chưa

| # | Ý chính của diễn giả | Đội đang làm | Việc cần làm |
|---|---|---|---|
| 1 | Làm theo 2 giai đoạn. Giai đoạn 1: AI **chỉ đọc**, chỉ ra chỗ lệch, người xác nhận. Giai đoạn 2, khi đã đủ trưởng thành sau thời gian dài kiểm chứng: mới cho cập nhật số liệu, vẫn phải có người duyệt, lưu vết và **khôi phục được**. | Khớp. App chỉ đề xuất; trạng thái `ready_manual` = thực hiện thủ công ngoài hệ thống; audit nối bằng chứng. | Deck/BRD gọi tên rõ "Giai đoạn 1 – chỉ đọc và đề xuất" và đặt giai đoạn 2 vào roadmap (ghi sổ có duyệt + hoàn tác). Bảo (PM-08/09), Duy (BRD). |
| 2 | AI **không tự thực hiện giao dịch tài chính**, không tự giải ngân. | Khớp guardrail "chỉ đề xuất" (AI_DESIGN §1). | Dùng nguyên câu này trên slide AI & guardrail. |
| 3 | Với đối soát doanh thu, VPBank dùng **mô hình truyền thống/quy tắc** cho phần đối soát; điều nhạy cảm không phải số tiền mà là **số tiền đó gắn với merchant nào**. | Khớp hướng: engine quy tắc quyết định số tiền và ngày; AI chỉ giải thích trên gói đã che. | Gói bằng chứng (`evidence.py`) đã chỉ mang `merchant_id`, không có tên cửa hàng. Còn kiểm: tên cửa hàng có lọt qua `counterparty`/`description` của sao kê không (phiếu C). |
| 4 | Bảo mật khi dùng model bên ngoài: **che dữ liệu trước khi gửi, khôi phục lại sau khi nhận** (mask → gọi model → unmask); về pháp lý thì có NDA giữa tổ chức. | Đã che PII theo token ổn định. | Kiểm UI hiện lại tên thật cho người dùng đã đăng nhập đúng merchant (unmask chỉ ở tầng hiển thị), còn prompt/log/cache vẫn che. Nói rõ trong Prompt doc + video. |
| 5 | Biết AI đúng hay không: **test AI trên bộ ca lớn + người nghiệp vụ xác nhận**; sản phẩm luôn có lỗi, tối ưu liên tục theo phản hồi. | Có oracle (QA-01..05), eval AI-07, guardrail. | Slide "Chúng tôi kiểm thế nào": số ca test, 50/50 practice, 0 vi phạm PII, % đồng thuận AI–rule. |
| 6 | Chứng minh giá trị bằng **ROI**: thời gian người làm 1 ca × số ca → số giờ → số nhân sự → số tiền tiết kiệm. | Chưa có trong BRD. | Minh (mô hình tài chính) dựng phép tính. Dữ liệu đội có: 359 ca ngoại lệ / 2.400 đơn (`run_summary.json`). Thời gian thủ công 30–60 phút/ca là con số diễn giả nêu, ghi [GIẢ ĐỊNH]. |
| 7 | Mô hình kinh doanh thực tế với VPBank: **miễn phí**, chi phí nằm trong dự án; lợi ích là tăng CASA, dòng tiền qua VPBank, bán chéo và cho vay. Không thu phí premium. | Phù hợp tính năng chia sẻ doanh thu đã xác minh có đồng ý (DEV-13). | BRD + slide giá trị cho VPBank: free cho merchant VPBank → CASA + dữ liệu dòng tiền làm căn cứ cấp hạn mức. Minh, Bảo. |
| 8 | Hộ kinh doanh chỉ quan tâm 2 thứ: **kiếm thêm tiền** và **làm đúng thuế**. Tài sản sẵn có của VPBank là máy POS/QR: 100% giao dịch đi qua đó là căn cứ cho vay. | Câu chuyện "tiền về đủ, đúng hạn" + chia sẻ doanh thu cho ngân hàng. | Đóng khung lời giới thiệu: "giúp chủ shop không mất tiền và có số doanh thu đáng tin để vay vốn". Đề xuất kênh nhấn MerchantQR/POS của VPBank (REC-01, BA-05). |
| 9 | Tách **quy tắc/biểu phí** khỏi AI; khi sàn, ví, hãng vận chuyển đổi phí hay lịch trả tiền thì cập nhật theo **ngày hiệu lực**. | Khớp: hợp đồng tra theo ngày hiệu lực (DEV-04); AI không giữ biểu phí. | Slide kiến trúc: "Biểu phí là dữ liệu có ngày hiệu lực, không nằm trong prompt". Roadmap: cảnh báo khi đối tác đổi biểu phí. |
| 10 | Để AI học từ kế toán: **ghi lại cách người dùng xử lý thật** (duyệt, sửa, từ chối, lý do), dùng làm dữ liệu cải tiến sau này. | Đã có audit + comment khi duyệt/từ chối, `edit_draft`. | Ghi lý do từ chối thành trường bắt buộc nếu UI cho phép (Hiếu, UI); roadmap: dùng nhật ký này để cải thiện đề xuất. Không thêm việc mới vào MVP nếu lệch lịch. |
| 11 | Quy trình duyệt cho khách nhỏ phải gọn: khách chỉ muốn biết **còn thiếu gì** và nhận trả lời ngay. Nhiều tầng duyệt chưa chắc giảm rủi ro. | Duyệt 1 người, 2 người khi > 1.000.000 đ hoặc đổi sổ; DESIGN.md ưu tiên rõ ràng. | Màn chi tiết ca hiện rõ "thiếu bằng chứng gì" (`missing_evidence`) — DEV-14. |
| 12 | Không giới hạn model: dùng model nào cũng được miễn hiệu quả (có nhắc Bedrock do AWS tài trợ). | Dùng Claude (ADR-003). | Trả lời Q16 → cập nhật nhật ký Q&A. |
| 13 | Câu hỏi của đội khác: "tiền mặt tại quầy nên làm cùng màn hình hay để sau?" — diễn giả hẹn chuyên gia trả lời qua BTC. | Engine có `CASH_DRAWER_SHORT`. | Theo dõi câu trả lời BTC gửi; nếu có thì ghi vào nhật ký Q&A. |

### Không đổi phạm vi

Không ý nào ở trên buộc đổi ADR-001..004 hay SCOPE_FREEZE. Phần lớn là **cách kể chuyện** (deck, BRD, video) và vài chỉnh nhỏ trong việc đang có (AI-05, DEV-14, UI). Việc nào làm lệch lịch đường găng thì để roadmap.

### Câu nói đáng dùng lại trên slide

- AI giai đoạn đầu chỉ đọc và chỉ ra; con người xác nhận, rồi mới tới ghi sổ.
- AI không tự thực hiện giao dịch tài chính.
- Dữ liệu nhạy cảm là "số tiền này của merchant nào", nên đối soát dùng quy tắc, AI chỉ giải thích trên bằng chứng đã che.

## Phiếu việc chi tiết (Bảo giao, 14/12)

Mọi phiếu **gắn vào task đã có trong backlog**, không thêm task hay giờ mới. Người làm ghi "Đã làm theo phiếu X" trong PR của task đó.

### A. ROI bằng tiền — Minh · gắn BA-07 (16/12), BA-08 (17/12), BA-13 (22/12)

**Mục tiêu:** một con số "tiết kiệm bao nhiêu tiền mỗi năm", có 3 kịch bản thấp / cơ sở / cao, dùng chung cho BRD, deck và video.

**Công thức (sheet `Benefit` trong `financial_model.xlsx`):**

| Bước | Công thức | Nguồn số đầu vào |
|---|---|---|
| 1. Tỷ lệ đơn có vấn đề | ca ngoại lệ ÷ tổng đơn = 359 ÷ 2.400 ≈ 15% | [Dataset] `reports/run_summary.json` (`exceptions.cases`, `orders`) |
| 2. Số ca mỗi merchant mỗi tháng | đơn/tháng của một hộ kinh doanh × 15% | Đơn/tháng: nguồn BA-03/04 có ngày; nếu không có, [Giả định] 300 / 600 / 1.200 đơn |
| 3. Phút tiết kiệm mỗi ca | phút làm tay − phút dùng app | Làm tay: 30 / 45 / 60 phút [Chuyên gia VPBank, Workshop #2 14/12]. Dùng app: 5 phút [Giả định, Hiếu bấm giờ khi quay demo] |
| 4. Giờ tiết kiệm mỗi merchant mỗi năm | bước 2 × bước 3 ÷ 60 × 12 | — |
| 5. Tiền tiết kiệm | bước 4 × lương giờ kế toán dịch vụ | Lương: nguồn công khai có ngày (BA-03) |
| 6. Tiền được giữ lại | exposure dương ÷ số merchant × tỷ lệ thu hồi | 62.569.719 đ ÷ 40 merchant ≈ 1,56 triệu đ mỗi merchant trong kỳ dữ liệu [Dataset]; thu hồi 50 / 70 / 90% [Giả định] |
| 7. Quy mô VPBank | (bước 5 + bước 6) × số merchant × adoption 20 / 50 / 80% | Số merchant: BA-07, có nguồn |

**Nghiệm thu:** mọi ô đầu vào có nhãn [Thị trường] / [Dataset] / [Giả định] / [Chuyên gia VPBank 14/12]. Không dùng dataset làm bằng chứng thị trường. Con số cuối giống nhau ở BRD, deck và model (BA-13). Minh kiểm lại khoảng thời gian của dữ liệu trước khi quy ra "mỗi tháng".

### B. Mô hình kinh doanh và giá trị cho VPBank — Minh + Bảo · gắn BA-08 (17/12), BA-12 (21/12), PM-09 (20/12)

**Nội dung slide 7 "Giá trị cho VPBank" và BRD §7, đúng 3 dòng:**
1. **Tiền gửi (CASA):** tiền bán hàng về tài khoản VPBank nhanh và đủ, chủ shop giữ số dư ở VPBank.
2. **Cho vay:** doanh thu đã đối soát, chủ shop đồng ý chia sẻ, là căn cứ xét hạn mức. Trong MVP là mô phỏng (`api.verified_revenue_share`), ghi "roadmap".
3. **Bán chéo:** gợi ý MerchantQR / POS của VPBank khi giúp tiền về nhanh hơn hoặc rẻ hơn (REC-01, BA-05).

**Cách thu tiền:** miễn phí cho merchant của VPBank; chi phí chạy AI tính vào dự án. Chi phí AI mỗi ca lấy từ `ai_runs` (số thật, không ước lượng). Không viết phương án thu phí premium.

**Nghiệm thu:** không hứa tính năng ngoài MVP; mỗi lợi ích có một con số từ phiếu A hoặc nhãn giả định.

### C. Che tên cửa hàng khi gửi AI — Duy · gắn AI-07 (20/12), DOC-06 (21/12), khoảng 30 phút

`evidence.py` đã đúng ý VPBank: gói chỉ mang `merchant_id`, chỉ bản ghi của đúng merchant. Còn 3 việc:
1. Kiểm `counterparty` và `description` của dòng sao kê trong gói 4 ca demo có chứa tên cửa hàng hay chủ hộ không. Nếu có, thay bằng token như tên người mua. Thêm 1 test vào test che PII.
2. Làm **trước** khi chạy `AI_MODE=live` để tạo cache 4 ca demo, vì đổi gói sẽ đổi khóa cache.
3. Prompt doc mục Bảo mật ghi đủ: che trước khi gửi → model chỉ thấy mã → hiện lại tên thật ở giao diện cho người có quyền; engine quyết định số tiền và ngày, AI chỉ giải thích.

**Nghiệm thu:** gói 4 ca demo không có tên người, tên cửa hàng hay số tài khoản đầy đủ; test xanh.

### D. Bắt buộc ghi lý do khi từ chối — Đức Anh · gắn DEV-14 (19/12), khoảng 15 phút

- `app/pages/3_Chi_tiet_ca.py` (ô "Ghi chú (không bắt buộc)", nút "Từ chối") và nút từ chối ở `app/pages/5_Phe_duyet.py` nếu có.
- Bấm **Từ chối** khi ô ghi chú trống → hiện "Ghi lý do từ chối để lần sau đề xuất tốt hơn", **không** gọi `api.approve`. Bấm **Duyệt** vẫn không bắt buộc ghi chú.
- Đổi nhãn ô thành "Lý do / ghi chú (bắt buộc khi từ chối)".
- Cảnh báo "Cần người xem lại: …" (`missing_evidence`) đã có; giữ nó ngay dưới tiêu đề ca và dùng lời thường, không hiện mã kỹ thuật.

**Nghiệm thu:** test: từ chối với ghi chú trống → không có dòng audit mới; từ chối có lý do → audit có lý do.

### E. Deck, flow và video — Bảo, Minh, Hiếu · gắn PM-06 (17/12), PM-08 (19/12), PM-09 (20/12), BA-10 (19/12), VID-02 (21/12)

| Chỗ | Đưa vào |
|---|---|
| Slide 5 · AI & guardrail | "Giai đoạn 1: AI chỉ đọc và đề xuất, con người duyệt bằng tên. AI không tự thực hiện giao dịch tài chính." · "Số tiền và ngày do quy tắc tính; AI chỉ giải thích trên bằng chứng đã che." |
| Slide 6 · Bảo vệ người dùng | Sơ đồ 3 bước: che → AI → hiện lại tên thật cho đúng người; dữ liệu mỗi shop tách riêng. |
| Slide 8 · Roadmap | Giai đoạn 2: ghi sổ có duyệt và hoàn tác được. Cảnh báo khi sàn, ví, hãng vận chuyển đổi biểu phí, áp theo ngày hiệu lực. Học từ lý do kế toán từ chối. Cho vay dựa trên doanh thu đã xác minh. |
| Business Flow To-Be (BA-10) | Làn AI chỉ có mũi tên "đọc" và "đề xuất"; mũi tên "thực hiện" chỉ đi từ làn người. |
| Slide "Chúng tôi kiểm thế nào" | Số ca test, 50/50 practice, PII 0 vi phạm, % đồng thuận AI–quy tắc (AI-07), do Hiếu cung cấp. |
| Video (VID-02) | Quay cảnh bấm Từ chối không ghi lý do bị chặn, và cảnh ca 2 người duyệt. |
