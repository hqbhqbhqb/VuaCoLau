# Mô hình tài chính v1 (BA-08)

File: `financial_model.xlsx`. Các sheet `CapEx`, `OpEx`, `FTE`, `Benefit` và `Results` chỉ chứa công thức tham chiếu `Inputs`. Lý do sửa `Inputs` ghi ở sheet `Ghi_chu`. Kỳ tính là 3 năm sau go-live, chiết khấu 12%, 1.760 giờ/FTE và adoption 20% / 50% / 80% cho năm 1 / 2 / 3, theo Phụ lục B [Đề]. Tập merchant mục tiêu là 2.000 (S01, theo M07).

## Kết quả 3 kịch bản

Thấp là kịch bản có lợi ích nhỏ nhất và chi phí cao nhất. Lợi ích là của merchant, chi phí là của dự án. Dòng nào phụ thuộc chi phí AI đều ghi rõ là theo kế hoạch hay đo được.

| Chỉ số | Thấp | Cơ sở | Cao |
|---|---:|---:|---:|
| CapEx, năm 0 (triệu đ) | 4.600 | 2.800 | 1.700 |
| OpEx trung bình/năm theo chi phí AI kế hoạch (triệu đ), năm 1 → năm 3 | 4.527 (3.899 → 5.155) | 3.938 (2.943 → 4.932) | 3.763 (2.297 → 5.228) |
| Giờ tiết kiệm/merchant/năm, sau trần | 224 | 277 | 286 |
| FTE tương đương, năm 1 → năm 3 | 51,0 → 204,0 | 63,0 → 252,1 | 65,0 → 260,0 |
| Lợi ích trung bình/năm (triệu đ), năm 3 | 13.780 (22.049) | 27.317 (43.707) | 39.351 (62.961) |
| NPV 12%, 3 năm, chi phí AI đo được (triệu đ) | 15.742 | 48.565 | 73.765 |
| **ROI 3 năm, chi phí AI đo được** | 119% | **376%** | 466% |
| ROI đo được, phép thử 1: người xem hết mọi ca | 119% | 296% | 205% |
| ROI đo được, phép thử 2: 5 ca ngoại lệ trên 100 đơn | −15% | 426% | 897% |
| NPV 12%, 3 năm, chi phí AI kế hoạch (triệu đ) | 16.242 | 50.566 | 79.767 |
| ROI 3 năm, không chiết khấu, chi phí AI kế hoạch | 127% | 461% | 809% |
| Hoàn vốn sau go-live, chi phí AI kế hoạch | 1,3 năm (~16 tháng) | 0,35 năm (~4 tháng) | 0,13 năm (~2 tháng) |
| Số merchant mục tiêu tối thiểu để NPV ≥ 0, chi phí AI kế hoạch | 888 | 282 | 116 |

Hai phép thử tách riêng nhau. Trần giờ chỉ chừa thời gian xem cho khoảng 416 ca mỗi năm ở kịch bản Cơ sở, còn chi phí AI tính cho cả 1.077 ca; phép thử 1 tính người xem đủ 1.077 ca, mỗi ca 5 phút. Các dòng theo chi phí AI đo được (0,087 USD mỗi ca) có công thức ở sheet `Results`, K21–K24. Ở phép thử 2, ROI kịch bản Cơ sở và Cao tăng vì giờ tiết kiệm vẫn gần hoặc bằng trần trong khi chi phí AI giảm theo số ca; NPV vẫn giảm (Cơ sở từ 48,6 xuống 38,8 tỷ đ).

Lợi ích của merchant gồm tiền công đối soát tiết kiệm được (khoảng 84% tổng lợi ích ở kịch bản cơ sở) và tiền merchant giữ lại được. Giá trị cho VPBank (CASA, phí, cho vay) để bằng 0 vì chưa có nguồn, nên model không tính phần này.

## Giả định chính

- **Ba lỗi đã sửa ở `Inputs`:**
  - **D07 (kỳ dữ liệu):** 3,06 tháng, tính từ 01/09 đến 02/12/2026 [Đề tr.2 §4].
  - **Giờ tiết kiệm/merchant/năm:** bị chặn bởi `MIN(phiếu A, 312 × (1 − 5 ÷ phút làm tay))`. Không có trần thì kịch bản cơ sở ra 718 giờ, vượt mức 6 giờ/tuần của Phụ lục B. Nguyên nhân là tỷ lệ 14,96 ca ngoại lệ trên 100 đơn (359 ÷ 2.400; đơn liên quan là 367, tức 15,29%) lấy từ dataset, mà đề ghi dataset cố ý có nhiều ngoại lệ hơn thực tế.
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
  - AI: 3.000 token vào và 3.000 / 2.250 / 1.500 token ra mỗi ca, giá 4 / 20 USD mỗi triệu token (đã đối chiếu trang công khai của Claude ngày 23/12/2026), tỷ giá 27.000 đ/USD (giả định thận trọng, làm tròn lên). Đây là chi phí kế hoạch 0,072 / 0,057 / 0,042 USD mỗi ca, thấp hơn mức đo được. Chi phí AI tính trên số ca chưa chặn trần.
- **Rủi ro:**
  - Ở kịch bản cơ sở, giờ tiết kiệm bằng khoảng 89% thời gian đối soát hiện nay. Mức này cao, dù đã bị trần Phụ lục B chặn.
  - Tiền giữ lại phụ thuộc exposure của dataset, nên cần thay bằng số liệu khi chạy pilot.
  - Mọi chi phí đều chưa có báo giá.

## Đúng 5 số deck/BRD trích (kịch bản cơ sở)

1. **CapEx 2,8 tỷ đ**: `Results!E5`
2. **OpEx 3,9 tỷ đ/năm** (trung bình 3 năm, chi phí AI kế hoạch): `Results!E9`. Slide 9 dùng số theo chi phí AI đo được: 4,8 tỷ đ/năm (4.810 triệu đ)
3. **252 FTE tương đương** tiết kiệm ở năm 3: `Results!E13`
4. **NPV 50,6 tỷ đ** (12%, 3 năm, chi phí AI kế hoạch): `Results!E20`. Slide 9 dùng số theo chi phí AI đo được: 48,6 tỷ đ (`Results!E25`)
5. **ROI 3 năm 461%** theo chi phí AI kế hoạch: `Results!E21`. Tiêu đề slide 9 dùng 376% theo chi phí AI đo được, đi kèm 296% khi người xem hết mọi ca (BRD §7.2)

Kiểm tra: đã tính lại công thức bằng thư viện `formulas` (Python) và ghi giá trị vào file. Kết quả khớp với một phép tính Python độc lập. Riêng 14 công thức thêm ngày 23/12/2026 (`Results` K21–K24, `Inputs` G52–G53) lấy giá trị từ phép tính Python độc lập, rồi đối chiếu bằng một bộ tính công thức khác. Không có lỗi `#REF!`, `#DIV/0!`, `#VALUE!` hay `#NAME?` trong 423 công thức. File bật `fullCalcOnLoad`, nên Excel tính lại khi mở.
