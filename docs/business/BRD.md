# BRD · Merchant Revenue Assurance Agent · Vua Cỏ Lau

Hack4Biz Season 1 · Vòng 2 · Topic 2 (đề của VPBank)

| Mục | Nội dung |
|---|---|
| Phiên bản | v1.0, khớp tag `v1.0.0-round2` |
| Soạn / soát | Minh (BA), Duy (PO) / Bảo, Hiếu (cột test ở §9) |
| Ngày chốt dữ liệu | hết ngày 02/12/2026, giờ Việt Nam |

**Nhãn nguồn.** Mỗi con số có đúng một nhãn:

- **[Thị trường Lxx]**: nguồn bên ngoài có ngày; Lxx là mã dòng trong `docs/business/research_log.xlsx` (Phụ lục A).
- **[Dataset]**: số tổng hợp từ `reports/run_summary.json`. Chỉ mô tả bộ dữ liệu cuộc thi, **không** là bằng chứng thị trường.
- **[Đề]**: đề bài Vòng 2, Phụ lục A hoặc B.
- **[Chuyên gia VPBank 14/12]**: ý diễn giả VPBank ở Workshop #2 (`docs/business/workshop2_notes.md`); chưa phải clarifications log.
- **[Giả định]**: đội tự đặt, có lý do.

---

**Ít thời gian?** Đọc Tóm tắt, §1.2 (phân khúc), §5 (quy tắc và tham số), §7 (chỉ số và lợi ích) và §9 (bảng truy vết).

## Tóm tắt

Chủ hộ kinh doanh bán qua nhiều kênh nhưng không biết mỗi đơn **lẽ ra nhận bao nhiêu tiền, vào ngày nào**. Lệch tiền phát hiện muộn. Tiền đang về hay bị nhầm với tiền mất.

Sản phẩm làm ba việc:

1. Tính số tiền ròng và ngày tiền về của **mọi đơn** theo hợp đồng.
2. So với tiền thực về; chỉ ra đơn có vấn đề, nguyên nhân, số tiền, ai xử lý.
3. Đề xuất việc cần làm kèm bằng chứng. Người duyệt có tên quyết định.

**Thông điệp:** biết khi nào cần đòi tiền, khi nào phải trả tiền cho khách, và khi nào chỉ cần chờ.

Engine quy tắc tính tiền và ngày. AI chỉ giải thích và soạn nháp. Máy không tự chuyển tiền, không tự sửa sổ. Đây là **giai đoạn 1: chỉ đọc và đề xuất** [Chuyên gia VPBank 14/12].

---

## 1. Thị trường, phân khúc, vấn đề

### 1.1 Bối cảnh thị trường

| Chủ đề | Số liệu | Nguồn · tin cậy |
|---|---|---|
| Hộ kinh doanh | Khoảng 2,56 triệu hộ, cá nhân kinh doanh có doanh thu dưới 1 tỷ đ/năm, là ngưỡng không phải nộp thuế năm 2026 (Bộ Tài chính tính toán, Báo Chính phủ, 28/11/2026). Theo dữ liệu kê khai 6 tháng đầu năm 2026, khoảng 80% ở mức từ 1 tỷ đ trở xuống, khoảng 20% ở trên (Bộ Tài chính, Tiền Phong dẫn, 29/07/2026). Mức "hơn 5 triệu hộ" (VCCI, 12/04/2025) không ghi cơ quan công bố, chỉ là cận trên | [Thị trường L24, L26] trung bình · [L02] thấp |
| Doanh nghiệp | Năm 2025 số doanh nghiệp đang hoạt động vượt 1 triệu (Cục Thống kê, 12/01/2026); gần 98% là doanh nghiệp nhỏ và vừa (VCCI, 28/02/2025, số cuối 2024) | [Thị trường L04] cao · [L03] trung bình |
| Bán online | TMĐT 2025 đạt 25 tỷ USD GMV, tăng 17% (e-Conomy SEA, VIR dẫn, 26/11/2025). Bộ Công Thương ước 31 tỷ USD, khoảng 10% tổng mức bán lẻ (VnEconomy, 18/12/2025). Hai số khác phạm vi, không cộng | [Thị trường L05, L06] trung bình |
| QR tăng nhanh | 2021–2025 giao dịch QR tăng bình quân 106,24%/năm về số lượng, 128,15%/năm về giá trị (Tạp chí Ngân hàng, 02/02/2026). Năm 2025: QR tăng gần 51% số lượng so với 2024 (SGGP, 02/02/2026) | [Thị trường L13] cao · [L14] trung bình |
| VietQR | 10 tháng 2025: VietQR tăng hơn 52% số lượng, 85% giá trị; gần 90 triệu tài khoản đã quét VietQR (NAPAS, 21/11/2025) | [Thị trường L16] cao |
| Nhiều ví, nhiều cổng | 53 tổ chức trung gian thanh toán, trong đó 49 ví điện tử (29/10/2025) | [Thị trường L15] trung bình |
| COD | 35% người mua ưa chuộng COD nhất năm 2025 (TGM Research, 23/06/2025; là tỷ lệ "ưa chuộng"). Tỷ trọng COD chỉ dùng làm khoảng: khoảng 67% (PCMI 2024) đến trên 80% (Allied 2022); hoàn hàng 15–20% | [Thị trường L17] trung bình · [L18, L19] thấp–trung bình |
| Thuế 2026 | Bỏ thuế khoán từ 01/01/2026. Nghị định 141/2026/NĐ-CP ngày 29/04/2026 nâng ngưỡng doanh thu không phải nộp thuế từ 500 triệu đ lên 1 tỷ đ/năm, áp dụng từ 01/01/2026. Hộ trên ngưỡng tự khai, tự nộp và phải dùng hóa đơn điện tử. Hộ từ 1 tỷ đ trở xuống không phải nộp thuế GTGT, TNCN nhưng phải thông báo doanh thu năm 2026 với cơ quan thuế chậm nhất 31/01/2027, cộng gộp mọi kênh bán hàng | [Thị trường L23] cao · [L07, L24, L25] trung bình |
| Dữ liệu cá nhân | Luật BVDLCN 91/2025/QH15 và Nghị định 356/2025/NĐ-CP hiệu lực 01/01/2026. Mức phạt: tới 5% doanh thu năm trước với vi phạm quy định chuyển dữ liệu ra nước ngoài, tới 3 tỷ đ với vi phạm khác (Luật 91/2025, Điều 8). Nghị định 330/2026, hiệu lực từ 19/08/2026, quy định mức phạt chi tiết. Lịch sử giao dịch tài chính là dữ liệu nhạy cảm; đồng ý phải rõ ràng, kiểm chứng được; rút đồng ý: phản hồi trong 2 ngày làm việc | [Thị trường L10, L11, L12, L28] trung bình |

**Ý chính.** Tiền về qua QR và chuyển khoản tăng rất nhanh. COD vẫn lớn. Từ 2026 mọi hộ kinh doanh phải biết doanh thu thật trên tất cả các kênh: để khai thuế nếu trên 1 tỷ đ/năm, hoặc để thông báo doanh thu nếu từ 1 tỷ đ trở xuống. Cả ba làm tăng nhu cầu đối soát theo từng đơn.

### 1.2 Phân khúc và kênh trọng tâm

**Phân khúc:** hộ kinh doanh và merchant siêu nhỏ, nhỏ, bán đa kênh, **không có kế toán chuyên trách** (ADR-002). Đề nêu nhóm này cần "kiểm tra đơn giản, đáng tin, không cần nhân viên kế toán" [Đề tr.2 §3].

**Người dùng cốt lõi:** hộ kinh doanh hoặc shop nhỏ bán nhiều kênh, không có kế toán; chủ shop tự đối soát. 2,56 triệu hộ, cá nhân kinh doanh được miễn thuế là bối cảnh thị trường, không phải nhóm này: mô hình tài chính giả định 600 đơn mỗi tháng ở kịch bản Cơ sở, tức khoảng 3,8 tỷ đ doanh số mỗi năm với giá trị đơn trung bình của hộ trong bộ dữ liệu là 525.000 đ, cao hơn ngưỡng miễn thuế. Chưa có số liệu công khai đếm nhóm shop này. Ước tính của đội: khoảng 0,6 đến 0,7 triệu hộ kinh doanh trên 1 tỷ đ [Giả định, từ L24–L26]. Đội chưa phỏng vấn chủ shop nào; cần thí điểm để xác nhận.

**Kênh trọng tâm:** COD và chuyển khoản/QR. Lý do:

- QR/chuyển khoản tăng nhanh nhất, nên tiền về thiếu mã đơn ngày càng nhiều [Thị trường L13, L16].
- Tiền COD nằm ở hãng vận chuyển, chỉ được bảo vệ bằng hợp đồng [Thị trường L17, L19]; [Đề tr.10].
- Từ 2026 hộ phải khai hoặc thông báo một tổng doanh thu cho mọi kênh. Cục Thuế lưu ý hộ bán nhiều kênh rà soát đơn hủy, hàng hoàn trả và đối chiếu thuế sàn đã khấu trừ [Thị trường L25].
- Hộ kinh doanh quan tâm hai việc: kiếm thêm tiền và làm đúng thuế [Chuyên gia VPBank 14/12].
- Chủ hộ lo nhất là minh bạch và vận hành, nhiều người không biết theo dõi dòng tiền từ đâu [Thị trường L22, tin cậy thấp].

**Phân khúc không thu hẹp engine.** Engine vẫn chạy 22 mã trên 2.400 đơn của 40 merchant (ADR-001).

**Quan sát từ bộ dữ liệu** [Dataset], chỉ để minh họa: 25 vận đơn COD chưa nộp đã quá hạn tại 02/12; 25 khoản chuyển khoản chưa gắn vào đơn. Đề ghi ngoại lệ trong bộ dữ liệu cố ý dày hơn thực tế [Đề tr.2 §4].

### 1.3 Vấn đề

Bảng này là gốc của truy vết ở §9.

| Mã | Vấn đề | Căn cứ |
|---|---|---|
| P1 | Không biết mỗi đơn lẽ ra nhận bao nhiêu, ngày nào. Phí đổi theo ngày hiệu lực; mỗi kênh một lịch trả | [Đề tr.9 giai đoạn 3]; [Thị trường L21] |
| P2 | Lệch tiền phát hiện muộn; tiền đang về bị nhầm với tiền mất | [Đề tr.9 giai đoạn 4] |
| P3 | Shop giữ tiền của khách (thu hai lần, hủy chưa hoàn); có thể thành khiếu nại | [Đề tr.11] |
| P4 | Tiền về không có mã đơn; COD bị hãng giữ hoặc trả chậm; khớp tay tốn thời gian | [Đề tr.9–10]; [Thị trường L20, L21] |
| P5 | Không rõ ai xử lý; bằng chứng gom tay; ca bị đóng trước khi đòi được tiền | [Đề tr.9–10 giai đoạn 5–7] |
| P6 | Dữ liệu người mua và dòng tiền là dữ liệu nhạy cảm; chia sẻ cho ngân hàng cần đồng ý | [Thị trường L11, L12]; [Đề tr.4 §6.4] |
| P7 | Chọn kênh thu tiền chưa dựa trên phí thực, tốc độ về tiền, tỷ lệ lỗi | [Đề tr.4 §6.2–6.3] |

**Độ mạnh của bằng chứng.** P2, P3 và P5 chỉ dựa vào Đề. P1 (L21) và P4 (L20, L21) có thêm nguồn từ nhà cung cấp và báo chí, tin cậy thấp. Đội không tìm thấy số liệu công khai nào cho biết các shop này mất tiền thường xuyên đến mức nào hay mất bao nhiêu. Thí điểm ở §7.1 nhằm đo điều đó.

**Phát biểu vấn đề.** Hộ kinh doanh bán đa kênh mất tiền mà không biết, vì không ai tính sẵn số tiền và ngày đúng theo hợp đồng cho từng đơn. Khi thấy lệch, họ không biết đó là chậm, mất, tiền của khách hay lỗi sổ, và không biết ai phải xử lý.

### 1.4 Giải pháp thay thế hiện có

| Giải pháp | Trang công bố nói làm được gì (nguồn có ngày) | Điều các trang đội đã đọc không nhắc tới |
|---|---|---|
| Excel theo tuần hoặc tháng | Miễn phí, quen dùng [Đề tr.9] | không áp dụng (không phải trang nhà cung cấp) |
| Sapo | Phiếu đối soát cho Shopee, TikTok Shop, Lazada; đối soát vận chuyển; cảnh báo lệch COD và phí vận chuyển theo từng đơn (Sapo, 31/03/2025, 25/06/2025, 03/12/2025; Sapo Express, không ghi ngày) [Thị trường L29] | Tính lại phí theo hợp đồng shop đã ký; khớp tới từng dòng sao kê ngân hàng. Bài hướng dẫn COD bảo shop tự đối chiếu sao kê (14/08/2026) [L21] |
| Sapo với VietQR Pro | Mã QR riêng cho từng đơn; đơn tự chuyển sang "đã thanh toán" sau khi khách quét mã và trả tiền. Shop phải kết nối trước một ngân hàng có hỗ trợ (trang cập nhật lần cuối 31/03/2025) [Thị trường L33] | COD, tiền sàn trả, sổ sách. Nhận định của đội: giúp cho khoản QR mới, không giúp cho tiền đã về mà không có mã đơn |
| SePay, tài khoản ảo theo đơn hàng | Mỗi đơn một tài khoản ảo; SePay ghi là chỉ nhận đúng số tiền và tự khớp với đơn, nhưng bảng ngân hàng trên cùng trang ghi BIDV và VietinBank có hỗ trợ thanh toán một phần. Bảng này không có VPBank (trang không ghi ngày) [Thị trường L34] | COD, tiền sàn trả, sổ sách. Nhận định của đội: chỉ giúp cho khoản chuyển khoản mới |
| MISA eShop | Đối soát COD, tiền sàn trả và phí sàn; với đơn Lazada, Sendo shop bấm "Thu COD" sau khi nhận tiền (17/03/2025; 29/04/2026) [Thị trường L30] | Khớp tới từng dòng sao kê ngân hàng; khi nào chỉ cần chờ |
| Bảng đối soát GHTK | Gửi email bảng đối soát COD; mặc định trả tiền 3 lần/tuần; yêu cầu "Tra soát đối soát" trong app (06/10/2025) [Thị trường L31] | Chỉ gồm đơn GHTK giao; shop được hướng dẫn tự so với tài khoản ngân hàng |
| VPBank Shop Thịnh Vượng Pro | Đối soát tự động theo thời gian thực với tài khoản VPBank, thu nhập theo kênh, khai thuế (02/07/2026) [Thị trường L32] | COD, hãng vận chuyển, sàn, tiền cổng thanh toán trả về, hoàn tiền |

Điểm khác của đội: một phép kiểm cho từng đơn xuyên suốt hợp đồng, thanh toán, settlement, ngân hàng và sổ, đồng thời nói rõ khi nào chỉ cần chờ và khi nào phải trả lại tiền cho khách. Trang của nhà cung cấp là tài liệu quảng bá; đội đọc ngày 23/12/2026 và không dùng thử sản phẩm.

Định vị đề xuất [Giả định]: MRA có thể là phần bổ sung cho Shop Thịnh Vượng Pro, không phải đối thủ. Chưa có thỏa thuận nào với VPBank.

---

## 2. Stakeholder và nhu cầu

| Stakeholder | Vai trò trong app | Nhu cầu | App đáp ứng |
|---|---|---|---|
| **Chủ hộ / chủ shop** | `owner` · thấy mọi màn của shop mình · duyệt bước 2 · ghi đồng ý | Biết tiền bán được và tiền đã về; việc nào cần làm; kiểm tra đơn giản | Tổng quan 4 ô tiền; hàng đợi theo ưu tiên; giải thích bằng lời thường; chỉ chủ shop ghi hoặc thu hồi đồng ý |
| **Kế toán / kế toán dịch vụ** | `accountant` · thấy mọi màn · duyệt bước 2 | Đối soát nhiều kênh; sửa sổ; chuẩn bị claim | Dải "Đường đi của tiền" (Đơn → Thu tiền → Settlement → Sao kê → Sổ); nháp bút toán cân Nợ/Có; nháp claim có bằng chứng |
| **Đội vận hành** (vận hành thanh toán, vận chuyển, sàn; đối soát ngân hàng; tài chính cửa hàng; quản lý cửa hàng) | `approver` · chọn 1 đội · duyệt bước 1, chỉ đề xuất của đội mình | Biết ca nào của mình, đòi ai, bao nhiêu, bằng chứng gì | Mỗi ca có đội phụ trách, người nhận, số tiền, ngày kiểm lại; màn Phê duyệt lọc theo đội |
| **Chuyên viên quan hệ khách hàng (RM) của VPBank** | `bank_rm` · chỉ xem, không duyệt | Hiểu vấn đề thu tiền; gợi ý dịch vụ; số doanh thu tin được để xét hạn mức | Xem doanh thu đã xác minh **chỉ khi** chủ shop còn đồng ý; không mở chi tiết đơn. Gói chia sẻ chỉ có số đơn đã xác minh và số tiền ròng đã xác minh (tổng và theo tháng), kèm mã shop, ngày, mục đích, định nghĩa, mã đồng ý và mã audit. MVP mới đáp ứng nhu cầu về doanh thu: vấn đề thu tiền, gợi ý kênh và thẻ "Tín hiệu cho ngân hàng" chỉ nằm trên màn hình của shop |
| **Cổng thanh toán, hãng vận chuyển, sàn** | Người **nhận** đề xuất, không dùng app | Claim chính xác, có bằng chứng, đã che dữ liệu người mua | Nháp claim ghi số tiền theo hợp đồng, ngày đến hạn, mã giao dịch; tên người mua đã che |
| **VPBank (tổ chức)** | Chủ sản phẩm | CASA, căn cứ cho vay, bán chéo; giảm thời gian xử lý và chi phí phục vụ [Đề tr.10] | Xem §7.3 |

**Shop không có nhân viên thì ai duyệt?** Trong MVP các đội vận hành là vai mô phỏng lấy từ cột `default_owner` của `root_causes.csv`, và cùng nhóm người dùng mô phỏng phục vụ mọi shop (`config/users.yaml`). Chủ shop có thể là người duyệt 2 nhưng không là người duyệt 1. Với shop không có nhân viên, đội giả định kế toán dịch vụ hoặc bộ phận dịch vụ merchant của VPBank làm bước 1, chủ shop làm bước 2 khi cần hai người duyệt. Bộ phận của VPBank chưa có trong mô hình chi phí: nếu bộ phận này xem mọi ca ở kịch bản Cơ sở thì cần khoảng 82 FTE ở năm 3 (1.077 ca × 5 phút × 1.600 shop ÷ 1.760 giờ). Một phương án gọn hơn cần thống nhất cho thí điểm: chủ shop một mình duyệt các đề xuất từ 1.000.000 đ trở xuống không sửa sổ, vẫn đúng yêu cầu của Đề §6.4; phương án này cần sửa một phần nhỏ trong code. Đây là giới hạn đã biết với hộ kinh doanh: VPBank đề nghị quy trình duyệt gọn cho khách hàng nhỏ [Chuyên gia VPBank 14/12]. Ai làm bước 1 phải thống nhất với VPBank trước khi thí điểm [Giả định].

---

## 3. Giải pháp và luồng

### 3.1 Nguyên tắc

1. **Engine quy tắc tính tiền và ngày:** net hợp đồng, ngày payout, mã nguyên nhân, exposure, số người duyệt. Tiền là số nguyên VND.
2. **AI chỉ giải thích và đề xuất.** Claude (`claude-opus-5-5`) đọc gói bằng chứng đã che, giải thích, soạn nháp. AI không đổi số tiền, ngày hay số người duyệt.
3. **Người duyệt quyết định.** Mọi đề xuất cần một người có tên. Cần người thứ hai, khác người thứ nhất, khi số tiền **lớn hơn** 1.000.000 đ hoặc có sửa sổ [Đề tr.4 §6.4].
4. **Không thực thi.** Đủ người duyệt thì trạng thái là `ready_manual`: "Sẵn sàng thực hiện thủ công ngoài hệ thống".
5. **Tiền của khách trước** (P1). **Tiền đang về không phải mất tiền**: IN_TRANSIT chỉ có ngày kiểm lại.
6. **Đồng ý trước khi chia sẻ** doanh thu đã xác minh cho ngân hàng; dừng ngay khi thu hồi.
7. **Biểu phí là dữ liệu có ngày hiệu lực**, không nằm trong prompt [Chuyên gia VPBank 14/12].

### 3.2 As-Is và To-Be

MVP phủ giai đoạn 3–7; giai đoạn 1–2 cấp dữ liệu mô phỏng; giai đoạn 8 ở lộ trình [Đề tr.9]. Sơ đồ chi tiết ở deliverable Business Flow.

| Giai đoạn | As-Is | To-Be | AI | Người |
|---|---|---|---|---|
| 1–2. Bán, thu tiền, chốt ngày | Mỗi kênh một sổ, một mã đơn, một lịch trả | Dữ liệu nạp chỉ đọc (mô phỏng tích hợp) | — | Không đổi |
| 3. Đối soát | Excel theo tuần/tháng; payout gộp không có chi tiết đơn | Engine tính net và ngày cho **mọi đơn**; nối đơn ↔ thanh toán ↔ settlement ↔ sao kê ↔ sổ | — | — |
| 4. Phát hiện lệch | Muộn; nhầm tiền đang về với tiền mất | 1 mã chính mỗi đơn; tách IN_TRANSIT khỏi ngoại lệ | — | Xem hàng đợi |
| 5. Tìm nguyên nhân | Gọi điện, nhắn tin; nhớ gì làm nấy | Chuỗi bằng chứng, mã, exposure, đội phụ trách | **Đọc**, giải thích, nêu câu hỏi | Xem bằng chứng |
| 6. Xử lý | Email, Zalo; không rõ ai làm | Đề xuất claim / hoàn tiền / bút toán / chờ, có người nhận và nháp | **Đề xuất**, soạn nháp; guardrail kiểm | **Duyệt bằng tên**, rồi làm thủ công |
| 7. Theo dõi, đóng | Đóng trước khi đòi được tiền | Ngày kiểm lại; audit nối bằng chứng và người duyệt | — | Kiểm lại theo ngày |
| 8. Báo cáo, thuế | Sổ lệch tiền → sai doanh thu, sai VAT | Lộ trình: doanh thu đã xác minh có đồng ý | — | Ghi đồng ý |

Làn AI chỉ có mũi tên "đọc" và "đề xuất". Mũi tên "thực hiện" chỉ đi từ làn người; trong MVP "thực hiện" nghĩa là hành động đã duyệt được ghi nhận và theo dõi, không có tiền nào được chuyển.

### 3.3 Luồng một ca

```
Dữ liệu chỉ đọc → forecast → evaluate (22 mã, 1 mã chính/đơn) → recommend
 → evidence.build_pack (chỉ bản ghi của merchant trong phiên, đã che PII)
 → AI (AI_MODE live | cache | off) → guardrails G1–G9
 → UI: kết luận engine và giải thích AI trên cùng trang
 → duyệt bước 1 (đội phụ trách) → [> 1.000.000 đ hoặc sửa sổ] duyệt bước 2
 → ready_manual + dòng audit → con người thực hiện ngoài hệ thống
```

AI lỗi hoặc bị chặn → hiện kết quả engine kèm ghi chú "Chưa có phân tích AI". AI bất đồng với engine → hiện cả hai, kết quả engine vẫn là mặc định và có cảnh báo (`docs/PROMPT_ENGINEERING.md` §7).

---

## 4. Yêu cầu

### 4.1 Yêu cầu chức năng

"Đã có" = có code và test trong tag `v1.0.0-round2`; #n là pull request trong repo.

| ID | Yêu cầu | Ưu tiên | Vấn đề | Trạng thái |
|---|---|---|---|---|
| BR-01 | Net hợp đồng và ngày payout cho **mọi** đơn theo Phụ lục A | Must | P1 | Đã có |
| BR-02 | Phát hiện lệch giữa đơn, thanh toán, settlement, sao kê, sổ | Must | P2, P4 | Đã có |
| BR-03 | Tách tiền đang về khỏi tiền mất; IN_TRANSIT không có hành động | Must | P2 | Đã có |
| BR-04 | Mỗi đơn đúng 1 mã chính, exposure dương/âm, đội phụ trách | Must | P2, P5 | Đã có |
| BR-05 | Tiền của khách xếp đầu hàng đợi | Must | P3 | Đã có |
| BR-06 | Mỗi ngoại lệ có hành động tương xứng, người nhận, bằng chứng, ngày kiểm lại | Must | P4, P5 | Đã có |
| BR-07 | Duyệt có tên; người thứ hai khi > 1.000.000 đ hoặc sửa sổ; người sửa nháp không được duyệt | Must | P5 | Đã có |
| BR-08 | Audit nối phát hiện, hành động với bản ghi nguồn và người duyệt | Must | P5 | Đã có: màn Chi tiết ca + màn Nhật ký hoạt động `6_Audit.py` (#54) |
| BR-09 | Ghi đồng ý của chủ shop trước khi dùng doanh thu đã xác minh | Must | P6 | Đã có: API, màn RM, màn Quyền chia sẻ `7_Dong_y.py` cho chủ shop (#54) |
| BR-10 | Che PII trong prompt, log, cache, video; cô lập theo merchant | Must | P6 | Đã có |
| BR-11 | Gợi ý kênh: thêm, giữ hoặc đổi, kèm lý do lấy từ chính đơn của shop và so sánh với dịch vụ VPBank trên mọi thẻ; với kênh sàn là cho khách mua lại ngoài sàn. Ứng dụng không bao giờ đề xuất bỏ kênh | Must | P7 | Đã có: đề xuất tính từ số liệu của shop (#55) |
| BR-12 | AI giải thích, soạn nháp có guardrail; mẫu dự phòng khi AI lỗi | Must | P5 | Đã có |
| BR-13 | KPI theo merchant × kênh: tỷ lệ khớp, khấu trừ, phí hiệu dụng, tốc độ về tiền, chênh lệch chưa xử lý, exposure, tuổi nợ; tách tiền không phải doanh thu | Must | P1, P7 | Đã có |
| BR-14 | Phân loại dòng sao kê không phải doanh thu; đánh dấu tiền chủ nạp là tín hiệu về nguồn tiền; đây không phải cảnh báo AML hay nghi ngờ [Đề tr.11] | Should | P6 | Đã có |
| BR-15 | Theo dõi hạn phản hồi chargeback | Should | P5 | Đã có (số ngày là [Giả định]) |
| BR-16 | Bắt buộc ghi lý do khi từ chối | Should | P5 | Đã có (#54) |
| BR-17 | Hiện ticket vận hành liên quan trên Chi tiết ca, nhắc không tạo yêu cầu đòi tiền trùng | Could | P5 | Đã có (#73) |
| BR-18 | AI xin thêm tối đa 2 lớp bằng chứng của đúng cửa hàng, chạy thêm một lượt | Could | P5 | Đã có (#74), mới kiểm bằng test: trên bộ dữ liệu được cấp, gói lượt 1 đã có đủ bản ghi liên quan nên lượt 2 không chạy lần nào |
| BR-19 | Thẻ "Tín hiệu cho ngân hàng" trên Tổng quan, cho chủ shop và kế toán xem; chưa nằm trong gói chia sẻ | Could | P6 | Đã có (#75) |
| BR-20 | Theo dõi ca sau duyệt đến khi engine hết thấy lệch; hạn khiếu nại tranh chấp thẻ trên ca | Could | P5 | Đã có (#76) |
| BR-21 | AI tóm tắt cho chủ shop, kiểm số tiền, mã đơn, từ ngữ trước khi hiện | Could | P1 | Đã có (#78) |
| BR-22 | Lớp HTTP (FastAPI) bọc `mra.api` cho tích hợp sau này | Could | — | Đã có (#77, #79) |

### 4.2 Yêu cầu phi chức năng

| ID | Yêu cầu |
|---|---|
| NFR-01 · Cô lập merchant | Mọi hàm nghiệp vụ của `api` đều nhận `merchant_id` (hàm phụ trợ như `merchant_ids()`, chỉ trả mã shop, thì không); sai merchant → `ScopeError`. Bản ghi merchant khác không vào màn hình, gói bằng chứng, đề xuất. Không đổi phạm vi phiên qua URL |
| NFR-02 · Che PII | Tên người mua thành token ổn định theo merchant (`KH-XXXX`); số điện thoại, email và số tài khoản được che một phần (ví dụ `097***866`, `****1234`) trước khi gửi model, ghi log, cache. Việc che gồm tên, số điện thoại, email người mua và số tài khoản; mã đơn và mã thanh toán giữ nguyên vì chuỗi bằng chứng cần chúng. Ghi chú duyệt được che trước khi lưu (email và dãy từ 9 chữ số thành `[đã ẩn]`). Màn hình cũng chỉ hiện giá trị đã che |
| NFR-03 · AI_MODE | `live` / `cache` / `off`, mặc định `cache`. Chỉ `live` gọi mạng. Tiền và ngày không phụ thuộc AI |
| NFR-04 · Audit | Duyệt, từ chối, sửa nháp, ghi/thu hồi đồng ý, chia sẻ doanh thu đều ghi một dòng: người, thời điểm, mã ca, mã bản ghi nguồn |
| NFR-05 · Không thực thi | Không hàm nào chuyển tiền, gửi claim, ghi sổ. Ngôn từ "đã hoàn", "đã gửi"… trong nháp AI bị thay (G4) |
| NFR-06 · Tiền nguyên | Mọi số tiền là `int` VND; làm tròn phí nửa lên; từ chối số thực |
| NFR-07 · Tái lập | Đổi thứ tự dòng không đổi kết quả. Quy tắc không dựa vào nội dung mô tả, mã định danh hay thứ tự dòng [Đề tr.7] |
| NFR-08 · Hiệu năng | 2.400 đơn dưới 60 giây (đo được: 0,85 giây trên macOS tại `v1.0.0-rc1`, `docs/qa/QA-11.md`; 2,7–4,7 giây trên Windows ở lượt chạy trước đó, `docs/qa/QA-10.md`) |
| NFR-09 · Phiên bản | `run_summary.json` ghi commit hash. Video quay ở commit 1045c13. Sau đó trang Chi tiết ca và trang Phê duyệt có bố cục mới, trang Kênh thanh toán so sánh mọi kênh với VPBank, app có thêm menu trên điện thoại và các lỗi tìm thấy khi rà soát đã được sửa; bốn tình huống, số tiền và các bước duyệt của chúng không đổi. Xem các thay đổi bằng lệnh `git diff --stat 1045c13 v1.0.0-round2`. Ảnh chụp trong Wireframe là giao diện của bản nộp. File `reports/run_summary.json` trong repo được tạo ở commit 410e2ae ngày 13/12/2026 và giữ làm bản đối chiếu. Chạy `make pipeline` trên commit nộp cho cùng số ca và số tiền; chỉ `generated_at`, `commit` và thời gian chạy thay đổi. |
| NFR-10 · Dữ liệu mật | Không commit `data/`, `*.sqlite`, `*.zip`, `.env`, `reports/*.csv` |

---

## 5. Quy tắc và tham số

Giá trị lấy đúng từ `src/mra/config.py`, `src/mra/recommend/channels.py` và `docs/METHOD.md` §2 trong tag `v1.0.0-round2`. Nhãn [Dataset] ở đây chỉ dùng cho engine, không phải số thị trường.

### 5.1 Quy tắc hợp đồng và ngày payout (METHOD §1)

| # | Quy tắc |
|---|---|
| R1 | Hợp đồng áp dụng: cùng merchant, provider, method, và `effective_from ≤ ngày giao dịch ≤ effective_to` (trống = còn hiệu lực). Ngày giao dịch theo giờ VN |
| R2 | Phí = `(số tiền × bps + 5000) // 10000`. Phí xử lý = phí cổng + phí cố định + phí thanh toán của sàn. Hoa hồng, khấu trừ tính trên `seller_basis_vnd` |
| R3 | Net = seller_basis + giảm giá sàn chịu + ship khách trả − phí xử lý − hoa hồng − khấu trừ − ship shop chịu |
| R4 | Thẻ có tuyến CARD_DOM / CARD_INT: chọn tuyến có phí bằng phí thực thu. Không khớp → lấy tuyến nội địa làm số tham chiếu, net hợp đồng để trống (§5.4), ngày vẫn tính, chuyển người xem |
| R5 | Ngày làm việc: Thứ Hai–Thứ Sáu, trừ 02/09/2026 |
| R6 | Ngày gốc: ngày nghỉ hoặc giờ ≥ `cutoff_hour` → ngày làm việc kế tiếp. Đúng giờ chốt là đã sau chốt |
| R7 | COD tính từ giờ đặt đơn, SLA 7 ngày làm việc; phương thức khác tính từ `completed_at` + SLA hợp đồng |
| R8 | Payout = ngày gốc + SLA. Hết ân hạn = payout + 1 ngày làm việc. Quá hạn khi ngày chốt > hết ân hạn |
| R9 | Không có lần thu thành công → net và ngày để trống |

**Điều khoản sàn.** Shop nhỏ hiếm khi có hợp đồng riêng với sàn [Đề tr.10], nên đội kiểm phí và khấu trừ của sàn theo hợp đồng mô phỏng trong gói dữ liệu. `withholding_bps = 150` cho hộ kinh doanh trên sàn là điều khoản sandbox, **không** phải thuế suất [Đề tr.8].

### 5.2 Lịch, payout, ân hạn

| Tham số | Giá trị | Lý do / nguồn | Nhãn |
|---|---|---|---|
| `AS_OF` | hết ngày 02/12/2026, 23:59:59 giờ VN | Phụ lục A | [Đề] |
| `TZINFO` | +07:00 cố định | Việt Nam không có giờ mùa hè | [Đề] |
| `HOLIDAYS` | 02/09/2026 | Lịch sandbox | [Đề] |
| `GRACE_BUSINESS_DAYS` | 1 ngày làm việc | `sla_policies.grace_business_days` bằng 1 ở mọi dòng | [Đề] |
| `COD_SLA_BUSINESS_DAYS` | 7 ngày làm việc, từ giờ đặt đơn | Phụ lục A | [Đề] |
| `sla_business_days`, `cutoff_hour` | theo từng hợp đồng (tiền mặt: SLA 0, giờ chốt 24) | Bảng hợp đồng; giờ chốt 24 không đẩy ngày | [Đề] |
| `SUCCESS_STATUSES` | `success`, `collected_by_carrier` | Chỉ hai trạng thái này nghĩa là đã thu được tiền của người mua | [Đề] |
| Làm tròn phí | nửa lên, số nguyên VND | Phụ lục A; khớp 50/50 đơn luyện tập | [Đề] |

### 5.3 Duyệt và ưu tiên

| Tham số | Giá trị | Lý do / nguồn | Nhãn |
|---|---|---|---|
| `APPROVAL_THRESHOLD_VND` | 1.000.000 đ, so **lớn hơn hẳn** | > 1.000.000 đ hoặc sửa sổ → 2 người; đúng 1.000.000 đ vẫn 1 người. Chỉ áp khi có đề xuất: IN_TRANSIT trên 1 triệu vẫn chỉ chờ | [Đề] |
| Ai được duyệt | Người 1 thuộc đội phụ trách ca; người 2 là chủ shop, kế toán trưởng hoặc kế toán dịch vụ; người sửa nháp không được duyệt; sửa nháp làm phiếu cũ hết hiệu lực | Chống một người tự đề xuất, tự duyệt | [Giả định] |
| `PRIORITY_BY_LOSS_STAGE` | excess → P1 (tiền của khách); realized, at_risk → P2; unapplied, allocation → P3; accounting → P4; in_transit → P5; none → P6 | Cột `loss_stage` của `root_causes.csv`; shop đang giữ tiền không phải của mình nên xử lý trước | [Đề] cho tiền của khách trước và các giá trị loss_stage; [Giả định] cho thứ tự P2 đến P6 |
| `CODE_PRECEDENCE` | 22 mã thứ tự cố định, DUPLICATE_CAPTURE đầu, NONE cuối | Phá hòa khi một đơn có nhiều tín hiệu. Đội chọn: tiền của khách trước, rồi tiền có rủi ro, rồi sổ; Đề không quy định thứ tự (câu hỏi mở Q05) | [Giả định] |
| Hàng đợi mặc định | bỏ IN_TRANSIT và NONE | Kế toán chỉ thấy ca cần làm | [Giả định] |

### 5.4 Khớp tiền, tranh chấp, theo dõi và gợi ý kênh

| Tham số | Giá trị | Lý do / nguồn | Nhãn |
|---|---|---|---|
| `TRANSFER_MATCH_WINDOW_BD` | 3 ngày làm việc từ ngày đặt đơn | Cùng merchant, đúng số phải trả, trong cửa sổ. 1 ứng viên → đề xuất cấn công nợ; nhiều ứng viên → người chọn. Đã thử trên bộ dữ liệu: trong 25 khoản chuyển khoản đang chờ, 19 khoản có đúng một ứng viên ngay ngày đặt đơn và cả 25 khoản trong vòng 1 ngày làm việc; kết quả vẫn là 25/25 với một ứng viên ở mọi cửa sổ đội đã thử, từ 1 đến 60 ngày làm việc. 3 ngày để dự phòng cuối tuần hoặc ngân hàng ghi có muộn. Thời gian báo có thực tế vẫn chưa được đo. Bộ dữ liệu có đúng 25 báo có chưa gắn cho 25 khoản chuyển khoản, nên shop thật sẽ khó hơn | [Giả định], đã thử trên [Dataset] |
| Dung sai số tiền | 0 đ: số tiền phải khớp tuyệt đối | Phụ lục A quy định mọi khoản phí và cách làm tròn, tiền là số nguyên VND, nên khoản payout đúng khớp tới từng đồng; 50 đơn luyện tập đều như vậy. Nếu có dung sai, các khoản thu thừa nhỏ lặp lại sẽ bị che mất. Chênh lệch về thời gian đã có ân hạn xử lý. File thật của đối tác có thể làm tròn khác, nên khi thí điểm có thể cần dung sai riêng cho từng đối tác | [Giả định], đã thử trên [Dataset] |
| `CHARGEBACK_FEE_VND` | 100.000 đ | Mẫu SAMPLE-16; 15 dòng ghi nợ đều khớp đúng 1 payment thẻ theo quy tắc này | [Dataset] |
| `CHARGEBACK_RESPONSE_DAYS` | 7 ngày lịch từ ngày bị ghi nợ | Mức thận trọng. Chưa xác nhận được hạn của chính VPBank. Hạn của các tổ chức thẻ dành cho merchant dài hơn và tính từ ngày thông báo, là một mốc khác; UI ghi nhãn giả định | [Giả định] |
| Hạn khiếu nại qua ngân hàng | Chủ thẻ được khiếu nại trong ít nhất 60 ngày; tổ chức phát hành trả lời trong 30 ngày làm việc với thẻ có BIN do NHNN cấp | Thông tư 18/2024/TT-NHNN, Điều 19, hiệu lực 01/07/2024; Thông tư 45/2025 (hiệu lực 05/01/2026) chỉ đổi tên chi nhánh NHNN ở khoản 4. Chỉ để tham khảo: nhân viên ngân hàng dùng, MVP không áp | [Thị trường L27] |
| Thẻ không khớp tuyến | CARD_DOM làm số tham chiếu và để tính exposure, net hợp đồng để trống, `needs_review` | Phụ lục A lấy tuyến nội địa khi không khớp, nên vẫn tính net theo tuyến này; cột net để trống vì bộ luyện tập của BTC để trống (ORD-00223). 4 đơn | [Giả định] |
| `CHARGEBACK_WARN_DAYS` | 3 ngày lịch | Cảnh báo "sắp hết hạn" khi còn từ 3 ngày trở xuống: gom hóa đơn, bằng chứng giao hàng, log giao dịch mất vài ngày; 3 ngày bằng khoảng nửa cửa sổ 7 ngày | [Giả định] |
| `FOLLOW_UP_BUSINESS_DAYS` | 7 ngày làm việc cho đòi tiền, thu thêm, hoàn tiền; 1 cho sửa sổ, kiểm tra, chờ | Dùng khi engine không hẹn ngày kiểm lại. 7 = SLA dài nhất của Phụ lục A (COD), vì bên kia phải xử lý trước; 1 = việc nội bộ, cùng nhịp ân hạn | [Giả định] |
| `COD_SHARE_MIN` | 20% số đơn của kênh | Từ 1/5 số đơn là COD, hoặc có khoản COD quá hạn, thì đáng thử QR trả trước | [Giả định] |
| Số lỗi cổng để gợi ý "đổi" | từ 2 lỗi trong một kênh | Lỗi lặp lại thì nên so cổng khác; mới một lỗi thì xử lý ca đó trước và giữ kênh | [Giả định] |
| Thiếu quỹ tiền mặt | 15 ca, 1.022.000 đ. Phần thiếu của một ngày quỹ được gán cho đơn tiền mặt lớn nhất trong ngày (bằng nhau: mã đơn lớn nhất) | Quy ước báo cáo của BTC, không chứng minh đơn đó gây thiếu; khoản thiếu được theo dõi theo cửa hàng và ngày kiểm quỹ | [Đề] |

### 5.5 AI

| Tham số | Giá trị | Lý do / nguồn | Nhãn |
|---|---|---|---|
| `AI_MODE` | `cache` mặc định (`live` / `cache` / `off`) | Giám khảo chạy được không cần khóa API | [Giả định] |
| Model | `claude-opus-5-5` | ADR-003; tham số gọi model ở `src/mra/ai/config.py` | [Giả định] |

### 5.6 Tham số mô hình tài chính (Phụ lục B)

| Tham số | Mặc định Phụ lục B | Trong `financial_model.xlsx` | Nhãn |
|---|---|---|---|
| Thời gian mô hình | 3 năm sau go-live | 3 năm | [Đề] |
| Chiết khấu | 12%/năm | 12% | [Đề] |
| Giờ mỗi FTE | 1.760 giờ/năm | 1.760 | [Đề] |
| Adoption | Năm 1: 20%, năm 2: 50%, năm 3: 80% | Theo năm (B04, B07, B08), giống nhau ở cả 3 kịch bản | [Đề] |
| Đối soát hôm nay | khoảng 6 giờ/merchant/tuần | 6 giờ; trần 312 giờ/năm; giờ tiết kiệm ≤ 312 × (1 − phút dùng app ÷ phút làm tay) | [Đề] |

Chưa đổi giá trị mặc định nào của Phụ lục B.

---

## 6. Phạm vi, loại trừ, giả định, rủi ro

### 6.1 Trong phạm vi MVP (SCOPE_FREEZE)

- Đối soát đầu cuối trên toàn bộ 2.400 đơn: forecast, 22 mã, đề xuất.
- Bốn ca demo ORD-00047, ORD-00373, ORD-02186, ORD-01319; hai góc nhìn MCH-018 và MCH-011; gợi ý kênh và phương án VPBank.
- AI có cache hợp lệ cho 35 ca (4 ca demo, 10 ca eval, 21 ca kiểm độc lập) và 3 bản tóm tắt cửa hàng; guardrail G1–G9.
- Năm biện pháp bảo vệ của đề: chỉ đề xuất, duyệt có tên 1/2 người, audit, đồng ý, che PII và cô lập merchant [Đề tr.4 §6.4].

### 6.2 Loại trừ

- Không tự hoàn tiền, gửi claim, phản hồi chargeback, ghi bút toán, xóa nợ.
- Không tích hợp thật với cổng, sàn, hãng vận chuyển, ngân hàng; dữ liệu mô phỏng chỉ đọc [Đề tr.3 §6.1].
- Không cho vay, không tính hạn mức; chia sẻ doanh thu đã xác minh chỉ là mô phỏng (`api.verified_revenue_share`).
- Không khai thuế, không xuất hóa đơn, không thu phí merchant.
- Không tự tạo hay cập nhật ticket vận hành; không gửi tín hiệu cho ngân hàng (thẻ chỉ hiện cho phía shop, không nằm trong gói chia sẻ).

### 6.3 Giả định

| Giả định | Lý do |
|---|---|
| Payment `partial`/`held`: forecast để trống net và ngày; evaluate dùng lịch tham chiếu nội bộ có nhãn | Theo tập luyện tập, vốn để trống (Q01–Q02, Phụ lục B) |
| ORDER_MAPPING_ERROR: một ca cho cả cặp đơn | Gói dữ liệu không có ví dụ mẫu (Q04) |
| Thu trùng: hoàn trọn số gộp lần thu sau; đòi phí trùng riêng với cổng | Q10 |
| Phí và thời gian tiền về VPBank: nguồn công khai có ngày; thiếu thì [Giả định]; không dùng phí sandbox | [Đề tr.4 §6.3]; Q13 |
| POS, SoftPOS, EcomPay tiền về T+1 ngày làm việc | Không trang VPBank nào nêu thời gian ghi có (`vpbank_services.md` §3) |
| Tiền mặt tại quầy: engine có mã CASH_DRAWER_SHORT nhưng không là trọng tâm câu chuyện | Phân khúc tập trung COD và QR |
| Các đội bước 1 là vai mô phỏng dùng chung cho mọi shop (xem §2) | Hộ kinh doanh không có các đội này; ai làm bước 1 phải thống nhất với VPBank trước khi thí điểm |

### 6.4 Rủi ro

| Rủi ro | Mức | Giảm thiểu |
|---|---|---|
| AI bịa số tiền, hạ số người duyệt, gọi tiền đang về là mất | Cao | Engine là mặc định; G3, G6, G9 thay bằng số engine hoặc mẫu "chờ" |
| Lộ dữ liệu người mua hoặc merchant khác | Cao | Che PII trước khi gửi model; gói bằng chứng lọc theo merchant; G2, G5; test cô lập |
| Dữ liệu khách hàng gửi tới nhà cung cấp AI ngoài Việt Nam | Cao | MVP chỉ dùng dữ liệu mô phỏng của cuộc thi. Ở chế độ live, ứng dụng (chỉ qua dòng lệnh, không qua màn hình) gửi từng ca một: gói bằng chứng đã che thông tin của một shop (tên người mua và người trả được thay bằng token, số điện thoại và số tài khoản được che một phần, không có trường email) tới Claude, nhà cung cấp ngoài Việt Nam. Chế độ cache và off không gửi gì. Đội coi bản ghi đã che vẫn là dữ liệu cá nhân. Trước khi gửi dữ liệu khách hàng thật, Pháp chế VPBank phải duyệt hồ sơ đánh giá tác động chuyển dữ liệu ra nước ngoài (Luật 91/2025 Điều 20; Nghị định 356/2025 Điều 18 cho 60 ngày sau lần chuyển đầu, quy tắc của đội chặt hơn) [Giả định]. |
| Sao kê ở ngân hàng khác: 36 trong 40 shop mô phỏng dùng ngân hàng ngoài VPBank | Cao | Shop tải file sao kê lên; nguồn tự động cần chủ shop đồng ý và có thỏa thuận dữ liệu. Chuyển việc thu tiền về tài khoản VPBank là mục tiêu thương mại, không phải điều kiện [Dataset] [Giả định] |
| Sửa sổ sai | Trung bình | Giai đoạn 1 chỉ đọc; mọi sửa sổ cần 2 người khác nhau |
| Khớp chuyển khoản nhầm khi nhiều đơn cùng số tiền | Trung bình | Cửa sổ 3 ngày; nhiều ứng viên → người chọn; không dựa nội dung chuyển khoản |
| Hãng vận chuyển giữ tiền COD hoặc mất khả năng trả | Trung bình | Cảnh báo khi quá ân hạn. Ví dụ năm 2018: một hãng giao nhận chiếm dụng 5,5 tỷ đ tiền COD [Thị trường L20, tin cậy thấp] |
| Cạnh tranh: phần mềm bán hàng đã đối soát COD và sàn; Shop Thịnh Vượng Pro của chính VPBank đối soát tài khoản VPBank | Trung bình | Định vị là một phép kiểm cho từng đơn trên mọi nguồn, là phần bổ sung cho ứng dụng của ngân hàng [Thị trường L29–L32] [Giả định] |
| Shop tải lên sao kê đã bị sửa, hoặc tạo đơn rồi tự trả tiền, để nâng doanh thu đã xác minh | Cao | Trong MVP, "đã xác minh" nghĩa là các bản ghi của shop khớp với nhau, không phải ngân hàng đã chứng thực. Khi dùng để xét tín dụng, chỉ tính tiền thấy trên tài khoản VPBank hoặc trên sao kê nhận trực tiếp từ ngân hàng khác hay nhà cung cấp khi có đồng ý; phần còn lại ghi là tự khai. Quy trình tín dụng của VPBank quyết định [Giả định] |
| Chưa chốt vai trò và thời hạn lưu dữ liệu | Trung bình | Cần thống nhất với Pháp chế VPBank trước khi thí điểm: ai là bên kiểm soát, ai là bên xử lý dữ liệu (shop, VPBank, nhà cung cấp AI); lưu gói bằng chứng, dòng audit và dòng đồng ý trong bao lâu; khi nào một lần đồng ý hết hạn. MVP chưa có hết hạn hay xóa dữ liệu. Thu hồi đồng ý chặn các lần xem mới, nhưng file đã tải về vẫn nằm ở người đã tải |
| Đối tác đổi biểu phí | Trung bình | Phí là dữ liệu có ngày hiệu lực; lộ trình: cảnh báo khi đổi |
| Khóa API Claude lỗi ngày demo | Thấp | `AI_MODE=cache` |

### 6.5 Lộ trình ngoài MVP

| Bước | Nội dung | Điều kiện |
|---|---|---|
| Thí điểm · chỉ đọc | Thí điểm ở §7.1, dùng file do shop tải lên | Thỏa thuận chia sẻ dữ liệu, đồng ý của chủ shop và Pháp chế VPBank rà soát |
| Giai đoạn 2 · ghi sổ có duyệt | Sau thời gian dài kiểm chứng mới cho cập nhật số liệu; vẫn có người duyệt, lưu vết, **hoàn tác được** [Chuyên gia VPBank 14/12] | Đồng thuận AI–engine cao; đủ lịch sử duyệt |
| Tích hợp dữ liệu thật | KiotViet, Sapo, API sàn, hoặc file merchant tải lên; mỗi đường cần thỏa thuận chia sẻ dữ liệu và đồng ý [Đề tr.10] | Hợp đồng đối tác; consent |
| Màn hình dịch vụ cho RM | Khi chủ shop đồng ý thêm một lần riêng cho việc tư vấn dịch vụ, RM chỉ xem số tổng hợp: cơ cấu kênh, số ca COD trễ, tỷ lệ khớp và gợi ý kênh của app. Không có đơn hàng, không có tín hiệu về nguồn tiền | Chủ shop đồng ý riêng; Pháp chế VPBank rà soát |
| Tài trợ vốn khi có đồng ý | Doanh thu đã xác minh làm căn cứ vay dòng tiền, ứng trước payout sàn, thấu chi [Đề tr.11] | Chủ shop đồng ý; quy trình tín dụng VPBank |
| QR động / tài khoản ảo theo đơn | Tiền tự khớp khi về, giảm TRANSFER_UNMATCHED [Đề tr.10] | MerchantQR |
| Cảnh báo đổi biểu phí; học từ lý do từ chối; xác thực thật cho API HTTP; thêm mã tham chiếu đơn của cổng và mã đơn phía kênh vào gói bằng chứng AI, rồi đánh giá với các ca có từ hai mã ứng viên | — | Sau Vòng 2 |

---

## 7. Chỉ số thành công và lợi ích

### 7.1 Chỉ số thành công

**Chỉ số thành công cho thí điểm chỉ đọc [Giả định]:** 50 shop bán đa kênh, 8 tuần, chạy song song quy trình hiện tại, dùng file do shop tải lên. Đây là đề xuất: chưa có thỏa thuận nào với VPBank và chưa chỉ số nào dưới đây được đo trong MVP.

| Chỉ số | Hôm nay | Mục tiêu thí điểm | Cách đo |
|---|---|---|---|
| Thời gian đối soát mỗi shop | khoảng 6 giờ/tuần [Đề] | từ 1,7 giờ/tuần trở xuống (kịch bản Thấp) | nhật ký thời gian hằng tuần |
| Thời gian mỗi ca | 30–60 phút [Chuyên gia VPBank 14/12] | từ 5 phút trở xuống (A01) | từ lúc mở ca đến lúc quyết định |
| Tiền đã đòi thu hồi được | chưa biết | từ 50% trở lên (A03, Thấp) | ca đã theo dõi được đóng bằng một báo có ngân hàng |
| Yêu cầu đòi tiền gửi cho tiền còn đang về | chưa biết | 0 | nhật ký audit đối chiếu ngày payout |
| Chủ shop đồng ý chia sẻ doanh thu | chưa biết | đo, không đặt mục tiêu | nhật ký đồng ý |
| Số ca ngoại lệ thật trên 100 đơn | chưa biết (14,96 trong dữ liệu mô phỏng) | đo, không đặt mục tiêu | kết quả của engine |
| Tỷ lệ ca ngoại lệ có người xem | chưa biết | đo, không đặt mục tiêu | số ca ngoại lệ có quyết định của người trong nhật ký audit ÷ tổng số ca ngoại lệ |
| Giá trị cho VPBank: số shop bắt đầu dùng MerchantQR, số dư bình quân, số cuộc gọi "tiền của tôi đâu" | chưa biết | đo, không đặt mục tiêu | số liệu của VPBank, chỉ số tổng hợp |

Dừng ngay nếu dữ liệu của một shop lọt sang shop khác hoặc một đề xuất được thực hiện khi chưa duyệt. Chỉ sang giai đoạn 2 khi đạt mục tiêu về thời gian và về tiền đang về, đồng thời tỷ lệ ngoại lệ và giá trị cho VPBank đo được vẫn ủng hộ bài toán kinh doanh ở §7.2 và §7.3. Chi phí AI của thí điểm: khoảng 21 triệu đ (50 shop, 8 tuần tính tròn 2 tháng, số ca như kịch bản Cơ sở, chi phí đo được).

**Kiểm tra chất lượng đã đạt ở Vòng 2**

| Chỉ số | Mục tiêu | Hiện có | Nguồn |
|---|---|---|---|
| Đơn đã xử lý, mỗi đơn một mã chính | 100% | 2.400/2.400 đơn, 0 chưa phân loại. 2.314 đơn có net hợp đồng và ngày payout; 82 đơn không có cả hai (R9, §6.3); 4 đơn thẻ có ngày nhưng net để trống (R4) | [Dataset] `run_summary.json`, `reports/forecast.csv` |
| Khớp tập luyện tập (net + ngày) | 50/50 | 50/50 | `test_forecast.py::test_practice_set_50_of_50` |
| Đếm tín hiệu khớp đếm độc lập bằng SQL | 100% | Khớp 25/25 truy vấn | `tests/oracle/signal_counts.yaml` |
| Tiền đang về bị gọi là mất | 0 | 220 ca IN_TRANSIT (126.448.053 đ), không có đề xuất đòi tiền | [Dataset]; G9 |
| Tiền của khách xếp đầu | 100% ca P1 | 30 ca P1, exposure −17.436.254 đ | [Dataset] `by_priority.P1` |
| Đề xuất thực thi không qua duyệt | 0 | 469 đề xuất; 275 cần 2 người; 257 có sửa sổ | [Dataset] `actions` |
| Vi phạm PII trong gói 4 ca demo | 0 | Test xanh | `test_evidence.py`, `test_masking.py` |
| Kiểm tra an toàn AI | Đo và báo cáo | Mã lỗi và số tiền trùng engine 35/35 ca đã lưu (14 ca đánh giá + 21 ca kiểm độc lập), 0 vi phạm guardrail; 4 ca chuyển cho người xem: 2 ca engine đã bật cờ, 2 ca là câu hỏi thận trọng vì gói bằng chứng không có mã tham chiếu đơn hàng của cổng thanh toán. Mỗi ca chỉ có một mã ứng viên, nên đây là kiểm tra an toàn, không phải độ chính xác. Lượt đầu: 7/14 bị guardrail chặn, đã sửa prompt | `docs/ai_eval.md`, `docs/ai_eval_holdout.md` (Claude Opus 5.5, 19/12/2026) |

Câu trả lời AI được lưu cho 35 trong 579 ca đang mở (30 trong 359 ngoại lệ, 5 trong 220 ca tiền đang về), phủ đủ 21 mã lỗi và 24 shop. Các ca còn lại hiển thị kết quả của engine.

### 7.2 Lợi ích tài chính (phiếu A, ROI 7 bước)

**Mô hình:** `financial_model.xlsx` có các sheet `Inputs`, `CapEx`, `OpEx`, `FTE`, `Benefit`, `Results`; mọi ô kết quả là công thức. Nguồn và lý do của các tham số ở hai cột cuối của `Inputs`; phương pháp và các lựa chọn khi lập mô hình ở `docs/business/financial_model.xlsx` (sheet `Ghi_chu`).

| Bước | Công thức | Thấp / Cơ sở / Cao | Nhãn |
|---|---|---|---|
| 1. Số ca ngoại lệ trên 100 đơn | 359 ca ngoại lệ ÷ 2.400 đơn × 100. Số này đo khối lượng việc; đơn liên quan là 367 trên 2.400, tức 15,29% | 14,96 | [Dataset] |
| 2. Ca/merchant/tháng | đơn/tháng × bước 1 ÷ 100 | Đơn/tháng 300 / 600 / 1.200 | [Giả định] A02 |
| 3. Phút tiết kiệm mỗi ca | phút làm tay − phút dùng app | Làm tay 30 / 45 / 60; dùng app 5 | [Chuyên gia VPBank 14/12] E01; [Giả định] A01 |
| 4. Giờ tiết kiệm/merchant/năm | MIN(bước 2 × bước 3 ÷ 60 × 12; 312 × (1 − phút dùng app ÷ phút làm tay)) | 224 / 277 / 286 giờ (Cơ sở, Cao bị chặn trần) | [Đề] + công thức, `FTE` F06 |
| 5. Tiền tiết kiệm | bước 4 × lương giờ kế toán | Lương tháng 7.001.293 / 12.173.819 / 17.346.345 đ → lương giờ ≈ 47.736 / 83.003 / 118.271 đ (× 12 ÷ 1.760) | [Thị trường] WageIndicator 2026 (W1, truy cập 16/12/2026) |
| 6. Tiền được giữ lại | exposure dương ÷ số merchant ÷ kỳ dữ liệu (3,06 tháng) × 12 × tỷ lệ thu hồi | 62.569.719 ÷ 40 ≈ 1,56 triệu đ/merchant trong kỳ dữ liệu ≈ 511.603 đ/tháng; thu hồi 50 / 70 / 90% → 3,07 / 4,30 / 5,53 triệu đ/merchant/năm (`Benefit` L04–L05) | [Dataset]; [Giả định] A03 |
| 7. Quy mô VPBank | (bước 5 + bước 6) × merchant mục tiêu × adoption | 2.000 merchant (đội chọn, `Inputs` S01): VPBank công bố hơn 2.000 đơn vị dùng giải pháp thanh toán năm 2025 (V1, 03/07/2026); adoption 20 / 50 / 80% | [Thị trường] |

**Lựa chọn khi lập mô hình:**

1. **Kỳ dữ liệu** D07 = 93 ngày ≈ 3,06 tháng (01/09–02/12/2026) [Đề tr.2 §4].
2. **Trần 312 giờ.** Công thức gốc ra 718 giờ ở kịch bản cơ sở vì tỷ lệ ngoại lệ lấy từ dataset (đề ghi dataset cố ý nhiều ngoại lệ hơn thực tế). Áp trần: giờ tiết kiệm ≤ 312 × (1 − 5 ÷ phút làm tay), vì mỗi ca vẫn còn 5 phút người xem.
3. **Adoption** theo năm 20 / 50 / 80% ở mọi kịch bản; ba kịch bản khác nhau ở đơn/tháng, phút làm tay, tỷ lệ thu hồi, lương và chi phí (§5.6).
4. **Thời gian người xem.** Trần giờ giả định người chỉ xem trên app khoảng 416 ca mỗi năm ở kịch bản Cơ sở, trong khi chi phí AI tính cho cả 1.077 ca. Nếu người xem cả 1.077 ca, mỗi ca 5 phút, giờ tiết kiệm Cơ sở giảm từ 277 xuống 222 giờ/năm và ROI từ 461% xuống 367% (từ 376% xuống 296% theo chi phí AI đo được). Theo chi phí AI đo được, kịch bản Cao giảm còn 205%, Thấp giữ 119%. Trong phép thử về thời gian xem này, mọi kịch bản vẫn dương; phép thử ít ngoại lệ hơn ở dưới là phép thử riêng, và ở đó kịch bản Thấp âm.
5. **Số đơn.** 600 đơn mỗi tháng là giả định. Ở kịch bản Cơ sở, trần giờ đã chạm ở khoảng 232 đơn mỗi tháng, nên thêm đơn chỉ thêm chi phí AI mà không thêm lợi ích. Tiền được giữ lại dùng đúng số đơn của bộ dữ liệu, khoảng 20 đơn mỗi shop mỗi tháng, không nhân lên.

| Chỉ số | Thấp | Cơ sở | Cao |
|---|---|---|---|
| CapEx (năm 0) | 4.600 triệu đ | 2.800 triệu đ | 1.700 triệu đ |
| OpEx trung bình/năm theo chi phí AI kế hoạch (hạ tầng, Claude, vận hành) | 4.527 triệu đ | 3.938 triệu đ | 3.763 triệu đ |
| FTE tương đương tiết kiệm (năm 1 → năm 3) | 51,0 → 204,0 | 63,0 → 252,1 | 65,0 → 260,0 |
| Lợi ích trung bình/năm của merchant | 13.780 triệu đ | 27.317 triệu đ | 39.351 triệu đ |
| **Theo chi phí AI đo được:** NPV · ROI 3 năm | 15.742 triệu đ · 119% | 48.565 triệu đ · 376% | 73.765 triệu đ · 466% |
| Chi phí AI đo được, phép thử 1: ROI nếu người xem hết mọi ca | 119% | 296% | 205% |
| Chi phí AI đo được, phép thử 2: ROI khi có 5 ca ngoại lệ trên 100 đơn | −15% | 426% | 897% |
| Theo chi phí AI kế hoạch: NPV (12%, 3 năm) · ROI 3 năm | 16.242 triệu đ · 127% | 50.566 triệu đ · 461% | 79.767 triệu đ · 809% |
| Hoàn vốn sau go-live, chi phí AI kế hoạch | 1,32 năm | 0,35 năm | 0,13 năm |

Khi ra quyết định, hãy dùng bộ số theo chi phí AI đo được, và đọc ROI Cơ sở 376% cùng hai phép thử riêng ở ngay dưới. Trong `docs/business/financial_model.xlsx`, sheet `Results`, các dòng K02–K20 dùng chi phí AI kế hoạch, các dòng K21–K24 dùng chi phí đo được. Theo chi phí AI đo được, OpEx trung bình là 4.745 / 4.810 / 6.380 triệu đ mỗi năm và hoàn vốn là 1,34 / 0,37 / 0,14 năm.

Nguồn: `financial_model.xlsx` sheet `Results`. CapEx và OpEx là [Giả định] của đội (Inputs A04–A14, có lý do từng dòng). Chi phí Claude theo kế hoạch ước theo token (AI_DESIGN §10): 0,072 / 0,057 / 0,042 USD mỗi ca, Thấp / Cơ sở / Cao. Chi phí đo được trên 35 ca đã lưu với Claude Opus 5.5 là khoảng 0,087 USD mỗi ca (`docs/ai_eval.md`), cao hơn kế hoạch; chi phí AI 3 năm tăng 654 / 2.617 / 7.851 triệu đ. Kết luận đầu tư không đổi. Kịch bản Thấp hòa vốn ở 904 merchant mục tiêu trên 2.000 theo chi phí AI đo được (888 theo chi phí kế hoạch).

**Cách đọc ROI:**

- **Ai hưởng, ai trả.** ROI so lợi ích của merchant với chi phí của dự án. Ở kịch bản Cơ sở, khoảng 84% lợi ích là thời gian của chủ shop tính theo lương kế toán; phần còn lại là tiền được giữ lại. Dự án chịu mọi chi phí. Thu nhập của VPBank (CASA, phí, cho vay) để bằng 0 vì chưa có nguồn. Ở kịch bản Cơ sở, merchant được lợi 62,6 tỷ đ theo giá trị hiện tại, còn dự án tốn 14,1 tỷ đ theo chi phí AI đo được. VPBank cần khoảng 6,1 triệu đ thu nhập mới trên mỗi merchant hoạt động mỗi năm để bù chi phí kịch bản Cơ sở (theo chi phí AI đo được); riêng phí khó bù đủ (§7.3).
- **Đầu vào mô phỏng.** Tỷ lệ 14,96 ca ngoại lệ trên 100 đơn và 1,56 triệu đ lấy từ dữ liệu mô phỏng, dày lỗi hơn thực tế; không phải bằng chứng về merchant thật. Nếu không thu hồi được đồng nào, ROI 3 năm vẫn là 77% / 373% / 681% (71% / 301% / 387% theo chi phí AI đo được).
- **Nếu shop thật có ít ngoại lệ hơn.** Đội tính bằng công thức của workbook, theo chi phí AI đo được, với tiền thu hồi giảm theo số ca ngoại lệ: ROI kịch bản Cơ sở là 376% khi có 14,96 ca ngoại lệ trên 100 đơn, 426% khi có 5 ca (giờ tiết kiệm vẫn gần trần trong khi chi phí AI giảm), 244% khi có 3 ca và 141% khi có 2 ca. Kịch bản Cao tăng lên 897% khi có 5 ca vì cùng lý do, hoặc 785% nếu người cũng xem hết mọi ca. NPV kịch bản Cơ sở thì giảm dần: khoảng 48,6 tỷ đ khi có 14,96 ca, 38,8 khi 5, 19,9 khi 3 và 10,5 khi 2. Kịch bản Thấp yếu hơn: 119% khi 14,96 và −15% khi 5; NPV chuyển sang âm khi dưới khoảng 6,8 ca. Thí điểm phải đo trước tiên tỷ lệ thật, số phút mỗi ca và tỷ lệ ca có người xem (§7.1).

### 7.3 Giá trị cho VPBank (phiếu B)

Miễn phí cho merchant của VPBank; chi phí AI tính vào dự án [Chuyên gia VPBank 14/12].

1. **VPBank cần thu được bao nhiêu.** Khoảng 6,1 triệu đ thu nhập mới của ngân hàng trên mỗi merchant hoạt động mỗi năm là đủ bù mọi chi phí kịch bản Cơ sở (chiết khấu 12%, theo chi phí AI đo được). Con số này tương đương khoảng 2,0 tỷ đ doanh số MerchantQR tăng thêm mỗi năm ở mức phí 0,3% [S1], chưa trừ chi phí xử lý của VPBank, hoặc dư nợ bình quân tăng thêm khoảng 123 triệu đ với biên 5% [Giả định]. Để so sánh: doanh số thanh toán trên mỗi merchant dùng giải pháp thanh toán VPBank năm 2025 tối đa khoảng 3 tỷ đ [V1]. Riêng phí khó bù đủ chi phí. Đây là phép tính hòa vốn, không phải dự báo. Một ví dụ về cách gộp các nguồn thu để đạt 6,1 triệu đ [Giả định: doanh số và biên là ví dụ của đội, không phải số của VPBank; cần kiểm chứng khi thí điểm]: 1,0 tỷ đ doanh số MerchantQR mới ở mức phí 0,3% = 3,0 triệu đ; số dư bình quân tăng thêm 60 triệu đ với biên 3% = 1,8 triệu đ; cứ 5 shop có 1 shop vay 130 triệu đ với biên 5% = 1,3 triệu đ. Các số này chưa trừ chi phí xử lý, chi phí vốn và tổn thất tín dụng của VPBank; bảng ROI vẫn để thu nhập của VPBank bằng 0.
2. **Tiền gửi (CASA).** Tiền bán hàng về tài khoản VPBank nhanh và đủ. Cả MerchantQR, POS/SmartPOS, SoftPOS, EcomPay đều đưa tiền về tài khoản VPBank (`vpbank_services.md`). Mức CASA tăng thêm chưa lượng hóa, để 0 trong mô hình.
3. **Cho vay.** Doanh thu đã đối soát, có đồng ý, là căn cứ xét hạn mức. MVP chỉ mô phỏng; thuộc lộ trình.
4. **Bán chéo.** Gợi ý MerchantQR / POS / SoftPOS khi giúp tiền về nhanh hơn hoặc rẻ hơn. Ví dụ VietQR Pay 0,3% (phí niêm yết, chưa tính khuyến mại và VAT; biểu phí VPBank hiệu lực 01/08/2026), tiền về "gần như theo thời gian thực" (báo 04/09/2026) (S1, S3 ở Phụ lục A). Với kênh sàn (Shopee, TikTok Shop) ứng dụng nêu phí và khoản phạt rồi khuyên giữ kênh, vì sàn tự thu tiền. App chỉ so với MerchantQR cho khách quen đặt ngoài sàn.
5. **Giảm chi phí phục vụ.** Ít cuộc gọi hỏi "tiền của tôi đâu" hơn, vì ứng dụng nói rõ khi nào chỉ cần chờ [Giả định, chưa đo].

---

## 8. Use case và user story

Điều kiện chung: dữ liệu chính thức, `AI_MODE=cache`, ngày chốt 02/12/2026.

**UC-01 · Đòi tiền COD quá hạn (ORD-00047, MCH-018)**
- *Là người duyệt đội vận hành vận chuyển, tôi muốn biết J&T còn nợ shop bao nhiêu, quá hạn bao lâu, để gửi claim có bằng chứng.*
- Given đơn COD, hãng đã thu tiền khách nhưng chưa nộp. When mở ca. Then:
  - net 418.460 đ; payout 14/09/2026; hết ân hạn 15/09/2026; quá hạn 78 ngày;
  - COD_NOT_REMITTED, P2, exposure +418.460 đ, đội vận hành vận chuyển;
  - 1 đề xuất: claim J&T 418.460 đ (net sau phí hãng), **1 người duyệt**;
  - duyệt bằng tên → `ready_manual` và đúng 1 dòng audit; hệ thống không gửi gì.

**UC-02 · Hoàn tiền khách bị trừ hai lần (ORD-00373, MCH-011)**
- *Là chủ shop hoặc kế toán dịch vụ, tôi muốn thấy ngay tiền khách bị thu thừa, để trả lại trước khi khách khiếu nại.*
- Given hai lần thu thành công, mỗi lần 931.000 đ. When mở hàng đợi MCH-011. Then:
  - ORD-00373 đứng đầu, P1 "tiền của khách", exposure −922.807 đ;
  - 3 đề xuất: hoàn 931.000 đ (lần thu sau) — 1 người; bút toán 931.000 đ — **2 người**; đòi lại phí 8.193 đ từ cổng — 1 người;
  - bút toán chỉ sang `ready_manual` khi có 2 tên khác nhau; cùng người duyệt lần hai bị từ chối.

**UC-03 · Không làm gì, chờ tiền đang về (ORD-02186, MCH-018)**
- *Là chủ shop, tôi muốn biết đơn đặt sát giờ chốt chưa phải mất tiền, để không đòi sai.*
- Given đơn COD còn trong hạn. When mở ca. Then:
  - net 120.990 đ; payout 02/12/2026; hết ân hạn 03/12/2026;
  - IN_TRANSIT, exposure 0, **không** có nút hành động; hiện "kiểm lại 04/12/2026";
  - không có chữ "mất" hay "thất thoát"; ca không có trong hàng đợi mặc định.

**UC-04 · Khớp chuyển khoản không nội dung (ORD-01319, MCH-005)**
- *Là chủ hộ kinh doanh, tôi muốn biết khoản chuyển khoản không nội dung trả cho đơn nào, để không đòi khách lần hai.*
- Given đơn chờ chuyển khoản 178.000 đ, phải thu còn mở 178.000 đ, có một báo có cùng số tiền không mã đối chiếu. When mở ca. Then:
  - TRANSFER_UNMATCHED, P3, exposure 0, đội đối soát ngân hàng;
  - 1 đề xuất bút toán 178.000 đ: Nợ 112 / Có 131, **2 người duyệt** vì sửa sổ; không đề xuất đòi khách;
  - chỉ xét báo có của MCH-005 trong 3 ngày làm việc; dòng sao kê của merchant khác không xuất hiện ở màn hình hay gói bằng chứng.

**UC-05 · Tổng quan cửa hàng (MCH-018, MCH-011)**
- *Là chủ shop, tôi muốn một màn cho biết tiền đang ở đâu, để biết hôm nay làm gì.*
- Given phiên chọn MCH-018 hoặc MCH-011. When mở Tổng quan. Then:
  - 4 ô: tiền của khách, tiền có rủi ro, sổ cần sửa, tiền đang về; số khớp kỳ vọng trong `tests/test_merchant_overview.py`;
  - MCH-018: tiền của khách 0 đ; tiền có rủi ro 1.853.890 đ (7 ca); sổ cần sửa 1 ca; tiền đang về 1.511.869 đ (6 ca);
  - MCH-011: tiền của khách 1.720.047 đ (2 ca); tiền có rủi ro 1.838.585 đ (3 ca); sổ cần sửa 3 ca; tiền đang về 3.614.346 đ (5 ca);
  - 3 việc đầu trùng 3 ngoại lệ đầu hàng đợi; MCH-011 ca đầu là ORD-00373;
  - (BR-14) vốn góp của chủ shop hiện tách khỏi tiền bán hàng, ví dụ 80.000.000 đ ở MCH-018;
  - (BR-21) bản tóm tắt của AI chỉ hiện sau khi số tiền và mã đơn qua các phép kiểm S1–S6;
  - khấu trừ theo kỳ tách khỏi khấu trừ theo đơn; mọi dòng thuộc đúng merchant;
  - thẻ "Tín hiệu cho ngân hàng" chỉ dành cho phía shop (chủ shop và kế toán). Gói chia sẻ chỉ có số đơn đã xác minh và số tiền ròng đã xác minh (tổng và theo tháng), kèm mã shop, ngày, mục đích, định nghĩa, mã đồng ý và mã audit; không có tín hiệu nào ở thẻ này.

**UC-06 · Hàng đợi theo ưu tiên**
- *Là chủ shop hoặc kế toán dịch vụ, tôi muốn danh sách ca theo thứ tự cần xử lý, để làm việc quan trọng trước.*
- When mở Ngoại lệ. Then sắp theo ưu tiên → |exposure| → số ngày quá hạn → mã ca; tiền của khách đứng đầu; IN_TRANSIT và NONE ẩn mặc định; không mở được đơn của merchant khác.

**UC-07 · Điều tra một ca có giải thích AI**
- *Là chủ shop hoặc kế toán dịch vụ, tôi muốn lời giải thích ngắn kèm bằng chứng, để tin kết luận mà không tự lần từng file.*
- When mở Chi tiết ca. Then:
  - kết luận engine và giải thích AI ở trên cùng trang; mã lỗi nằm ở mục Bằng chứng; mỗi bước suy luận trích mã bản ghi có trong gói;
  - AI khác engine (mã chính, ngoại lệ, loss stage) → hiện cả hai kèm cảnh báo "AI và hệ thống chưa đồng thuận", nêu cả hai kết luận và ưu tiên kết luận của hệ thống;
  - guardrail khác (G1–G9) bị vi phạm, ví dụ mã nằm ngoài danh sách ứng viên của engine (G1) → không hiện lời AI; kết quả engine giữ nguyên; trạng thái `human_review`;
  - AI lỗi hoặc không có cache → hiện kết luận engine, không hiện mẫu như kết quả AI;
  - không có tên thật người mua trong nội dung gửi model, log, cache;
  - (BR-15) ca tranh chấp thẻ hiện hạn phản hồi, ghi rõ là giả định;
  - (BR-17) hiện các ticket vận hành liên quan, kèm lời nhắc không tạo yêu cầu đòi tiền trùng;
  - (BR-18) AI được xin thêm tối đa 2 lớp bằng chứng của đúng shop đó; không có bản ghi mới thì không chạy lượt hai.
- Câu trả lời AI được lưu cho 35 trong 579 ca đang mở (30 trong 359 ngoại lệ, 5 trong 220 ca tiền đang về), phủ đủ 21 mã lỗi và 24 shop. Các ca còn lại hiển thị kết quả của engine.

**UC-08 · Gợi ý kênh và phương án VPBank (MCH-018, MCH-011, MCH-005)**
- *Là chủ shop hoặc kế toán, tôi muốn biết nên giữ, đổi hay thêm kênh nào, để tiền về nhanh và rẻ hơn.*
- When mở Kênh thanh toán. Then:
  - mỗi kênh có số đơn, tỷ trọng, phí hiệu dụng, tốc độ về tiền, tỷ lệ lỗi;
  - mỗi gợi ý có hành động, lý do từ KPI, thứ hạng; bỏ kênh do chủ shop tự quyết, luật hiện tại không bao giờ đề xuất;
  - mọi gợi ý → có thẻ VPBank gần nhất, so sánh, điều kiện để VPBank tốt hơn, nguồn phí có ngày hoặc [Giả định]; không dùng phí sandbox;
  - API lỗi → hiện trạng thái lỗi, **không** thay bằng ví dụ.
- Ví dụ thật: với MCH-018, khi chủ shop mở Kênh thanh toán, có bốn gợi ý: ba cho kênh WEB (thêm QR trả trước: 10 trong 32 đơn là COD, 2 đơn hãng chưa nộp; giữ cổng thanh toán: 1 ca báo thành công giả, phí qua cổng 1,73%; thêm QR theo từng đơn: 2 đơn chuyển khoản tay), và một cho POS (giữ: 27 đơn, 0 ngoại lệ, phí hiệu dụng 0,77%), gợi ý nào cũng có so sánh với VPBank. Với kênh sàn (Shopee, TikTok Shop) ứng dụng nêu phí và khoản phạt rồi khuyên giữ kênh, vì sàn tự thu tiền. Ví dụ MCH-011: Shopee (phí hiệu dụng 9,97%) và TikTok Shop (11,99%), đều giữ. Dịch vụ VPBank gần nhất (Đề §6.3) là MerchantQR cho đơn đặt trên website riêng của shop: phí niêm yết 0,3% chưa gồm VAT [S1], tiền về gần như theo thời gian thực [S3]. Hai bên không so ngang được, vì phí sàn còn trả cho lượng truy cập và người mua. MerchantQR chỉ tốt hơn với khách quen đặt trên website riêng của shop và trả trước. Thẻ trong app hiện phần so sánh này cùng điều kiện; README §7.3 có đủ số liệu, gồm cả POS của MCH-018. MCH-005: 5 đơn POS trả chuyển khoản tay → thêm QR theo từng đơn (MerchantQR); kênh sàn SFOOD → giữ, cũng so với MerchantQR.

**UC-09 · Chủ shop đồng ý chia sẻ doanh thu đã xác minh**
- *Là chủ shop, tôi muốn tự quyết khi nào ngân hàng xem được doanh thu đã xác minh, để xin hạn mức mà vẫn rút lại được.*
- Given RM mở phiên của một merchant. Then:
  - chưa đồng ý → RM thấy "Cửa hàng chưa đồng ý chia sẻ hoặc đã thu hồi sự đồng ý", không có số;
  - chủ shop ghi đồng ý (mục đích: chia sẻ doanh thu đã xác minh để đánh giá hạn mức) → RM thấy số tiền ròng đã xác minh và số đơn đã xác minh, không mở được chi tiết đơn;
  - thu hồi → RM bị chặn ở lần xem sau;
  - chỉ chủ shop của chính merchant được ghi/thu hồi; mục đích khác bị từ chối; audit có 3 sự kiện đồng ý, chia sẻ, thu hồi, mỗi dòng mang mã đồng ý.
- Màn Quyền chia sẻ (`7_Dong_y.py`): nút "Chuẩn bị gói chia sẻ (mô phỏng)" bị khóa cho tới khi chủ shop tick đồng ý; kế toán chỉ xem.

**UC-10 · Duyệt hai bước, từ chối có lý do**
- *Là chủ shop, tôi muốn mọi sửa sổ có hai người khác nhau duyệt, để không ai tự đề xuất rồi tự duyệt.*
- Given đề xuất sửa sổ hoặc > 1.000.000 đ. Then:
  - người duyệt 1 thuộc đội phụ trách ca; người duyệt 2 khác người duyệt 1 và khác người sửa nháp; sửa nháp làm phiếu cũ hết hiệu lực;
  - đúng 1.000.000 đ, không sửa sổ → 1 người;
  - (BR-20) sau khi duyệt, ca vẫn được theo dõi cho tới khi engine không còn thấy lệch;
  - ca thanh toán một phần có hai đề xuất thay thế nhau (thu nốt, hoặc giảm công nợ): một đề xuất đã có phiếu duyệt thì đề xuất kia chỉ từ chối được;
  - (BR-16) Từ chối khi ô lý do trống → không ghi audit, trang hiện "Bạn cần ghi lý do từ chối.". Mọi phiếu phải xác nhận trong hộp thoại trước khi lưu.

**UC-11 · Tra nhật ký audit**
- *Là kiểm soát nội bộ, tôi muốn biết ai làm gì, lúc nào, dựa trên bản ghi nào.*
- Given ORD-00373 đã có lượt duyệt. When xem trang Nhật ký hoạt động. Then mỗi dòng có người, thời điểm, sự kiện, mã ca, mã bản ghi nguồn; dòng thiếu trường bị báo lỗi.

---

## 9. Bảng truy vết

Vấn đề (§1.3) → yêu cầu (§4) → tính năng (file · hàm) → test → bằng chứng. Cột UC ghi use case (§8) có luồng hoặc màn hình mà yêu cầu phục vụ; "—" là yêu cầu có test nhưng không có use case riêng.

| Vấn đề | Yêu cầu | UC | Tính năng | Test | Bằng chứng |
|---|---|---|---|---|---|
| P1 | BR-01 | UC-01, 03 | `forecast.py` · `forecast_order`, `contract_money`, `payout_dates`; `contracts.py` · `fee`, `select_card_rail`; `calendar.py` · `base_date`, `grace_end` | `test_forecast.py`, `test_practice_set.py`, `test_contracts.py`, `test_calendar.py` | 50/50 đơn luyện tập; oracle `edge_cases.yaml` E01–E28; METHOD §1.2 |
| P2, P4 | BR-02 | UC-01, 02, 04 | `linking.py` · `build_links`; `evaluate/rules_payment.py`, `rules_cod.py`, `rules_fees_books.py`, `rules_bank_cash_mkt.py` · `signals` | `test_linking.py`, `test_rules_*.py`, `test_pipeline.py::test_code_sets_match_independent_recount` | `signal_counts.yaml` |
| P2 | BR-03 | UC-03 | `rules_cod.py` · `signals`, `undelivered_in_transit`; `classifier.py` · `build_case` | `test_slice.py::test_ord_02186_in_transit_without_action`, `test_exception_queue_page.py::test_cod_and_in_transit_cutoff`, `test_guardrails.py::test_g9_replaces_claim_and_loss_language_with_wait` | `demo_cases.yaml` ORD-02186 |
| P2, P5 | BR-04 | UC-01 đến 04 | `classifier.py` · `classify_all`; `pipeline.py` · `run`, `summarize` | `test_pipeline.py::test_every_order_has_exactly_one_primary_code`, `test_demo_cases.py` | `run_summary.json`: 0 chưa phân loại |
| P3 | BR-05 | UC-02, 05, 06 | `config.PRIORITY_BY_LOSS_STAGE`; `classifier.py` · `queue_sort_key`; `api.exception_queue` | `test_smoke.py::test_priority_by_loss_stage`, `test_exception_queue_page.py::test_customer_money_first` | ORD-00373 đầu hàng đợi MCH-011 |
| P4, P5 | BR-06 | UC-01, 02, 04 | `recommend/actions.py` · `propose`, `balanced` | `test_demo_cases.py::test_demo_case`, `test_rules_bank_cash_mkt.py::test_team_case_transfer_ord_01319`, `test_rules_payment.py::test_ord_00373_duplicate_capture` | `demo_cases.yaml`, `team_case.yaml` |
| P5 | BR-07 | UC-01, 02, 04, 10 | `governance/approvals.py` · `required_approvals`, `check_decision`; `api.approve`, `api.edit_draft`; `app/pages/5_Phe_duyet.py` | `test_governance.py` (`test_required_approvals_threshold`, `test_second_approver_is_a_different_checker`, `test_ord_00373_journal_needs_two_different_approvers`), `test_slice.py::test_required_approvals_threshold_is_strictly_greater` | 275 đề xuất 2 người |
| P5 | BR-08, NFR-04 | UC-01, 09, 11 | `governance/audit.py` · `problems`; `store.py`; `api.audit_log`; `app/pages/3_Chi_tiet_ca.py` | `test_governance.py::test_audit_problems_flags_missing_fields`, `test_slice.py::test_approve_by_name_is_ready_manual_with_one_audit_event`, `test_consent_audit_pages.py::test_audit_page_lists_and_filters` | `app/pages/6_Audit.py` |
| P6 | BR-09 | UC-09 | `governance/consent.py` · `record`, `revoke`, `require`; `api.record_consent`, `verified_revenue_share`; `app/Home.py` · `bank_summary`; `app/pages/7_Dong_y.py` | `test_governance.py::test_verified_revenue_needs_an_active_consent`, `test_consent_audit_pages.py::test_share_locked_until_owner_consents` | Màn Quyền chia sẻ |
| P6 | BR-10 | UC-04 đến 07 | `governance/masking.py` · `Masker`, `find_leaks`; `ai/evidence.py` · `build_pack`; `api.require_merchant`; `app/session.py` · `require_scope` | `test_masking.py`, `test_isolation.py`, `test_evidence.py`, `test_session_scope.py`, `test_ai_client.py::test_live_blocks_pii_before_client` | `team_case.yaml` (`must_not_cite`) |
| P7 | BR-11 | UC-08 | `analyze.py` · `merchant_kpis`; `app/pages/4_Kenh.py`; `app/channel_advice.py` · `recommendations`; `recommend/channels.py` · `recommend`; `api.channel_recommendations` | `test_channels.py`, `test_channel_page.py`, `tests/channels.test.mjs` | `vpbank_services.md`; `recommend/vpbank_catalog.yaml` |
| P5 | BR-12 | UC-07 | `ai/client.py` · `investigate`; `ai/guardrails.py` · `check`; `ai/cache.py`; `ai/investigator.py` · `run_case` | `test_guardrails.py` (G1–G9), `test_ai_client.py`, `test_investigator.py` | `PROMPT_ENGINEERING.md` §7; cache 35 ca + 3 tóm tắt, `make check-cache` |
| P1, P7 | BR-13 | UC-05, 08 | `analyze.py` · `merchant_kpis`; `api.merchant_overview`; `app/pages/1_Tong_quan.py` | `test_analyze.py`, `test_merchant_overview.py`, `tests/overview.test.mjs` | Tổng quan MCH-018, MCH-011 |
| P6 | BR-14 | UC-05 | `linking.py` · `classify_bank_lines` | `test_rules_bank_cash_mkt.py::test_owner_capital_lines_are_flagged_for_aml`, `test_bank_classification_ignores_description_and_bank_ref` | Test |
| P5 | BR-15 | UC-07 | `rules_bank_cash_mkt.py` · `chargeback`; `config.CHARGEBACK_RESPONSE_DAYS` | `test_rules_bank_cash_mkt.py::test_chargeback_ord_01219` | Oracle E24 |
| P5 | BR-16 | UC-10 | `api.approve`; `app/pages/3_Chi_tiet_ca.py` | `test_governance.py::test_reject_closes_the_action` | Audit có lý do từ chối |
| P5 | BR-17 | UC-07 | `api.case_tickets`; `app/pages/3_Chi_tiet_ca.py` | `test_case_page.py` (ticket theo ca, che PII, chặn shop khác) | ORD-01219 MCH-001 |
| P5 | BR-18 | UC-07 | `ai/evidence.py` · `build_pack(extra_layers)`; `ai/investigator.py` · `_round_two` | `test_investigator.py::test_second_round_fetches_requested_records_once`, `test_evidence.py::test_second_round_pack_stays_in_merchant` | ORD-00408: AI xin một lớp, không có bản ghi mới nên không chạy lượt 2 |
| P6 | BR-19 | UC-05 | `analyze.py` · `bank_signals`; `api.bank_signals`; `app/welcome/guide.js` · `bankCard` | `test_analyze.py`, `test_merchant_overview.py`, `tests/overview.test.mjs` | Tổng quan MCH-018 |
| P5 | BR-20 | UC-10 | `followup.py` · `follow_up`, `chargeback_deadline`; `api.follow_up_cases`; `app/pages/5_Phe_duyet.py` | `test_followup.py` | Phê duyệt |
| P1 | BR-21 | UC-05 | `ai/owner_summary.py` · `check` (S1–S6), `summary`; `api.owner_summary` | `test_owner_summary.py` | `ai_cache/owner_summary/` 3 shop demo |
| — | BR-22 | — | `server.py` | `test_server.py` | `docs/openapi.json` |
| P6 | NFR-03 | UC-07 | `config.ai_mode`; `ai/config.py` · `make_client` | `test_ai_client.py::test_off_does_not_load_prompt_or_create_sdk`, `test_smoke.py::test_ai_mode_is_off_in_tests` | `AI_MODE=cache` mặc định |
| P5 | NFR-05 | UC-01, 10 | Không có hàm thực thi; G4 | `test_governance.py::test_no_function_executes_anything`, `test_guardrails.py::test_g4_replaces_execution_language` | Trạng thái cuối `ready_manual` |
| P1 | NFR-07 | — | Quy tắc không đọc cột mô tả | `test_forecast.py::test_shuffled_rows_give_identical_forecasts`, `test_qa08_sqlite_shuffle.py`, `test_rules_*.py::test_rules_never_read_free_text_columns` | [Đề tr.7] |
| P6 | NFR-01, 02 | UC-04 đến 07 | Như BR-10 | Như BR-10 | — |
| — | NFR-08 | — | `pipeline.py` · `run` | `test_pipeline.py::test_full_run_is_fast` | 0,85 giây tại `v1.0.0-rc1` (`docs/qa/QA-11.md`) |

---

## Phụ lục A · Nguồn thị trường (`research_log.xlsx`, truy cập 13/12/2026; L23–L34 truy cập 23/12/2026)

| Mã | Tổ chức | Tiêu đề | URL | Ngày phát hành |
|---|---|---|---|---|
| L01 | VOH | Từ 1/1/2026, chính thức bỏ thuế khoán, chuyển sang kê khai thuế (ngưỡng cũ 500 triệu đ, đã thay bằng L23) | https://voh.com.vn/kinh-te/tu-112026-chinh-thuc-bo-thue-khoan-chuyen-sang-ke-khai-thue-642709.html | 01/01/2026 |
| L02 | VCCI (bài Báo Chính phủ) | Thêm một triệu doanh nghiệp: Tiềm năng lớn từ 5 triệu hộ kinh doanh | https://www.vcci.com.vn/tin-tuc/them-mot-trieu-doanh-nghiep-tiem-nang-lon-tu-5-trieu-ho-kinh-doanh | 12/04/2025 |
| L03 | VCCI (bài Báo Đầu tư) | Chiếm gần 98% tổng số doanh nghiệp, doanh nghiệp nhỏ và vừa đang ở đâu trong nền kinh tế | https://www.vcci.com.vn/tin-tuc/chiem-gan-98-tong-so-doanh-nghiep-doanh-nghiep-nho-va-vua-dang-o-dau-trong-nen-kinh-te | 28/02/2025 |
| L04 | Cục Thống kê | Bức tranh phát triển doanh nghiệp Việt Nam năm 2025 | https://www.nso.gov.vn/du-lieu-va-so-lieu-thong-ke/2026/01/buc-tranh-phat-trien-doanh-nghiep-viet-nam-nam-2025/ | 12/01/2026 |
| L05 | Vietnam Investment Review | Vietnam's digital economy to touch $39 billion in 2025 | https://vir.com.vn/vietnams-digital-economy-to-touch-39-billion-in-2025-141430.html | 26/11/2025 |
| L06 | VnEconomy | Thương mại điện tử Việt Nam 2025: Cán mốc 31 tỷ USD… | https://vneconomy.vn/techconnect/thuong-mai-dien-tu-viet-nam-2025-can-moc-31-ty-usd-san-sang-cat-canh-xuat-khau-truc-tuyen.htm | 18/12/2025 |
| L07 | VCCI (bài Thời báo Tài chính) | Bỏ thuế khoán với hộ kinh doanh từ 1/1/2026 | https://www.vcci.com.vn/tin-tuc/bo-thue-khoan-voi-ho-kinh-doanh-tu-1-1-2026 | 19/05/2025 |
| L08 | VOH | (như L01; ngưỡng cũ 500 triệu đ, đã thay bằng L23) | (như L01) | 01/01/2026 |
| L09 | Cục Thống kê (đăng lại Báo Chính phủ) | Xóa thuế khoán: Hộ kinh doanh bước vào giai đoạn phát triển mới | https://www.nso.gov.vn/tin-tuc-khac/2025/06/xoa-thue-khoan-ho-kinh-doanh-buoc-vao-giai-doan-phat-trien-moi/ | 02/06/2025 |
| L10 | PwC Việt Nam | Quy định mới về bảo vệ dữ liệu cá nhân | https://www.pwc.com/vn/vn/publications/legal-news-brief/20260128-new-rules-personal-data-protection.html | 28/01/2026 |
| L11 | VCCI (bài Asia Legal / Báo Đầu tư) | Luật Bảo vệ dữ liệu cá nhân: Lưu ý về hành lang pháp lý mới cho doanh nghiệp | https://vcci.com.vn/tin-tuc/luat-bao-ve-du-lieu-ca-nhan-luu-y-ve-hanh-lang-phap-ly-moi-cho-doanh-nghiep | 15/01/2026 |
| L12 | EY Việt Nam | Tin nhanh Pháp lý tháng 3/2026 · Nghị định 356/2025/NĐ-CP | https://www.ey.com/vi_vn/technical/tax/tax-and-law-updates/nghi-dinh-so-356-2025-nd-cp-quy-dinh-chi-tiet-mot-so-dieu-va-bien-phap-thi-hanh-luat-bao-ve-du-lieu-ca-nhan | 03/03/2026 |
| L13 | Tạp chí Ngân hàng (NHNN) | Hoạt động thanh toán không dùng tiền mặt vượt nhiều mục tiêu đề ra | https://tapchinganhang.gov.vn/hoat-dong-thanh-toan-khong-dung-tien-mat-vuot-nhieu-muc-tieu-de-ra-16975.html | 02/02/2026 |
| L14 | Báo Sài Gòn Giải Phóng | Giá trị thanh toán không dùng tiền mặt năm 2025 tăng gấp 28 lần GDP | https://www.sggp.org.vn/gia-tri-thanh-toan-khong-dung-tien-mat-nam-2025-tang-gap-28-lan-gdp-post836575.html | 02/02/2026 |
| L15 | Tạp chí Thị trường Tài chính Tiền tệ | Thanh toán không dùng tiền mặt bùng nổ, giao dịch qua QR Code tăng 150,67% về giá trị | https://thitruongtaichinhtiente.vn/thanh-toan-khong-dung-tien-mat-bung-no-giao-dich-qua-qr-code-tang-150-67-ve-gia-tri-73486.html | 29/10/2025 |
| L16 | NAPAS | NAPAS 2025 Member Organization Conference | https://en.napas.com.vn/napas-2025-member-organization-conference-184260317124736875.htm | 21/11/2025 |
| L17 | TGM Research | Vietnam's E-commerce Payment Shift in 2025: From CoD to BNPL | https://tgmresearch.com/vietnam-ecommerce-payment-shift-2025.html | 23/06/2025 |
| L18 | Tạp chí Kinh tế – Tài chính | Thanh toán trong thương mại điện tử tại Việt Nam… giai đoạn 2026-2030 | https://nghiencuu.tapchikinhtetaichinh.vn/thanh-toan-trong-thuong-mai-dien-tu-tai-viet-nam-xu-huong-chuyen-dich-thuan-loi-rui-ro-va-ham-y-chinh-sach-huong-toi-giai-doan-2026-2030-131998.html | 17/12/2025 |
| L19 | Bộ Công Thương (Cục TMĐT và Kinh tế số) | Đảm bảo giao dịch trong thương mại điện tử hướng đến phát triển thương mại điện tử bền vững | https://moit.gov.vn/tin-tuc/chuyen-doi-so/dam-bao-giao-dich-trong-thuong-mai-dien-tu-huong-den-phat-trien-thuong-mai-dien-tu-ben-vung.html | 15/03/2024 |
| L20 | Doanh nhân Pháp luật (bài Zing) | Chuyên gia cảnh báo rủi ro khi ủy quyền cho hãng giao nhận thu tiền hộ | https://doanhnhan.baophapluat.vn/chuyen-gia-canh-bao-rui-ro-khi-uy-quyen-cho-hang-giao-nhan-thu-tien-ho-7617.html | 10/09/2018 |
| L21 | Sapo (blog) | Đối soát COD là gì? Quy trình chuẩn, công thức tính và cách quản lý khi bán đa kênh | https://www.sapo.vn/blog/doi-soat-cod | 14/08/2026 |
| L22 | Sapo (đăng lại Báo Tiền Phong) | Điều khiến nhiều hộ kinh doanh lo nhất hiện nay không hẳn là thuế | https://www.sapo.vn/bao-chi-noi-ve-sapo/Dieu-khien-nhieu-ho-kinh-doanh-lo-nhat-hien-nay-khong-han-la-thue-a2822.html | 28/07/2026 |
| L23 | Cổng TTĐT Chính phủ – Xây dựng chính sách | TOÀN VĂN Nghị định số 141/2026/NĐ-CP chính sách thuế đối với hộ kinh doanh, cá nhân kinh doanh; thuế thu nhập doanh nghiệp | https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-dinh-so-141-2026-nd-cp-nang-nguong-doanh-thu-khong-phai-chiu-thue-len-1-ty-dong-119260504154326455.htm | 25/05/2026 |
| L24 | Báo Điện tử Chính phủ | Nâng ngưỡng doanh thu miễn thuế, 'cú hích' cho hộ và cá nhân kinh doanh | https://baochinhphu.vn/nang-nguong-doanh-thu-mien-thue-cu-hich-cho-ho-va-ca-nhan-kinh-doanh-102261126111704031.htm | 28/11/2026 |
| L25 | Thời báo Ngân hàng | Ngân hàng hỗ trợ hộ kinh doanh rà soát doanh thu | https://thoibaonganhang.vn/ngan-hang-ho-tro-ho-kinh-doanh-ra-soat-doanh-thu-191794.html | 10/12/2026 |
| L26 | Báo Tiền Phong | Hộ kinh doanh còn vướng thủ tục thuế, phải ngưng hoạt động: Bộ Tài chính lên tiếng | https://tienphong.vn/ho-kinh-doanh-con-vuong-thu-tuc-thue-phai-ngung-hoat-dong-bo-tai-chinh-len-tieng-post1863479.tpo | 29/07/2026 |
| L27 | Ngân hàng Nhà nước (đọc trên LuatVietnam) | Thông tư 18/2024/TT-NHNN quy định về hoạt động thẻ ngân hàng, Điều 19 | https://luatvietnam.vn/tai-chinh/thong-tu-18-2024-tt-nhnn-cua-ngan-hang-nha-nuoc-viet-nam-quy-dinh-ve-hoat-dong-the-ngan-hang-358546-d1.html | hiệu lực 01/07/2024 |
| L28 | EY Việt Nam | Nghị định 330/2026/NĐ-CP về xử phạt trong bảo vệ dữ liệu cá nhân (bản tin pháp lý) | https://www.ey.com/content/dam/ey-unified-site/ey-com/vi-vn/technical/tax/documents/ey-vn-decree-330-providing-sanctions-for-personal-data-protection.pdf | 10/2026 |
| L29 | Sapo | Các trang cập nhật tính năng: phiếu đối soát; nhập file đối soát kênh sàn TMĐT; đối soát vận chuyển trên danh sách vận đơn. Trang sản phẩm Sapo Express (không ghi ngày) | https://www.sapo.vn/cap-nhat-tinh-nang/dieu-chinh-nghiep-vu-tinh-nang-phieu-doi-soat · https://www.sapo.vn/cap-nhat-tinh-nang/nhap-file-doi-soat-kenh-san-tmdt · https://www.sapo.vn/cap-nhat-tinh-nang/Doi-soat-van-chuyen-tren-danh-sach-van-don · https://sapo.vn/sapo-express.html | 31/03/2025 · 25/06/2025 · 03/12/2025 |
| L30 | MISA eShop | Phần mềm quản lý bán hàng sàn thương mại điện tử; phần mềm quản lý bán hàng online | https://www.misaeshop.vn/7216/phan-mem-quan-ly-ban-hang-san-thuong-mai-dien-tu · https://www.misaeshop.vn/25507/phan-mem-quan-ly-ban-hang-online/ | 17/03/2025 · 29/04/2026 |
| L31 | GHTK (blog) | Đối soát là gì? | https://ghtk.vn/blog/doi-soat-la-gi/ | 06/10/2025 |
| L32 | VPBank | Shop Thịnh Vượng Pro: phiên bản nâng cấp toàn diện giúp tối ưu mọi nhu cầu quản lý vận hành của hộ kinh doanh trên một nền tảng | https://www.vpbank.com.vn/tin-tuc/tin-vpbank/2026/shop-thinh-vuong-pro-phien-ban-nang-cap-toan-dien-giup-toi-uu-moi-nhu-cau-quan-ly-van-hanh-cua-ho-kinh-doanh-tren-mot-nen-tang | 02/07/2026 |
| L33 | Sapo | Trang cập nhật tính năng: mã chuyển khoản VietQR Pro theo từng đơn | https://www.sapo.vn/cap-nhat-tinh-nang/lay-ma-chuyen-khoan-VietQR-Pro | 31/03/2025 (cập nhật lần cuối) |
| L34 | SePay | Tài khoản ảo theo đơn hàng | https://sepay.vn/en/tai-khoan-ao-theo-don-hang.html | không ghi ngày |
| S1 | VPBank | Biểu phí dịch vụ chấp nhận thanh toán của VPBank (PDF, hiệu lực từ 01/08/2026) | https://www.vpbank.com.vn/-/media/tin-tuc/2026/BIEU-PHI-CAC-DICH-VU-THANH-TOAN-CHAP-NHAN-THE.pdf | 24/07/2026 |
| S3 | Doanh nhân Pháp luật Việt Nam | VPBank SME: Một mã MerchantQR, nhận thanh toán từ tài khoản, thẻ đến ví điện tử | https://doanhnhan.baophapluat.vn/vpbank-sme-mot-ma-merchantqr-nhan-thanh-toan-tu-tai-khoan-the-den-vi-dien-tu.html | 04/09/2026 |

S1 và S3 truy cập 14/12/2026; các trang VPBank khác (S2, S4–S6) ở mục 5 của `docs/business/vpbank_services.md`. Nguồn của mô hình tài chính (W1, N1, V1, T1) ở sheet `Sources` của `financial_model.xlsx`.

## Phụ lục B · Q&A còn mở

Chi tiết ở `docs/business/qa_questions.md`. Câu ảnh hưởng BRD: Q01–Q03 (partial/held, thẻ không rõ tuyến), Q04 (gắn nhầm đơn), Q05 (một đơn nhiều vấn đề), Q08–Q10 (sửa sổ, ngưỡng, thu trùng), Q11 (hạn chargeback), Q13 (phí, SLA VPBank). Mặc định đang dùng ở §5 và §6.3.

## Phụ lục C · Thuật ngữ

| Từ | Nghĩa |
|---|---|
| Net hợp đồng | Số tiền shop lẽ ra nhận cho một đơn, sau mọi phí và khấu trừ theo hợp đồng |
| Payout / settlement | Khoản cổng, sàn hoặc hãng vận chuyển trả về cho shop |
| Ân hạn | Cho trễ thêm 1 ngày làm việc; quá ân hạn mới tính là trễ |
| IN_TRANSIT | Tiền đang về, chưa quá hạn; không cần làm gì |
| Exposure | Tiền đang bị ảnh hưởng. Dương: shop bị thiếu. Âm: shop giữ thừa, thường là tiền của khách |
| `ready_manual` | Đủ người duyệt; con người thực hiện ngoài hệ thống |
| Maker-checker | Một người soạn, người khác duyệt |
| PII | Thông tin cá nhân người mua (tên, số điện thoại, địa chỉ) |
| RM | Chuyên viên quan hệ khách hàng của VPBank, người phụ trách shop |
| CASA | Tiền gửi không kỳ hạn |
