# Bảng thuật ngữ (BA-01)

Người soạn: Minh Bùi (BA) · Người duyệt: Duy · Cập nhật: 10/12/2026

Mỗi thuật ngữ dùng **đúng một nghĩa** trong code, BRD, deck và video. Thuật ngữ nào mới xuất hiện thì thêm vào đây trước khi dùng.

## 1. Các bên và dòng tiền

| Thuật ngữ | Nghĩa trong dự án | Ví dụ / nơi gặp |
|---|---|---|
| Merchant | Chủ shop / cửa hàng dùng sản phẩm. Mỗi merchant là một phạm vi dữ liệu riêng | `merchant_id` MCH-018 |
| Order (đơn) | Một lần bán trong OMS/POS. Là đơn vị phân tích chính | `sales_orders.order_id` |
| Channel (kênh bán) | Nơi phát sinh đơn: POS, WEB, SHOPEE, TIKTOK, LAZADA, SFOOD, GRAB | `channel_code` |
| Provider / Rail | Bên thu tiền và biểu phí áp dụng (VNPAY, MOMO, ONEPAY CARD_DOM/CARD_INT, GHN COD…) | `provider_code`, `rail_code` |
| Capture (thu thành công) | Giao dịch đã thu được tiền của khách. Chỉ `success`, hoặc `collected_by_carrier` với COD | `payments.status` |
| Settlement / Payout | Lệnh chi provider trả tiền về tài khoản merchant; một lệnh gộp nhiều đơn | `settlements`, `settlement_lines` |
| COD / Remittance | Thu tiền khi giao hàng; remittance là lúc hãng vận chuyển nộp lại tiền cho shop | `cod_shipments` |
| Bank statement (sao kê) | Tiền thực vào/ra tài khoản; nối payout qua `end_to_end_id` | `bank_statement` |
| Non-sales credit | Báo có không phải doanh thu: lãi, góp vốn, phí tài khoản | "TRA LAI", "BO SUNG VON" |

## 2. Tính tiền và tính ngày

| Thuật ngữ | Nghĩa trong dự án | Ví dụ / nơi gặp |
|---|---|---|
| Seller basis | Giá niêm yết trừ giảm giá shop chịu | `gmv − discount_merchant` |
| Contractual net | Số merchant được nhận cho một đơn theo hợp đồng (Phụ lục A) | ORD-00047: 418.460 |
| bps | Phần vạn; 110 bps = 1,10%. Phí = (số tiền × bps + 5.000) // 10.000 | `percent_bps` |
| Platform subsidy | Tiền sàn trợ giá; khách trả ít đi nhưng shop vẫn được hưởng | `discount_platform_vnd` |
| Withholding | Khoản sàn khấu trừ của hộ kinh doanh (150 bps, mô phỏng, không phải thuế suất thật) | `withholding_bps` |
| Business day / Cutoff | Ngày làm việc T2–T6 trừ 02/09; giao dịch từ giờ cutoff trở đi tính sang ngày làm việc kế tiếp | cutoff 17h, chuyển khoản 15h |
| SLA | Số ngày làm việc từ ngày gốc đến ngày payout | COD 7, thẻ 2, VNPAY 1 |
| Expected payout date | Ngày tiền đáng lẽ về = ngày gốc + SLA | ORD-02186: 02/12 |
| Grace (ân hạn) | Thêm 1 ngày làm việc sau expected payout date trước khi gọi là trễ | |
| Cut-off date (ngày chốt) | 23:59:59 ngày 02/12/2026; mọi kết luận tính đến mốc này | |

## 3. Kết luận đối soát

| Thuật ngữ | Nghĩa trong dự án | Ví dụ / nơi gặp |
|---|---|---|
| IN_TRANSIT | Tiền đang về, chưa quá hạn + ân hạn. Không phải exception, không làm gì | ORD-02186 |
| Overdue (quá hạn) | Ngày chốt đã vượt expected payout date + 1 ngày làm việc mà chưa có tiền | ORD-00047 |
| Exception | Đơn phải mở case tại ngày chốt (`is_exception = 1`). Có thể có exposure 0 nếu chỉ sai sổ | `FEE_NOT_ACCRUED` |
| Root cause | Mã nguyên nhân lấy từ `root_causes.csv` (22 mã) | `COD_NOT_REMITTED` |
| Exposure | Số tiền đang lệch. Dương: shop đang thiếu. Âm: shop đang giữ thừa (thường là tiền của khách) | ORD-00373: −922.807 |
| Loss stage | Mức độ của lệch: in_transit, accounting, at_risk, realized, excess, unapplied, allocation | cột `loss_stage` |
| Customer money | Tiền thuộc về khách mà shop đang giữ (thu trùng, hủy chưa hoàn). Luôn xử lý đầu tiên | `DUPLICATE_CAPTURE` |
| Unapplied (chưa đối ứng) | Tiền đã vào tài khoản nhưng chưa gắn được vào đơn. Không được đòi khách lần hai | `TRANSFER_UNMATCHED`, ORD-01319 |
| Chargeback | Ngân hàng thẻ ghi nợ lại tiền do khách tranh chấp; có hạn phản hồi, trễ là mất tiền | `CHARGEBACK` |

## 4. Kiểm soát và dữ liệu

| Thuật ngữ | Nghĩa trong dự án | Ví dụ / nơi gặp |
|---|---|---|
| Maker-checker | Một người lập, một người khác duyệt. Bắt buộc khi > 1.000.000 VND hoặc có đổi sổ | §6.4 của đề |
| Audit trail | Nhật ký nối mỗi phát hiện và hành động với record nguồn và người duyệt | Trang Audit |
| Consent | Merchant đồng ý trước khi doanh thu đã xác minh được dùng cho mục đích khác (ví dụ vay vốn) | Trang Đồng ý |
| PII / Masking | Dữ liệu cá nhân của người mua (tên, SĐT); luôn che ở UI, log, prompt, video | `customer_name` |
| AR (131) / 3387 | Phải thu khách hàng / khoản thừa chưa phân loại trong sổ | `ar_subledger` |
| AML signal | Dấu hiệu chống rửa tiền: góp vốn, tiền không rõ nguồn; ghi nhận, không loại bỏ | "BO SUNG VON" |
| Oracle | Bảng số kỳ vọng Hiếu tự tính để kiểm code; không lấy từ AI hay output của code | `tests/oracle/` |
| Practice set | 50 đơn BTC cho sẵn net và ngày để tự kiểm logic Forecast | `practice_t2_payouts.csv` |
