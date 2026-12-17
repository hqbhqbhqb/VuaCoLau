# Dịch vụ thanh toán của VPBank cho merchant (BA-05)

Người soạn: Minh Bùi (BA) · Người duyệt: Duy · Cập nhật: 14/12/2026 · Dùng cho: REC-01 (gợi ý kênh), BRD §5–7, financial_model (BA-07/08), slide 7 "Giá trị cho VPBank"

**Quy tắc của file này**

- Mỗi số có một trong hai nhãn: nguồn có tổ chức + ngày (cột Nguồn, mã S1–S6 ở cuối file), hoặc `[GIẢ ĐỊNH]` kèm lý do.
- **Không dùng phí sandbox** hay phí trong gói dữ liệu cuộc thi. Phí trong hợp đồng của dataset là phí của nhà cung cấp giả lập, không phải phí VPBank.
- Phí trong biểu phí VPBank là **chưa gồm VAT** (S1).
- Agent chỉ **gợi ý** kênh; merchant tự quyết định đăng ký, agent không tự mở hay đổi dịch vụ.

## 1. Tóm tắt 4 dịch vụ

| Dịch vụ | Nhận tiền qua | Hợp với | Phí giao dịch (chưa VAT) | Phí cố định hằng tháng (chưa VAT) | Thời gian tiền về tài khoản |
|---|---|---|---|---|---|
| **MerchantQR** (VietQR, QR quốc tế) | Chuyển khoản/VietQR từ app ngân hàng; thẻ quốc tế quét QR | Hộ kinh doanh bán tại chỗ, bán online nhận chuyển khoản | VietQR Pay 0,3%; VietQR Global 0,6%; thẻ quốc tế qua QR 0,6%–2,2% (thẻ trong nước), 1,5%–3,8% (thẻ nước ngoài) [S1] | Không thấy trong biểu phí [S1] | "Gần như theo thời gian thực" vào tài khoản VND tại VPBank [S3] |
| **POS / SmartPOS** | Quẹt/chạm thẻ trên máy POS | Cửa hàng có doanh số thẻ đều, ≥ 60 triệu/tháng | Thẻ ghi nợ nội địa 0,7%; thẻ quốc tế 1,2%–2,2% (thẻ trong nước), 3,5%–3,8% (thẻ nước ngoài) [S1] | Thuê máy: POS 3G 160.000 đ; SmartPOS 200.000 đ; miễn nếu doanh số qua máy ≥ 60.000.000 đ trong tháng [S1] | `[GIẢ ĐỊNH]` T+1 ngày làm việc (lý do ở §3) |
| **SoftPOS** (Tap2Phone / NEO Accept) | Chạm thẻ/ví điện thoại vào smartphone Android của merchant | Hộ kinh doanh nhỏ, bán lưu động, không muốn thuê máy | Cùng biểu phí thẻ với POS [S1] | Phí duy trì 50.000 đ/softPOS; miễn nếu doanh số qua SoftPOS ≥ 100.000.000 đ trong tháng [S1] | `[GIẢ ĐỊNH]` T+1 ngày làm việc (lý do ở §3) |
| **EcomPay** (cổng thanh toán trực tuyến) | Thẻ nội địa và quốc tế khi khách thanh toán trên website/app | Shop có website riêng | Thẻ ghi nợ nội địa 0,7%; thẻ quốc tế 1,4%–2,2% (thẻ trong nước), 3,5%–3,8% (thẻ nước ngoài) [S1] | Xem §2.4 | `[GIẢ ĐỊNH]` T+1 ngày làm việc (lý do ở §3) |

## 2. Chi tiết biểu phí [S1]

Biểu phí dịch vụ chấp nhận thanh toán của VPBank, hiệu lực từ 01/08/2026. Biểu phí ghi khoảng (ví dụ 1,2%–2,2%) nhưng **không nêu tiêu chí** chọn mức trong khoảng; khi tính toán, dùng cận dưới cho kịch bản cao, cận trên cho kịch bản thấp.

### 2.1 Thẻ qua POS, softPOS

| Loại thẻ | Thẻ phát hành trong lãnh thổ Việt Nam | Thẻ phát hành ngoài lãnh thổ Việt Nam |
|---|---|---|
| Thẻ ghi nợ nội địa | 0,7% | — |
| Thẻ quốc tế (VISA, MasterCard, JCB, UnionPay) | 1,2%–2,2% | 3,5%–3,8% |

Phí vận hành:

- POS 3G do VPBank triển khai: 160.000 đ/tháng; SmartPOS: 200.000 đ/tháng; POS khác: theo quy định từng thời kỳ. Miễn phí thuê POS của tháng nếu tổng giao dịch qua máy ≥ 60.000.000 đ.
- softPOS (Tap to Phone), phí duy trì: ĐVCNTT 50.000 đ/softPOS/tháng. Với trung gian thanh toán/Master Merchant: 50.000 đ (dưới 5.000 ĐVCNTT), 30.000 đ (5.000–10.000), 20.000 đ (trên 10.000). Miễn phí duy trì của tháng nếu tổng giao dịch qua SoftPOS ≥ 100.000.000 đ.

### 2.2 MerchantQR

| Loại | Mức phí |
|---|---|
| VietQR Pay | 0,3% |
| VietQR Global | 0,6% |
| Thẻ quốc tế qua QR, thẻ phát hành trong Việt Nam | 0,6%–2,2% |
| Thẻ quốc tế qua QR, thẻ phát hành ngoài Việt Nam | 1,5%–3,8% |

### 2.3 Thanh toán trực tuyến (EcomPay) – phí theo % giá trị

| Loại thẻ | Thẻ phát hành trong Việt Nam | Thẻ phát hành ngoài Việt Nam |
|---|---|---|
| Thẻ ghi nợ nội địa | 0,7% | — |
| Thẻ quốc tế (VISA, MasterCard, JCB, UnionPay) | 1,4%–2,2% | 3,5%–3,8% |

### 2.4 Thanh toán trực tuyến – phí cố định

- Cổng nội địa: phí xử lý 1.500 đ/giao dịch; phí duy trì hằng tháng và phí tokenization miễn phí.
- Cổng quốc tế, merchant thông thường: phí xử lý 3.000 đ/giao dịch (Cybersource) hoặc 2.500 đ/giao dịch (MPGS); phí duy trì 700.000 đ/MID/tháng; phí tokenization theo bậc từ 1.500 đ xuống 500 đ.
- Cổng quốc tế qua trung gian thanh toán/Master Merchant: 2.500 đ (Cybersource) hoặc 2.000 đ (MPGS) mỗi giao dịch.

### 2.5 Ưu đãi đang hoặc đã chạy (không dùng làm phí cơ sở)

| Ưu đãi | Thời hạn | Nguồn | Dùng thế nào |
|---|---|---|---|
| "Zero Fee" cho merchant đăng ký QR Payment trong năm 2026; trang không ghi mức phí được miễn | 01/01–31/12/2026 | S2 | Chỉ nhắc trong slide; không đưa vào model vì không có số và hết hạn trước khi sản phẩm ra mắt |
| MerchantQR 0% giao dịch nội địa, 0,3% giao dịch khách quốc tế | Đến 26/11/2026 (**đã hết**) | S3 | Không dùng |
| Tap2Phone miễn phí quản lý dịch vụ 1 năm đầu | Ra mắt 06/2024, không ghi ngày kết thúc | S5 | Không dùng |

## 3. Thời gian tiền về: nguồn và giả định

| Dịch vụ | Giá trị dùng | Nhãn | Lý do |
|---|---|---|---|
| MerchantQR (VietQR) | Ngay khi khách chuyển (trong ngày) | [Thị trường] S3 | Bài báo 04/09/2026 viết tiền về "gần như theo thời gian thực". Chưa có văn bản của VPBank nêu cam kết; Q13 đang chờ BTC/VPBank trả lời |
| POS / SmartPOS | T+1 ngày làm việc | `[GIẢ ĐỊNH]` | Không trang VPBank nào đã mở (S1, S4, S5, S6) nêu thời gian ghi có cho ĐVCNTT. Chọn T+1 làm mức thận trọng để so với QR; **cần Minh/Duy xác nhận** trước khi dùng trong REC-01 hay model |
| SoftPOS | T+1 ngày làm việc | `[GIẢ ĐỊNH]` | Như POS: cùng biểu phí thẻ, không có nguồn về thời gian ghi có |
| EcomPay | T+1 ngày làm việc | `[GIẢ ĐỊNH]` | Trang EcomPay (S4) không nêu thời gian ghi có |

Khi VPBank trả lời Q13 hoặc có tài liệu chính thức, thay `[GIẢ ĐỊNH]` bằng nguồn và báo Duy cập nhật REC-01.

## 4. Gợi ý dùng cho REC-01 và BRD

- **Kênh chuyển khoản/QR (phân khúc ADR-002):** MerchantQR có phí thấp nhất trong biểu phí (VietQR Pay 0,3%) và tiền về gần như ngay. Đây là kênh hợp để gợi ý cho hộ kinh doanh đang nhận chuyển khoản không có mã đơn, vì QR động mang mã đơn giúp khớp tự động (giảm TRANSFER_UNMATCHED). Lợi ích khớp mã là suy luận của đội, ghi `[GIẢ ĐỊNH]` khi đưa lên slide.
- **Kênh thẻ tại quầy:** SoftPOS rẻ hơn POS khi doanh số thẻ thấp (50.000 đ so với 160.000–200.000 đ mỗi tháng), miễn phí từ 100 triệu/tháng; POS được miễn phí thuê từ 60 triệu/tháng.
- **COD:** VPBank không có sản phẩm thay COD trong 4 dịch vụ trên. Gợi ý chỉ là cho khách chuyển khoản/QR trước khi giao, nếu hợp với khách của shop; agent chỉ đề xuất.
- **Giá trị cho VPBank (phiếu B, Workshop #2):** cả 4 dịch vụ đưa tiền về tài khoản VPBank, phù hợp ý "tăng CASA" diễn giả VPBank nêu ngày 14/12.

## 5. Nguồn

| Mã | Tổ chức | Tiêu đề | URL | Ngày phát hành | Ngày truy cập |
|---|---|---|---|---|---|
| S1 | VPBank | Biểu phí dịch vụ chấp nhận thanh toán của VPBank (PDF, hiệu lực từ 01/08/2026), đính kèm thông báo "VPBank thông báo cập nhật biểu phí dịch vụ chấp nhận thanh toán" | https://www.vpbank.com.vn/-/media/tin-tuc/2026/BIEU-PHI-CAC-DICH-VU-THANH-TOAN-CHAP-NHAN-THE.pdf · https://www.vpbank.com.vn/tin-tuc/tin-vpbank/2026/vpbank-thong-bao-cap-nhat-bieu-phi-dich-vu-chap-nhan-thanh-toan | 24/07/2026 | 14/12/2026 |
| S2 | VPBank | Một mã QR - Quản lý đa phương thức thanh toán | https://www.vpbank.com.vn/uu-dai/sme/mot-ma-qr-quan-ly-da-phuong-thuc-thanh-toan | 01/01/2026 | 14/12/2026 |
| S3 | Doanh nhân Pháp luật Việt Nam | VPBank SME: Một mã MerchantQR, nhận thanh toán từ tài khoản, thẻ đến ví điện tử | https://doanhnhan.baophapluat.vn/vpbank-sme-mot-ma-merchantqr-nhan-thanh-toan-tu-tai-khoan-the-den-vi-dien-tu.html | 04/09/2026 | 14/12/2026 |
| S4 | VPBank | Gói nâng cao EcomPay - Platinum | https://www.vpbank.com.vn/doanh-nghiep-vua-va-nho/giai-phap-thanh-toan/ecompay | Không ghi | 14/12/2026 |
| S5 | VPBank | VPBank Tap2Phone - Điểm chạm thanh toán trọn vẹn cho mọi hành trình mua hàng | https://www.vpbank.com.vn/tin-tuc/thong-cao-bao-chi/2024/vpbank-tap2phone | 03/06/2024 | 14/12/2026 |
| S6 | VPBank | Giải pháp chấp nhận thanh toán thẻ (POS) | https://www.vpbank.com.vn/doanh-nghiep-vua-va-nho/giai-phap-thanh-toan/pos | Không ghi | 14/12/2026 |

Ghi chú: bài "Máy Mpos là gì?" của VPBank (20/08/2025) có bảng phí thuê POS cũ (ví dụ SmartPOS X990 209.000 đ đã gồm VAT); bảng này có trước biểu phí 01/08/2026 nên không dùng.
