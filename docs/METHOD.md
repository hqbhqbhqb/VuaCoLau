# METHOD — Phương pháp đối soát

Người soạn: Minh Bùi (BA). Tài liệu nghiệp vụ đi kèm `src/mra/config.py`, `calendar.py`, `contracts.py`, `forecast.py`. Mốc đối soát: hết ngày 02/12/2026 (giờ Việt Nam).

Nguyên tắc: engine quy tắc tính số tiền và ngày (Phụ lục A của đề). AI chỉ giải thích và đề xuất; người duyệt quyết định. Không có bước nào tự hoàn tiền hay tự ghi sổ.

## 1. Quy tắc hợp đồng và ngày payout

### 1.1 Quy tắc

| # | Quy tắc | Chỗ trong code |
|---|---|---|
| R1 | **Hợp đồng áp dụng**: cùng merchant, provider, method, và `effective_from ≤ ngày giao dịch ≤ effective_to` (để trống = còn hiệu lực). Ngày giao dịch = ngày (giờ VN) của `completed_at`, thiếu thì `initiated_at`. | `contracts.py` |
| R2 | **Phí** theo basis point, làm tròn nửa lên trên số nguyên VND: `fee = (số tiền × bps + 5000) // 10000`. Phí cổng = `fee(paid, percent_bps) + fixed_fee_vnd`; phí xử lý = phí cổng + `fee(paid, payment_fee_bps)`. Hoa hồng và khấu trừ tính trên `seller_basis_vnd`. | `contracts.py` |
| R3 | **Net hợp đồng** = seller_basis + giảm giá sàn chịu + ship khách trả − phí xử lý − hoa hồng − khấu trừ − ship shop chịu. | `forecast.py` |
| R4 | **Thẻ (ONEPAY CARD)** có hai tuyến CARD_DOM / CARD_INT. Chọn tuyến có phí cổng bằng đúng phí thực thu. Không tuyến nào khớp → `rail_unresolved`, net để trống, ngày vẫn tính, chuyển người xem. | `contracts.py` |
| R5 | **Ngày làm việc**: Thứ Hai–Thứ Sáu, trừ ngày nghỉ 02/09/2026 (lịch sandbox của đề). | `calendar.py`, `config.HOLIDAYS` |
| R6 | **Ngày gốc**: ngày (giờ VN) của mốc tính; nếu là ngày nghỉ, hoặc giờ ≥ giờ chốt của hợp đồng (`cutoff_hour`), thì sang ngày làm việc kế tiếp. Đúng giờ chốt (vd. 17:00:00) là đã sau chốt. | `calendar.base_date` |
| R7 | **Mốc tính**: COD tính từ giờ đặt đơn, SLA cố định 7 ngày làm việc. Phương thức khác tính từ `completed_at` (thiếu thì `initiated_at`) + SLA của hợp đồng. | `forecast.payout_dates` |
| R8 | **Ngày payout** = ngày gốc + SLA ngày làm việc (SLA 0 giữ nguyên ngày gốc). **Hết ân hạn** = ngày payout + 1 ngày làm việc. **Quá hạn** khi ngày chốt > ngày hết ân hạn; đúng ngày hết ân hạn thì chưa quá hạn. | `calendar.py` |
| R9 | Không có lần thu thành công → net và ngày để trống. | `forecast.py` |

### 1.2 Bốn ví dụ số

Số kỳ vọng lấy từ oracle của Hiếu `tests/oracle/edge_cases.yaml` (QA-04, PR #5, các ca không ở trạng thái tentative), đối chiếu thêm với bảng kỳ vọng trong `tests/test_forecast.py` (lấy từ tập luyện tập của BTC). Không tự đặt số. Chỉ ghi mã đơn và số kỳ vọng đã có trong repo; không chép dòng dữ liệu gốc.

**Ví dụ 1 — COD đặt vào ngày nghỉ** (oracle E16, ORD-02234)

| Bước | Giá trị |
|---|---|
| Đặt đơn | Thứ Bảy 28/11/2026 (không phải ngày làm việc) |
| Ngày gốc (R6) | Thứ Hai 30/11/2026 |
| + SLA COD 7 ngày làm việc (R7, R8) | 01, 02, 03, 04, 07, 08, **09/12/2026** |
| Hết ân hạn | 10/12/2026 |
| Net hợp đồng | 1.092.200 đ |
| Kết quả tại 02/12 | IN_TRANSIT, chưa quá hạn; kiểm lại 11/12/2026 |

Đối chiếu ngày lễ: ORD-00047 (tập luyện tập) đặt đúng 02/09 → ngày gốc 03/09 → +7 ngày làm việc = 14/09, hết ân hạn 15/09, net 418.460 đ. Cùng quy tắc.

**Ví dụ 2 — MoMo trước và sau ngày đổi biểu phí 15/10/2026** (oracle E09 và E28)

| | Trước: E09, ORD-01193 | Sau: E28, ORD-01247 |
|---|---|---|
| Ngày giao dịch | 14/10/2026, CTR-0169 còn hiệu lực (ngày cuối biểu cũ) | sau 15/10/2026, CTR-0370 (biểu mới) |
| Phí áp dụng (R1, R2) | 110 bps → 4.488 đ | 502.000 × 150 bps = 7.530 đ |
| Net hợp đồng | 403.512 đ (= 408.000 − 4.488) | 494.470 đ (= 502.000 − 7.530) |
| Ngày payout / hết ân hạn | 15/10/2026 / 16/10/2026 | 19/10/2026 / 20/10/2026 |
| Mã | FEE_NOT_ACCRUED: sổ ghi phí 0, AR còn mở 4.488 | STALE_FEE_SCHEDULE: sổ vẫn ghi 110 bps (5.522), AR còn 2.008 |

Điểm chính: phí lấy theo hợp đồng hiệu lực **vào ngày giao dịch**, không theo ngày payout hay ngày ghi sổ. Hai ví dụ thuộc hai merchant khác nhau (MCH-015, MCH-032).

**Ví dụ 3 — Thẻ quốc tế** (oracle E10, ORD-00049)

| Bước | Giá trị |
|---|---|
| Số khách trả | 127.000 đ |
| Phí tuyến CARD_INT (R2) | 127.000 × 275 bps = 3.492,5 → làm tròn nửa lên **3.493 đ** |
| Chọn tuyến (R4) | phí tính ra bằng phí OnePay thực thu → CARD_INT, `rail_unresolved = false` |
| Net hợp đồng | 123.507 đ |
| Ngày payout / hết ân hạn | Thứ Hai 07/09/2026 / 08/09/2026 |

Nếu không tuyến nào khớp phí (vd. E11, ORD-00223) thì net để trống, chỉ có số tham chiếu theo CARD_DOM, và ca chuyển người xem.

**Ví dụ 4 — Chuyển khoản hoàn tất sau 15h** (oracle E07, ORD-02304; `test_forecast.py` ghi "chuyển khoản sau 15h, SLA 0")

| Bước | Giá trị |
|---|---|
| Hoàn tất | Thứ Hai 30/11/2026, sau giờ chốt 15h của hợp đồng |
| Ngày gốc (R6) | Thứ Ba 01/12/2026 |
| + SLA 0 (R8) | **01/12/2026** |
| Hết ân hạn | 02/12/2026 = ngày chốt → chưa quá hạn |
| Net hợp đồng | 387.000 đ |
| Kết quả tại 02/12 | IN_TRANSIT; kiểm lại 03/12/2026 |

### 1.3 Điểm còn mở

- Oracle `edge_cases.yaml` đang ở PR #5 của Hiếu, chưa merge vào main. Số ở trên khớp giữa PR #5 và `tests/test_forecast.py` trên main.
- E26 (tiền mặt, ORD-00104): oracle để trống ngày, engine ra 04/09 / 07/09 (HANDOVER §5). Không dùng làm ví dụ cho tới khi Hiếu chốt.

## 2. Bảng tham số

(BA-06, soạn ở PR riêng.)
