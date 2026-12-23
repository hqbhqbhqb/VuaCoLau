# Mô hình tài chính v1 (BA-08)

File: `financial_model.xlsx`. Các sheet `CapEx`, `OpEx`, `FTE`, `Benefit` và `Results` chỉ chứa công thức tham chiếu `Inputs`. Lý do sửa `Inputs` ghi ở sheet `Ghi_chu`. Kỳ tính là 3 năm sau go-live, chiết khấu 12%, 1.760 giờ/FTE và adoption 20% / 50% / 80% cho năm 1 / 2 / 3, theo Phụ lục B [Đề]. Tập merchant mục tiêu là 2.000 (S01, theo M07).

## Kết quả 3 kịch bản

Thấp là kịch bản có lợi ích nhỏ nhất và chi phí cao nhất.

| Chỉ số | Thấp | Cơ sở | Cao |
|---|---:|---:|---:|
| CapEx, năm 0 (triệu đ) | 4.600 | 2.800 | 1.700 |
| OpEx trung bình/năm (triệu đ), năm 1 → năm 3 | 4.527 (3.899 → 5.155) | 3.938 (2.943 → 4.932) | 3.763 (2.297 → 5.228) |
| Giờ tiết kiệm/merchant/năm, sau trần | 224 | 277 | 286 |
| FTE tương đương, năm 1 → năm 3 | 51,0 → 204,0 | 63,0 → 252,1 | 65,0 → 260,0 |
| Lợi ích trung bình/năm (triệu đ), năm 3 | 13.780 (22.049) | 27.317 (43.707) | 39.351 (62.961) |
| NPV 12%, 3 năm (triệu đ) | 16.242 | 50.566 | 79.767 |
| ROI 3 năm, không chiết khấu | 127% | 461% | 809% |
| Hoàn vốn sau go-live | 1,3 năm (~16 tháng) | 0,35 năm (~4 tháng) | 0,13 năm (~2 tháng) |
| Số merchant mục tiêu tối thiểu để NPV ≥ 0 | 888 | 282 | 116 |

Lợi ích gồm tiền công đối soát tiết kiệm được (khoảng 84% tổng lợi ích ở kịch bản cơ sở) và tiền merchant giữ lại được. Giá trị cho VPBank (CASA, phí, cho vay) để bằng 0 vì chưa có nguồn, nên model không tính phần này.

## Giả định chính

- **Ba lỗi đã sửa ở `Inputs`:**
  - **D07 (kỳ dữ liệu):** 3,06 tháng, tính từ 01/09 đến 02/12/2026 [Đề tr.2 §4].
  - **Giờ tiết kiệm/merchant/năm:** bị chặn bởi `MIN(phiếu A, 312 × (1 − 5 ÷ phút làm tay))`. Không có trần thì kịch bản cơ sở ra 718 giờ, vượt mức 6 giờ/tuần của Phụ lục B. Nguyên nhân là tỷ lệ ngoại lệ 15% lấy từ dataset, mà đề ghi dataset cố ý có nhiều ngoại lệ hơn thực tế.
  - **Adoption:** tính theo năm và dùng chung cho cả 3 kịch bản.
- **Các tham số tạo khác biệt giữa 3 kịch bản:**
  - đơn/tháng 300 / 600 / 1.200 [Giả định];
  - phút làm tay mỗi ca 30 / 45 / 60 [Chuyên gia VPBank 14/12];
  - tỷ lệ thu hồi 50 / 70 / 90% [Giả định];
  - lương kế toán theo WageIndicator 2026 [Thị trường W1];
  - chi phí (A04–A14).
- **Giả định mới về chi phí, đều mang nhãn [Giả định] và có lý do ở `Inputs` dòng 40–51:**
  - Chi phí 1 tháng-người: 60 / 50 / 40 triệu đ.
  - Công xây dựng: 36 / 24 / 18 tháng-người. Công tích hợp: 24 / 18 / 12 tháng-người.
  - Bảo mật và pháp lý: 1.000 / 700 / 500 triệu đ.
  - Hạ tầng: 600 / 480 / 360 triệu đ/năm.
  - Nhân sự vận hành: 4 / 3 / 2 người.
  - AI: 3.000 token vào và 3.000 / 2.250 / 1.500 token ra mỗi ca, giá 4 / 20 USD mỗi triệu token (lấy từ AI_DESIGN §10, chưa đối chiếu trang giá chính thức), tỷ giá 27.000 đ/USD. Chi phí AI tính trên số ca chưa chặn trần, nên cao hơn thực tế.
- **Rủi ro:**
  - Ở kịch bản cơ sở, giờ tiết kiệm bằng khoảng 89% thời gian đối soát hiện nay. Mức này cao, dù đã bị trần Phụ lục B chặn.
  - Tiền giữ lại phụ thuộc exposure của dataset, nên cần thay bằng số liệu khi chạy pilot.
  - Mọi chi phí đều chưa có báo giá.

## Đúng 5 số deck/BRD trích (kịch bản cơ sở)

1. **CapEx 2,8 tỷ đ**: `Results!E5`
2. **OpEx 3,9 tỷ đ/năm** (trung bình 3 năm): `Results!E9`
3. **252 FTE tương đương** tiết kiệm ở năm 3: `Results!E13`
4. **NPV 50,6 tỷ đ** (12%, 3 năm): `Results!E20`
5. **ROI 3 năm 461%** theo chi phí AI kế hoạch: `Results!E21`. Tiêu đề slide 9 dùng 376% theo chi phí AI đo được (BRD §7.2)

Kiểm tra: đã tính lại công thức bằng thư viện `formulas` (Python) và ghi giá trị vào file. Kết quả khớp với một phép tính Python độc lập. Không có lỗi `#REF!`, `#DIV/0!`, `#VALUE!` hay `#NAME?` trong 409 công thức. File bật `fullCalcOnLoad`, nên Excel tính lại khi mở.
