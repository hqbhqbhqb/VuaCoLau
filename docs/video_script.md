# Kịch bản video demo · Vòng 2

> **Bản kế hoạch tiếng Việt (19/12/2026).** Video nộp có lời thoại và phụ đề tiếng Anh, theo kịch bản cuối ở [docs/en/video_script.md](en/video_script.md).
>
> Video quay ở commit 1045c13. Sau đó trang Chi tiết ca và trang Phê duyệt có bố cục mới, trang Kênh thanh toán so sánh mọi kênh với VPBank, app có thêm menu trên điện thoại và các lỗi tìm thấy khi rà soát đã được sửa; bốn tình huống, số tiền và các bước duyệt của chúng không đổi. Xem các thay đổi bằng lệnh `git diff --stat 1045c13 v1.0.0-round2`. Ảnh chụp trong Wireframe là giao diện của bản nộp.
>
> Video: giọng đọc là giọng AI tiếng Anh (Kokoro 82M) tạo trên máy của đội; không dùng dịch vụ giọng đọc hay phụ đề trực tuyến. Hiệu ứng âm thanh lấy từ thư viện Creative Commons Zero (CC0). Nhạc: 'Fluxxwave' của Clovis Reyes, do trưởng nhóm chọn. Đội chưa mua bản quyền nên video chỉ dành cho ban giám khảo, không được công bố. Nhạc jazz nhỏ dưới phần demo do đội tự soạn và phát bằng nhạc cụ có sẵn của macOS. Phông chữ: Be Vietnam Pro (Open Font License).

Đội Vua Cỏ Lau · Topic 2 AI Merchant Revenue Assurance Agent. Độ dài mục tiêu **4:00–4:45** (đề cho
3–5 phút, tính cả mở và kết). Theo plan 05 §6. Số liệu trong lời thoại lấy từ README §7.2 (oracle QA),
`reports/run_summary.json` và màn hình app tại commit `114bb93`. Không thêm số mới khi quay.

## Trước khi quay

- Kế hoạch viết khi app ở commit `114bb93`; video nộp quay ở commit 1045c13 (xem ghi chú đầu trang). Số tiền và ngày phải giữ nguyên vì oracle khóa.
- `make install && make setup && make pipeline`, rồi `AI_MODE=cache make run`. Tắt thông báo hệ thống,
  không mở `.env`, không quay terminal có khóa API.
- **AI:** từ #69 (19/12), `ai_cache/` có kết quả qua guardrail cho 4 ca demo, nên trang chi tiết ca
  hiện "Phân tích AI" cạnh "Kết luận hệ thống". Làm theo ghi chú cho người dựng (thêm 10 giây ở
  ORD-00047). Nếu tag nào đó ghi "Chưa có phân tích AI" thì gọi nháp là "nháp soạn sẵn từ quy tắc"
  và **không gọi là kết quả AI**.
- **PII:** app chỉ hiện mã đơn, mã shop và số tiền. Không mở file CSV thô, không zoom vào cột tên/SĐT.
- **Phụ đề tiếng Anh là bắt buộc.** Lời thoại tiếng Việt, phụ đề EN dịch sát từng câu.
- Người duyệt là người dùng giả lập trong `config/users.yaml`. Đổi người qua nút **Đổi phiên**.

## Kịch bản

| Mốc | Màn hình / thao tác | Lời thoại |
|---|---|---|
| 0:00–0:12 | Terminal: `git describe --tags --always` và `git rev-parse --short HEAD`. Cắt sang trang chào của app, đang chạy từ đúng commit đó. | "Biết khi nào cần đòi tiền, khi nào phải trả tiền cho khách, và khi nào chỉ cần chờ. Đây là bản chúng tôi nộp, app trong video chạy từ đúng commit này." |
| 0:12–0:35 | Trang chào: bốn vai trò Chủ shop, Kế toán, RM ngân hàng, Người duyệt. Chọn **Chủ shop**, gõ `MCH-018`, bấm **Vào làm việc**. | "Chủ hộ kinh doanh bán qua web, POS và COD. Tiền về từ nhiều nơi, mỗi nơi một lịch, một mức phí. Hệ thống chạy cả 2.400 đơn của bộ dữ liệu, không đơn nào bị bỏ sót, rồi chia mỗi khoản lệch vào một trong bốn loại." |
| 0:35–0:55 | Tổng quan MCH-018: khung Lộc mở sẵn **AI tóm tắt** (dòng nhỏ "Claude viết từ số liệu của cửa hàng · đã kiểm số tiền, mã đơn và từ ngữ trước khi hiện"). Bốn ô **Tiền của khách 0 đ**, **Tiền có rủi ro 1.853.890 đ (7 ca)**, **Sổ cần sửa 1 ca**, **Đang về 1.511.869 đ (6 ca)**. Chỉ dòng "Đã tách 80.000.000 đ vốn góp và 235.000 đ lãi tiền gửi". | "Shop này không giữ tiền của khách. Có 1,85 triệu đang có rủi ro, 1,5 triệu đang trên đường về. Tiền góp vốn và lãi ngân hàng được tách riêng, không bị tính là doanh thu bán hàng. Đoạn tóm tắt trên cùng do Claude viết, nhưng mọi số tiền và mã đơn đều được kiểm lại với số của hệ thống trước khi hiện." |
| 0:55–1:40 | Ngoại lệ → mở **ORD-00047** (P2, quá hạn 78 ngày, +418.460 đ). Chi tiết ca: đường đi của tiền (J&T thu 436.000, phí 17.540, vận đơn giao 03/09, chưa settlement, chưa báo có), dòng "payout 14/09/2026 · hết ân hạn 15/09/2026", danh sách bằng chứng. Khung AI: quay đúng nội dung tag có (xem "Trước khi quay"). | "Ca đầu tiên là **đòi tiền**. J&T đã giao hàng ngày 3/9 và thu hộ 436 nghìn. Theo hợp đồng, hạn nộp là 14/9, ân hạn đến 15/9. Đến ngày chốt vẫn chưa có tiền về, quá hạn 78 ngày. Trừ phí hãng 17.540 đồng thì số cần đòi là 418.460 đồng. Mọi con số đều trỏ về mã bản ghi gốc." |
| 1:40–2:00 | Kéo tới đề xuất **Đòi tiền → J&T Express · 418.460 đ · 1 người duyệt · không đổi sổ**, mở nháp claim. **Đổi phiên** → vai trò **Người duyệt**, đội vận chuyển → chọn tên trong danh sách (vd. **Ops vận chuyển 1**) → **Duyệt**. Trạng thái chuyển sang sẵn sàng thực hiện thủ công, ca hiện khung **Đang theo dõi … Kiểm lại ngày 11/12/2026**. | "Hệ thống soạn sẵn thư đòi, kèm mã vận đơn. Dưới một triệu và không đổi sổ nên một người duyệt là đủ, và phải duyệt bằng tên. Duyệt xong, app không tự gửi. Người phụ trách gửi claim ngoài hệ thống, còn ca vẫn mở và được theo dõi đến khi tiền về." |
| 2:00–2:25 | Quay lại **Ngoại lệ** MCH-018, bật công tắc **Hiện tiền đang về**, mở **ORD-02186**: IN_TRANSIT 120.990 đ, P5, quá hạn 0, "Kiểm lại 04/12/2026", "Không cần hành động." | "Ca thứ hai là **chờ**. Đơn GHTK đặt tối thứ Bảy 21/11, tiền dự kiến về 2/12, ân hạn đến 3/12. Hôm nay mới là ngày chốt nên chưa trễ. 120.990 đồng đang trên đường về, không phải tiền mất, nên hệ thống không đòi ai. Nó chỉ hẹn kiểm lại ngày 4/12." |
| 2:25–3:05 | **Đổi phiên** → **Kế toán**, `MCH-011`. Tổng quan: **Tiền của khách 1.720.047 đ (2 ca)**, hàng đợi P1 đầu tiên **ORD-00373 −922.807**. Mở chi tiết: hai giao dịch VNPAY 931.000 đ cách nhau 3 phút, cả hai nằm trong STL-00203, ngân hàng báo có 1.845.614 đ. Ba đề xuất: **Hoàn tiền 931.000 (1 người)**, **Điều chỉnh sổ 931.000 (2 người, đổi sổ)**, **Đòi VNPAY phí 8.193 (1 người)**. | "Ca thứ ba là **trả tiền cho khách**, và nó luôn đứng đầu. Khách bị trừ 931 nghìn hai lần qua VNPAY, cách nhau ba phút. Ngân hàng đã nhận cả hai lần, nên shop đang giữ thừa 922.807 đồng của khách. Hệ thống đề xuất hoàn đúng lần thu sau về nguồn khách đã trả, ghi bút toán treo, và đòi VNPAY trả lại phí." |
| 3:05–3:20 | Ở đề xuất **Đòi VNPAY 8.193 đ**, người duyệt bấm **Từ chối** mà để trống lý do → app chặn. Gõ lý do rồi mới gửi được (hoặc bỏ dở, không bắt buộc lưu). | "Từ chối cũng phải có lý do. Bỏ trống là không qua được. Lý do được ghi vào nhật ký." |
| 3:20–3:55 | **Đổi phiên** → **Chủ shop**, `MCH-005`. Ngoại lệ → **ORD-01319** "P3 · Báo có chưa gắn được vào đơn". Chi tiết: PAY-001320 còn chờ 178.000 đ, BNK-000234 178.000 đ ngày 19/10, "Ứng viên: cùng shop, đúng số khách phải trả, từ 19/10/2026 đến 22/10/2026". Đề xuất **Điều chỉnh sổ → Kế toán shop · 178.000 đ · 2 người duyệt · đổi sổ** (Nợ 112 / Có 131). Bước 1: **Đổi phiên** → **Người duyệt**, đội đối soát ngân hàng → **Đối soát ngân hàng 1** duyệt. Bước 2: **Đổi phiên** → **Chủ shop MCH-005** duyệt. Chỉ ra ô chọn tên ở bước 2 không còn người đã duyệt bước 1. | "Ca thứ tư là **khớp**. Khách chuyển khoản 178 nghìn nhưng không ghi nội dung, nên tiền đã về mà đơn vẫn treo. Trong cùng shop, đúng số tiền, trong ba ngày làm việc chỉ có một ứng viên. Hệ thống đề xuất gắn khoản này vào đơn và cấn công nợ, chứ không đòi khách trả lần hai. Vì đổi sổ nên cần hai người khác nhau: người đối soát rồi đến chủ shop. Một người không thể duyệt hai lần." |
| 3:55–4:15 | Vẫn MCH-005 → **Chia sẻ** (trang "Quyền chia sẻ"): nhãn **Chưa cấp quyền**, bản tóm tắt cục bộ ghi "Cần có sự đồng ý của chủ shop". Chọn **Chủ shop MCH-005** ở "Người đồng ý", tick ô đồng ý → **Ghi nhận đồng ý** → nhãn **Đã cấp quyền**, hiện nút **Thu hồi quyền**. Bấm **Chuẩn bị gói chia sẻ (mô phỏng)** → số doanh thu đã xác minh và số đơn khớp. Bấm **Nhật ký** → hai dòng "Đã cấp quyền chia sẻ", "Đã chuẩn bị bản tóm tắt", người thực hiện "Chủ shop MCH-005 · chủ shop". | "Doanh thu đã xác minh có thể giúp shop vay vốn, nhưng chỉ khi chủ shop đồng ý. Chưa đồng ý thì nút chia sẻ bị khóa. Đồng ý có mục đích rõ, ghi lại, và thu hồi được bất cứ lúc nào. Ngân hàng chỉ thấy con số tổng, không thấy từng đơn hay thông tin khách." |
| 4:15–4:30 | **Đổi phiên** → **Chủ shop** `MCH-018` → **Kênh thanh toán**: bảng Website 32 đơn, phí hiệu dụng 2,56%, tỷ lệ lỗi 25%; POS 27 đơn, 0,77%. Mở thẻ **Ưu tiên 1 · Bổ sung · WEB** → **VPBank · MerchantQR (VietQR Pay)**, chỉ nhãn "[Nguồn biểu phí · 24/07/2026]". | "Cuối cùng là kênh nào hợp với shop. Kênh web có 10 trên 32 đơn là COD, và 2 ca hãng đã thu mà chưa nộp. Gợi ý là thêm QR trả trước lúc đặt đơn. Thẻ VPBank nói rõ khác gì, khi nào hợp hơn, kèm nguồn biểu phí, và không thay được COD cho khách chỉ muốn trả khi nhận hàng." |
| 4:30–4:45 | Màn kết: tên đội, câu thông điệp, đường dẫn repo. | "AI đọc và đề xuất, quy tắc tính tiền, con người duyệt và thực hiện. Biết khi nào cần đòi, khi nào phải trả, và khi nào chỉ cần chờ. Vua Cỏ Lau, cảm ơn ban giám khảo." |

## Ghi chú cho người dựng

- Nếu khung AI ở ORD-00047 có kết quả từ cache, thêm 10 giây ở cảnh 0:55: đọc câu giải thích của AI và
  chỉ ra mã bằng chứng được trích. Bù thời gian bằng cách cắt cảnh từ chối (3:05–3:20), vì cảnh này
  không bắt buộc. Không có cache thì không nói "AI phân tích".
- Từ #78 (19/12) khung Lộc ở Tổng quan MCH-018, MCH-011, MCH-005 mở sẵn **AI tóm tắt** đọc từ
  `ai_cache/owner_summary/`. Cửa hàng khác hiện tóm tắt theo mẫu, ghi "Lộc soạn theo mẫu": khi đó không
  gọi là AI. Thẻ **Tín hiệu cho ngân hàng** ở cuối Tổng quan (#75) có thể quay thêm 5 giây trước cảnh
  Quyền chia sẻ nếu còn thời gian.
- Muốn cắt xuống 4:00: rút cảnh tổng quan MCH-018 (0:35–0:55) còn 10 giây và cảnh kênh còn 10 giây.
- Ảnh tham chiếu từng màn hình nằm ở thư mục nộp bài `submission/screenshots/` (không commit vào repo).
- Muốn kiểm số trước khi quay: `.venv/bin/python -m mra.cli case ORD-00047 --merchant MCH-018` (và
  tương tự cho ORD-00373/MCH-011, ORD-02186/MCH-018, ORD-01319/MCH-005); `make oracle` phải xanh.
