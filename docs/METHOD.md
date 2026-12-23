# METHOD — Phương pháp đối soát

Người soạn: Minh Bùi (BA). Tài liệu nghiệp vụ đi kèm `src/mra/config.py`, `calendar.py`, `contracts.py`, `forecast.py`. Mốc đối soát: hết ngày 02/12/2026 (giờ Việt Nam).

Nguyên tắc: engine quy tắc tính số tiền và ngày (Phụ lục A của đề). AI chỉ giải thích và đề xuất; người duyệt quyết định. Không có bước nào tự hoàn tiền hay tự ghi sổ.

## 1. Quy tắc hợp đồng và ngày payout

### 1.1 Quy tắc

| # | Quy tắc | Chỗ trong code |
|---|---|---|
| R1 | **Hợp đồng áp dụng**: cùng merchant, provider, method, và `effective_from ≤ ngày giao dịch ≤ effective_to` (để trống = còn hiệu lực). Ngày giao dịch = ngày (giờ VN) của `completed_at`, thiếu thì `initiated_at`. Nhiều lần thu thành công → lấy lần sớm nhất theo `completed_at` (thiếu thì `initiated_at`); trùng thời điểm thì theo `payment_id` tăng dần. | `contracts.py` |
| R2 | **Phí** theo basis point, làm tròn nửa lên trên số nguyên VND: `fee = (số tiền × bps + 5000) // 10000`. Phí cổng = `fee(paid, percent_bps) + fixed_fee_vnd`; phí xử lý = phí cổng + `fee(paid, payment_fee_bps)`. Hoa hồng và khấu trừ tính trên `seller_basis_vnd`. | `contracts.py` |
| R3 | **Net hợp đồng** = seller_basis + giảm giá sàn chịu + ship khách trả − phí xử lý − hoa hồng − khấu trừ − ship shop chịu. | `forecast.py` |
| R4 | **Thẻ (ONEPAY CARD)** có hai tuyến CARD_DOM / CARD_INT. Chọn tuyến có phí cổng bằng đúng phí thực thu. Không tuyến nào khớp → `rail_unresolved`, net để trống, ngày vẫn tính, chuyển người xem. | `contracts.py` |
| R5 | **Ngày làm việc**: Thứ Hai–Thứ Sáu, trừ ngày nghỉ 02/09/2026 (lịch sandbox của đề). | `calendar.py`, `config.HOLIDAYS` |
| R6 | **Ngày gốc**: ngày (giờ VN) của mốc tính; nếu là ngày nghỉ, hoặc giờ ≥ giờ chốt của hợp đồng (`cutoff_hour`), thì sang ngày làm việc kế tiếp. Đúng giờ chốt (vd. 17:00:00) là đã sau chốt. | `calendar.base_date` |
| R7 | **Mốc tính**: COD tính từ giờ đặt đơn, SLA cố định 7 ngày làm việc. Phương thức khác tính từ `completed_at` (thiếu thì `initiated_at`) + SLA của hợp đồng. | `forecast.payout_dates` |
| R8 | **Ngày payout** = ngày gốc + SLA ngày làm việc (SLA 0 giữ nguyên ngày gốc). **Hết ân hạn** = ngày payout + 1 ngày làm việc. **Quá hạn** khi ngày chốt > ngày hết ân hạn; đúng ngày hết ân hạn thì chưa quá hạn. | `calendar.py` |
| R9 | Không có lần thu thành công → net và ngày để trống. | `forecast.py` |

### 1.2 Bốn ví dụ số

Số kỳ vọng lấy từ oracle `tests/oracle/edge_cases.yaml` (các ca không ở trạng thái tentative) và bảng kỳ vọng trong `tests/test_forecast.py`; nguồn ghi riêng cho từng ví dụ, vì không phải ca nào cũng có ở cả hai nơi. Cả sáu đơn minh họa đều **không** thuộc 50 đơn của `practice_t2_payouts.csv`. Không tự đặt số. Chỉ ghi mã đơn và số kỳ vọng đã có trong repo; không chép dòng dữ liệu gốc.

**Ví dụ 1 — COD đặt vào ngày nghỉ** (ORD-02234; nguồn: oracle E16, không có trong `test_forecast.py`)

| Bước | Giá trị |
|---|---|
| Đặt đơn | Thứ Bảy 28/11/2026 (không phải ngày làm việc) |
| Ngày gốc (R6) | Thứ Hai 30/11/2026 |
| + SLA COD 7 ngày làm việc (R7, R8) | 01, 02, 03, 04, 07, 08, **09/12/2026** |
| Hết ân hạn | 10/12/2026 |
| Net hợp đồng | 1.092.200 đ |
| Kết quả tại 02/12 | IN_TRANSIT, chưa quá hạn; kiểm lại 11/12/2026 |

Đối chiếu ngày lễ: ORD-00047 (nguồn: bảng kỳ vọng `tests/test_forecast.py`) đặt đúng 02/09 → ngày gốc 03/09 → +7 ngày làm việc = 14/09, hết ân hạn 15/09, net 418.460 đ. Cùng quy tắc.

**Ví dụ 2 — MoMo trước và sau ngày đổi biểu phí 15/10/2026** (ORD-01193: oracle E09 + `test_forecast.py`; ORD-01247: chỉ oracle E28)

| | Trước: E09, ORD-01193 | Sau: E28, ORD-01247 |
|---|---|---|
| Ngày giao dịch | 14/10/2026, CTR-0169 còn hiệu lực (ngày cuối biểu cũ) | 16/10/2026, CTR-0370 (biểu mới) |
| Phí áp dụng (R1, R2) | 110 bps → 4.488 đ | 502.000 × 150 bps = 7.530 đ |
| Net hợp đồng | 403.512 đ (= 408.000 − 4.488) | 494.470 đ (= 502.000 − 7.530) |
| Ngày payout / hết ân hạn | 15/10/2026 / 16/10/2026 | 19/10/2026 / 20/10/2026 |
| Mã | FEE_NOT_ACCRUED: sổ ghi phí 0, AR còn mở 4.488 | STALE_FEE_SCHEDULE: sổ vẫn ghi 110 bps (5.522), AR còn 2.008 |

Điểm chính: phí lấy theo hợp đồng hiệu lực **vào ngày giao dịch**, không theo ngày payout hay ngày ghi sổ. Hai ví dụ thuộc hai merchant khác nhau (MCH-015, MCH-032).

**Ví dụ 3 — Thẻ quốc tế** (ORD-00049; nguồn: oracle E10 + `test_forecast.py`)

| Bước | Giá trị |
|---|---|
| Số khách trả | 127.000 đ |
| Phí tuyến CARD_INT (R2) | 127.000 × 275 bps = 3.492,5 → làm tròn nửa lên **3.493 đ** |
| Chọn tuyến (R4) | phí tính ra bằng phí OnePay thực thu → CARD_INT, `rail_unresolved = false` |
| Net hợp đồng | 123.507 đ |
| Ngày payout / hết ân hạn | Thứ Hai 07/09/2026 / 08/09/2026 |

Nếu không tuyến nào khớp phí (vd. E11, ORD-00223) thì net để trống, chỉ có số tham chiếu theo CARD_DOM, và ca chuyển người xem.

**Ví dụ 4 — Chuyển khoản hoàn tất sau 15h** (ORD-02304; nguồn: oracle E07 + `test_forecast.py`, ghi "chuyển khoản sau 15h, SLA 0")

| Bước | Giá trị |
|---|---|
| Hoàn tất | Thứ Hai 30/11/2026, sau giờ chốt 15h của hợp đồng |
| Ngày gốc (R6) | Thứ Ba 01/12/2026 |
| + SLA 0 (R8) | **01/12/2026** |
| Hết ân hạn | 02/12/2026 = ngày chốt → chưa quá hạn |
| Net hợp đồng | 387.000 đ |
| Kết quả tại 02/12 | IN_TRANSIT; kiểm lại 03/12/2026 |

### 1.3 Điểm còn mở

- Với ví dụ có ở cả hai nguồn, số khớp giữa oracle `edge_cases.yaml` và `tests/test_forecast.py`.
- E26 (tiền mặt, ORD-00104): nhóm chốt 18/12 theo Phụ lục A — tiền mặt SLA 0, giờ chốt 24 → payout 04/09/2026, hết ân hạn 07/09/2026; oracle đã sửa theo.

## 2. Bảng tham số

Giá trị lấy đúng từ `src/mra/config.py` (trừ khi ghi khác) tại thời điểm soạn. Nhãn: **[Đề]** = đề bài / Phụ lục A / tài liệu đi kèm gói dữ liệu; **[Dataset]** = suy ra từ dữ liệu cuộc thi, chỉ dùng cho engine, không phải số thị trường; **[Giả định]** = team tự chọn, chưa có nguồn bên ngoài. Đổi một tham số thì sửa `config.py`, bảng này và BRD §5 cùng lúc.

### 2.1 Lịch, payout và ân hạn

| Tham số | Giá trị | Dùng để | Lý do / nguồn | Nhãn |
|---|---|---|---|---|
| `AS_OF` | hết ngày 02/12/2026, 23:59:59 giờ VN | Mốc chốt: quá hạn, còn trong hạn, ngày kiểm lại | Đề tr.8, Phụ lục A | [Đề] |
| `TZINFO` | +07:00 cố định | Đổi mọi mốc giờ về giờ VN trước khi so giờ chốt | Việt Nam không có giờ mùa hè | [Đề] |
| `HOLIDAYS` | 02/09/2026 | Ngày nghỉ ngoài Thứ Bảy, Chủ nhật | Lịch sandbox của đề (T2–T6, trừ 02/09) | [Đề] |
| `GRACE_BUSINESS_DAYS` | 1 ngày làm việc | Hết ân hạn = payout + 1 ngày làm việc; chỉ quá hạn khi ngày chốt > hết ân hạn | `sla_policies.grace_business_days` bằng 1 ở mọi dòng; engine đọc theo provider/method, thiếu thì dùng 1 | [Đề] |
| `COD_SLA_BUSINESS_DAYS` | 7 ngày làm việc, tính từ giờ đặt đơn | Ngày payout COD | Phụ lục A | [Đề] |
| `sla_business_days`, `cutoff_hour` | theo từng hợp đồng (tiền mặt: SLA 0, giờ chốt 24) | Ngày payout phương thức khác COD | Bảng hợp đồng trong gói dữ liệu; giờ chốt 24 không bao giờ đẩy ngày | [Đề] |
| `SUCCESS_STATUSES` | `success`, `collected_by_carrier` | Lần thu dùng để tính net và ngày | Chỉ hai trạng thái này là đã thu được tiền của người mua | [Đề] |
| Làm tròn phí | nửa lên, số nguyên VND: `(tiền × bps + 5000) // 10000` | Mọi khoản phí, hoa hồng, khấu trừ | Phụ lục A; khớp 50/50 đơn tập luyện tập | [Đề] |

### 2.2 Duyệt và ưu tiên

| Tham số | Giá trị | Dùng để | Lý do / nguồn | Nhãn |
|---|---|---|---|---|
| `APPROVAL_THRESHOLD_VND` | 1.000.000 đ, so **lớn hơn hẳn** | Đề xuất có số tiền > 1.000.000 đ **hoặc** đổi sổ → 2 người duyệt; còn lại 1 người | Đề tr.4 §6.4. Đúng 1.000.000 đ vẫn 1 người. Chỉ áp khi có đề xuất: ca IN_TRANSIT trên 1 triệu vẫn chỉ chờ (oracle E08) | [Đề] |
| Ai được duyệt | Người 1 thuộc đội phụ trách; người 2 là chủ shop, kế toán trưởng hoặc kế toán dịch vụ; người sửa nháp không được duyệt; sửa nháp làm phiếu cũ hết hiệu lực | Chống một người tự đề xuất, tự duyệt | `docs/DECISIONS.md` ADR-008 | [Giả định] |
| `PRIORITY_BY_LOSS_STAGE` | excess → P1 (**tiền của khách**); realized, at_risk → P2; unapplied, allocation → P3; accounting → P4; in_transit → P5; none → P6 | Thứ tự hàng đợi | Cột `loss_stage` của `root_causes.csv`. Tiền của khách (thu lặp, hủy chưa hoàn) xử lý trước vì shop đang giữ tiền không phải của mình | [Đề] |
| `CODE_PRECEDENCE` | 22 mã theo thứ tự cố định, DUPLICATE_CAPTURE đứng đầu, NONE cuối | Phá hòa khi một đơn có nhiều tín hiệu | Thứ tự cố định nên chạy lại luôn ra cùng một mã chính | [Đề] |
| Hàng đợi mặc định | bỏ IN_TRANSIT và NONE | Kế toán chỉ thấy ca cần làm; ca đang trên đường thì "chờ, không làm gì" | `docs/SCOPE_FREEZE.md` (mặc định khi chưa có phản hồi) | [Giả định] |

### 2.3 Khớp tiền và tranh chấp

| Tham số | Giá trị | Dùng để | Lý do / nguồn | Nhãn |
|---|---|---|---|---|
| `TRANSFER_MATCH_WINDOW_BD` | 3 ngày làm việc, tính từ ngày đặt đơn | Tìm báo có chưa đối ứng cho đơn chuyển khoản `pending`: cùng merchant, đúng số phải trả, ngày báo có trong cửa sổ. Đúng 1 ứng viên → đề xuất cấn công nợ; nhiều ứng viên → người chọn dòng sao kê | Team đề xuất, chưa có nguồn bên ngoài. Cửa sổ ngắn để giảm khớp nhầm khi nhiều đơn cùng số tiền | [Giả định] |
| Dung sai số tiền | 0 đ: số tiền phải khớp tuyệt đối | So tiền dự kiến với tiền thực nhận; lệch 1 đ cũng tính là lệch. Không phải tham số trong `config.py`: các file `src/mra/evaluate/rules_*.py` so thẳng số tiền, không có khoảng cho phép | Phụ lục A quy định rõ từng loại phí và cách làm tròn, tiền là số nguyên đồng, nên khoản trả đúng sẽ khớp đến từng đồng; 50 đơn luyện tập đều khớp như vậy. Đặt dung sai sẽ che các khoản thu thừa nhỏ lặp lại nhiều lần. Lệch về thời gian đã có ân hạn xử lý. File thật của đối tác có thể làm tròn khác, nên khi chạy thử có thể cần dung sai riêng cho từng đối tác | [Giả định], đã thử trên [Dataset] |
| `CHARGEBACK_FEE_VND` | 100.000 đ | Ghi nợ tranh chấp = tiền giao dịch thẻ + 100.000 | Mẫu SAMPLE-16 trong gói dữ liệu; 15 dòng ghi nợ không e2e đều khớp đúng 1 payment thẻ theo quy tắc này | [Dataset] |
| `CHARGEBACK_WARN_DAYS` | 3 ngày lịch | Cảnh báo "sắp hết hạn" khi còn từ 3 ngày trở xuống | Gom hóa đơn, bằng chứng giao hàng, log giao dịch mất vài ngày; khoảng nửa cửa sổ 7 ngày | [Giả định] |
| `FOLLOW_UP_BUSINESS_DAYS` | 7 ngày làm việc cho đòi tiền, thu thêm, hoàn tiền; 1 cho sửa sổ, kiểm tra, chờ | Ngày kiểm lại ca đã duyệt khi engine không hẹn ngày | 7 = SLA dài nhất của Phụ lục A (COD); 1 = việc nội bộ, cùng nhịp ân hạn | [Giả định] |
| `CHARGEBACK_RESPONSE_DAYS` | 7 ngày lịch từ ngày bị ghi nợ | Ngày kiểm lại / hạn chuẩn bị hồ sơ phản hồi chargeback | Chọn mức thận trọng (`docs/DECISIONS.md` ADR-007). **Chưa có nguồn có ngày**; UI ghi nhãn giả định | [Giả định] |
| Tuyến thẻ khi không khớp phí | CARD_DOM làm số tham chiếu, net để trống, `needs_review` | Không ép mã khi dữ liệu không ghi tuyến | `docs/DECISIONS.md` ADR-005 | [Giả định] |

### 2.4 AI

| Tham số | Giá trị | Dùng để | Lý do / nguồn | Nhãn |
|---|---|---|---|---|
| `AI_MODE` | `cache` mặc định (`live` / `cache` / `off`) | Demo và giám khảo chạy được không cần khóa API; số tiền và ngày không phụ thuộc AI | ADR trong DECISIONS.md; tham số gọi model ở `src/mra/ai/config.py` | [Giả định] |

### 2.5 Tham số còn chờ quyết

- `CHARGEBACK_RESPONSE_DAYS = 7`: cần nguồn quy định của tổ chức thẻ hoặc ngân hàng thanh toán, có ngày. Chưa có thì giữ nhãn [Giả định] trên UI, BRD và deck.
- `TRANSFER_MATCH_WINDOW_BD = 3`: team đề xuất, chưa có số đo thời gian báo có thực tế.
