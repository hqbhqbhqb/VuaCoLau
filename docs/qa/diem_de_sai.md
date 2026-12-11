# QA-02 · Điểm dễ sai khi đối soát doanh thu

Mốc kiểm là cuối ngày **02/12/2026**, giờ Việt Nam. Mỗi mã đơn bên dưới tra được trong `sales_orders`. Dùng `merchant_id` của đơn để giới hạn các truy vấn sang bảng khác.

| # | Điểm cần kiểm | Đơn minh họa và kỳ vọng |
|---:|---|---|
| 1 | Tách cơ sở hàng hóa khỏi số khách trả. Trừ giảm giá của shop khỏi GMV, rồi tính phần ship khách trả khi đối chiếu tiền thu. | `ORD-00373` có cơ sở 999.000 − 83.000 = **916.000 ₫** và khách trả **931.000 ₫** sau khi cộng ship. [A, R] |
| 2 | Làm tròn phí tỷ lệ đến đồng rồi cộng phí cố định. | `ORD-00373` có 88 bps trên 931.000 ₫. Phí **8.193 ₫**, net một lần thu **922.807 ₫**. [A, R] |
| 3 | Tính hoa hồng và khấu trừ trên `seller_basis_vnd`. Trừ riêng ship shop chịu. | `ORD-00029` có cơ sở 99.000 ₫. Trừ hoa hồng **24.750**, khấu trừ **1.485** và ship **20.000** để ra net **52.765 ₫**. [A, R] |
| 4 | Chọn biểu phí theo ngày giao dịch và khoảng hiệu lực của hợp đồng. | `ORD-01193` hoàn tất ngày 14/10, ngày cuối của `CTR-0169`. Áp **110 bps**, phí **4.488 ₫**. Biểu 150 bps bắt đầu ngày 15/10. [A, R] |
| 5 | Với QR, lấy giờ thanh toán hoàn tất. Giờ bằng hoặc sau cutoff chuyển gốc sang ngày làm việc kế tiếp. | `ORD-00782` đặt 16:59:31 nhưng hoàn tất **17:00:31 ngày 29/09**. Ngày gốc **30/09**, payout **01/10**. [A, D] |
| 6 | Với COD, lấy giờ đặt đơn và chỉ đếm ngày làm việc. | `ORD-00047` đặt ngày nghỉ **02/09**, dời gốc sang **03/09** rồi cộng 7 ngày làm việc đến **14/09**. Số đề xuất đòi J&T là **418.460 ₫** sau phí. [A, R] |
| 7 | Ân hạn tính theo ngày làm việc, có thể nhảy qua cuối tuần. | `ORD-00031` có payout thứ Sáu **04/09**, hết ân hạn thứ Hai **07/09**. [A, R] |
| 8 | Vận đơn còn chờ và công nợ còn mở có thể vẫn trong hạn. | `ORD-02186` có payout **02/12**, hết ân hạn **03/12**. Tại ngày chốt, ghi `IN_TRANSIT`, **exposure 0**, kiểm lại **04/12**. [A, R, D] |
| 9 | Chọn tuyến thẻ bằng phí thực thu khi phí khớp biểu hợp đồng. | `ORD-00049` có phí **3.493 ₫** trên 127.000 ₫, khớp tuyến quốc tế **275 bps**. Net **123.507 ₫**. [A, R] |
| 10 | Khi phí thẻ không khớp tuyến nào, ghi rõ giả định nội địa dùng để đánh giá chênh lệch. | `ORD-00223` bị thu **25.034 ₫**. Nội địa 176 bps cho **5.034 ₫**, nên chênh **+20.000 ₫** theo giả định. Ô net trong tập luyện để trống với ca chưa xác định tuyến. [A, R] |
| 11 | Tách thanh toán một phần khỏi thanh toán thành công. | `ORD-00060` có `partial`, khách trả **168.000 ₫** trên **209.000 ₫**. Ghi thiếu **41.000 ₫**, ngày payout kỳ vọng để trống. [A, R, D] |
| 12 | Nối quyết toán theo mã giao dịch và sao kê theo mã đối soát. Chỉ tính tổng sao kê một lần. | `ORD-00373`: hai TXN → bốn dòng trong `STL-00203` → một báo có `BNK-000512` **1.845.614 ₫**. Tổng báo có lặp khi JOIN theo dòng. [R, D] |
| 13 | Tách exposure, số tiền hoàn cho khách và số đã ghi sổ. | `ORD-00373`: sổ ghi **922.807 ₫**, thực nhận **1.845.614 ₫**, exposure **−922.807 ₫**. Hoàn **931.000 ₫** cho lần thu sau `TXN-000363`. [R, D] |
| 14 | Giới hạn tìm báo có theo merchant khi đối chiếu chuyển khoản thiếu mã tham chiếu. | `ORD-01319` thuộc `MCH-005`. `BNK-000234` cùng shop, đúng **178.000 ₫**. Loại `BNK-001855` vì thuộc `MCH-037`. [R, D] |

**Nguồn** · [A] Phụ lục A của đề, tr. 8 · [R] `docs/reconciliation-rules.md` · [D] `docs/data-dictionary.md`.
