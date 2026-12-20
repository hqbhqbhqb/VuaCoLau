# Câu hỏi gửi Q&A chính thức (BA-01)

Người soạn: Minh Bùi (BA) · Người duyệt: Duy · Cập nhật: 12/12/2026 · Người gửi lên kênh BTC: Bảo (PM-04, hạn 12/12)

**Trước khi gửi:** đọc clarifications log mới nhất của BTC và gạch các câu đã có trả lời. Thứ tự ràng buộc khi nguồn mâu thuẫn: clarifications log > case study > gói dữ liệu [ĐỀ tr.6 §9].

**Cách dùng cột "Mặc định":** chừng nào BTC chưa trả lời, cả team làm theo mặc định. Mọi mặc định đều đảo ngược được. Khi có trả lời, Minh cập nhật file này, `docs/METHOD.md` và báo Hiếu để sửa oracle nếu cần.

**Ký hiệu:** [ĐỀ tr.x] case PDF · [BK tr.x] booklet · [DATA] gói dữ liệu. Cột "Đợt 1" đánh dấu các câu ảnh hưởng phạm vi, cần gửi trước (PM-04 yêu cầu ≥ 6 câu).

**Đợt 1 (gửi 13/12 23:57): 5 câu, gồm Q01, Q02, Q03, Q13, Q14.** Q15 và Q17 đã có trả lời. Bảo bỏ Q12 (VPBank không phải sàn TMĐT, mặc định đã đủ) và Q16 (đội đã chốt Claude API, ADR-003). Q13 thay vào vì liên quan Workshop #2.

## A. Quy tắc tính tiền và phân loại

| # | Câu hỏi | Mục đề liên quan | Vì sao phải hỏi | Mặc định nếu chưa có trả lời | Đợt 1 |
|---|---|---|---|---|---|
| Q01 | Net hợp đồng của payment `partial`/`held`: tập luyện tập để trống net và ngày, nhưng SAMPLE-11 và SAMPLE-14 trong worked examples lại có số. Team theo bên nào? | Phụ lục A [ĐỀ tr.8]; practice_set; worked_examples [DATA] | Quyết định Forecast có tính net/ngày cho 33 đơn hay không | Theo tập luyện tập: để trống net và ngày. Bước Evaluate tính riêng "số tiền tham chiếu" để định mức exposure | ✔ |
| Q02 | Với `held`/`partial`, Phụ lục A không cho ngày payout. Vậy dùng mốc nào để kết luận "đã quá ân hạn" cho `PROVIDER_HOLD` và `PARTIAL_PAYMENT`? | Phụ lục A [ĐỀ tr.8]; root_causes.csv [DATA] | Định nghĩa `PROVIDER_HOLD` cần biết đã quá ân hạn chưa | Dùng "lịch dự kiến nội bộ": áp cùng SLA + cutoff lên thời điểm giao dịch, chỉ để mở case. Không hiển thị là expected payout date | ✔ |
| Q03 | Thẻ không khớp tuyến nào (nội địa / quốc tế): xác nhận forecast để trống net và exposure tính theo tuyến nội địa, ghi nhãn giả định? | Phụ lục A, mục Card rail [ĐỀ tr.8]; reconciliation-rules.md [DATA] | Tránh hai nguồn hiểu khác nhau (ORD-00223) | Để trống net + cờ `RAIL_UNRESOLVED`; ngày vẫn tính; exposure theo tuyến nội địa, ghi "giả định" | ✔ |
| Q04 | `ORDER_MAPPING_ERROR`: exposure ghi trên đơn nào: đơn OMS tưởng đã thu, hay đơn mà mã cổng trỏ tới? | §6.2 Evaluate [ĐỀ tr.3–4]; root_causes.csv [DATA] | Gói dữ liệu không có ví dụ mẫu cho mã này; ghi sai đơn sẽ đếm đôi exposure | Quy ước D-07: một case cho cả cặp. Đơn đúng theo mã cổng: exposure 0. Đơn OMS gắn nhầm: exposure + số khách phải trả của đơn đó. Cả hai là đổi sổ, cần 2 người duyệt | |
| Q05 | Một đơn có nhiều vấn đề cùng lúc (ví dụ thiếu ship và chưa ghi phí) thì gán một hay nhiều root cause? | §6.2 Evaluate [ĐỀ tr.4] | Ảnh hưởng UI, cách đếm KPI và oracle | Một mã chính theo thứ tự ưu tiên (tiền của khách → at risk → accounting); các vấn đề khác ghi là phụ | |
| Q06 | Khoản `penalty` khi giao hàng thực sự trễ hơn `promise_deliver_by` có phải là hợp lệ (không phải exception) không? | root_causes.csv, `PAYOUT_NETTING` [DATA] | Định nghĩa chỉ nói ca giao đúng hạn | Giao trễ → penalty hợp lệ, trừ vào net. Giao đúng hạn → `PAYOUT_NETTING` | |
| Q07 | Claim COD đòi phần net sau phí hãng: xác nhận? | Phụ lục A [ĐỀ tr.8] | Ảnh hưởng trực tiếp số đòi ở ORD-00047 | Có: đòi net sau phí hãng (418.460 VND cho ORD-00047) | |

## B. Quy trình duyệt và bảo vệ người dùng

| # | Câu hỏi | Mục đề liên quan | Vì sao phải hỏi | Mặc định nếu chưa có trả lời | Đợt 1 |
|---|---|---|---|---|---|
| Q08 | "Any change to the books" gồm những gì? Bút toán đi kèm một refund hay claim (ví dụ ghi phải trả khách) có tính là đổi sổ không? | §6.4 [ĐỀ tr.4] | Quyết định ca nào cần người duyệt thứ hai | Mọi đề xuất có bút toán hoặc điều chỉnh công nợ, doanh thu, VAT đều là đổi sổ → maker-checker | |
| Q09 | Ngưỡng "above VND 1,000,000": đúng bằng 1.000.000 thì cần 1 hay 2 người duyệt? | §6.4 [ĐỀ tr.4] | Ca biên trong test | Lớn hơn hẳn 1.000.000 mới cần 2 người; bằng 1.000.000 → 1 người | |
| Q10 | Thu 2 lần (`DUPLICATE_CAPTURE`): đề xuất hoàn số gộp khách đã trả (931.000) hay số net (922.807)? Phí cổng của lần trùng ai chịu? | §6.2 Recommend [ĐỀ tr.4]; Banking notes [ĐỀ tr.11]; SAMPLE-10 [DATA] | Exposure theo worked example là net, nhưng khách đã trả số gộp | Hoàn trọn số gộp lần thu sau cho khách; đòi phí trùng riêng với cổng; exposure hiển thị theo quy ước là −922.807 | |
| Q11 | Hạn phản hồi chargeback dùng số ngày nào? BTC có cung cấp tham số hay team tự tìm nguồn? | Banking notes [ĐỀ tr.10] | Đề yêu cầu agent theo dõi hạn | Tham số `CHARGEBACK_RESPONSE_DAYS` trong `config.py`, ghi nhãn "giả định" cho đến khi có nguồn có ngày | |

## C. VPBank và gợi ý kênh

| # | Câu hỏi | Mục đề liên quan | Vì sao phải hỏi | Mặc định nếu chưa có trả lời | Đợt 1 |
|---|---|---|---|---|---|
| Q12 | Gợi ý **giữ** kênh sàn (Shopee/TikTok/Lazada) có cần kèm phương án VPBank không, khi sàn không phải dịch vụ thanh toán thuần? | §6.3 [ĐỀ tr.4] | Ảnh hưởng phạm vi REC-01 | Chỉ kèm khi gợi ý gọi tên một dịch vụ thanh toán hoặc thu tiền | |
| Q13 | Nếu không có nguồn công khai về phí/SLA của VPBank, team được dùng số giả định có lý do không? BTC có cung cấp thêm thông tin sau Workshop #2 không? | §6.3 [ĐỀ tr.4]; vpbank snapshot [DATA] | Snapshot không có phí và SLA | Dùng nguồn công khai có ngày; không có thì ghi "[GIẢ ĐỊNH]" + lý do; không dùng phí sandbox | ✔ |

## D. Nộp bài, công cụ và dữ liệu

| # | Câu hỏi | Mục đề liên quan | Vì sao phải hỏi | Mặc định nếu chưa có trả lời | Đợt 1 |
|---|---|---|---|---|---|
| Q14 | Repo được để private không? Cần mời tài khoản GitHub nào của BTC? Có được để dataset trong repo không? | §8 #9 [ĐỀ tr.5]; [BK tr.24] | Lộ dataset bị trừ 10–20 điểm | Private; mời khi có tên; không commit dataset; README hướng dẫn đặt ZIP chính thức vào `data/raw/` | ✔ |
| Q15 | Dùng trợ lý AI lập trình (gửi đoạn dữ liệu lên nhà cung cấp mô hình) có bị coi là chia sẻ dataset không? Agent gửi gói bằng chứng đã che tên lên API mô hình có được không? | §6.4 [ĐỀ tr.4]; [BK tr.24] | Ảnh hưởng cả cách làm việc của team lẫn kiến trúc AI | Trợ lý AI chỉ nhận schema và vài dòng đã che, không nhận file dataset. Agent chỉ gửi gói bằng chứng đã che của đúng merchant đang xử lý | Đã có trả lời, không gửi |
| Q16 | Có hạn chế nhà cung cấp LLM không? Có credit AWS/Bedrock hoặc Kiro không? | §8 #8 [ĐỀ tr.5] | Ảnh hưởng chi phí và Prompt doc | Dùng Claude API; Kiro tùy chọn | ✔ |
| Q17 | Video: upload file hay nộp link? Dịch vụ nào? Giới hạn dung lượng form? | §8 #11 [ĐỀ tr.6] | Ảnh hưởng khâu nộp ngày 23/12 | MP4 trong ZIP nếu dưới giới hạn, kèm link dự phòng (Drive, ai có link đều xem được) | Đã có trả lời, không gửi |
| Q18 | Form nộp có cho nộp lại không? Nếu nộp nhiều lần thì bản nào được chấm? | §9 [ĐỀ tr.6]; [BK tr.23, tr.29] | Booklet chưa nói rõ | Coi như chỉ nộp một lần, trước 15:00 ngày 23/12 | |
| Q19 | Ca team tự chọn có được dùng đơn nằm trong tập luyện tập không? | §7 [ĐỀ tr.5] | Tránh bị coi là lấy đáp án có sẵn | Chọn đơn ngoài tập luyện tập (ORD-01319 nằm ngoài) | |
| Q20 | API Specification dạng Markdown/PDF một trang cho service layer nội bộ có được chấp nhận không? | §8 #7 [ĐỀ tr.5] | Tránh làm thừa | Có ("One page is acceptable") | |
| Q21 | Có phải nộp gì qua BuildToLaunch không? Hoạt động trên BuildToLaunch có được chấm không? | [BK tr.13] | Ảnh hưởng cách team ghi nhận tiến độ | Dùng đầy đủ theo booklet | |

## Theo dõi trả lời

| # | Ngày gửi | Trả lời của BTC (tóm tắt + link) | Ngày trả lời | Mặc định có đổi không | Việc cần sửa (METHOD / oracle / code) |
|---|---|---|---|---|---|
| Q01 | 13/12 23:57 (Bảo nhắn liên lạc BTC qua Messenger, có ảnh chụp) | Chờ trả lời | | | |
| Q02 | 13/12 23:57 (như trên) | Chờ trả lời | | | |
| Q03 | 13/12 23:57 (như trên) | Chờ trả lời | | | |
| Q13 | 13/12 23:57 (như trên) | Chờ trả lời | | | |
| Q14 | 13/12 23:57 (như trên; chỉ hỏi tài khoản GitHub của BTC và thời điểm mời) | Chờ trả lời | | | |
| Q16 | Không gửi (diễn giả VPBank trả lời trong Workshop #2) | Không giới hạn model, dùng model nào cũng được miễn hiệu quả; có nhắc Bedrock của AWS. Ý kiến diễn giả, chưa phải clarifications log. Xem [ghi chú Workshop #2](workshop2_notes.md) | 14/12 | Không: vẫn Claude API (ADR-003) | Không |
| Q15 | Không gửi (Bảo hỏi trực tiếp) | Quy định chỉ cấm để lộ dataset cho người ngoài; được đưa dataset cho trợ lý AI đọc. Trả lời qua tin nhắn, có ảnh chụp | 12/12 | Có: bỏ giới hạn "chỉ schema và vài dòng đã che" cho trợ lý AI. Dùng tài khoản riêng, tắt cho phép huấn luyện, không chia sẻ link chat | Không đổi code; sản phẩm vẫn che PII |
| Q17 | Không gửi | Không giới hạn dung lượng file nộp; cách nộp link GitHub và video công bố cùng link nộp bài (thông báo chung) | 12/12 | Giữ: MP4 trong ZIP. Chờ hướng dẫn nộp | Không |

## Xác nhận nghiệp vụ ca biên tạm tính (QA-04 → QA-09)

Người xác nhận: Minh Bùi (BA) · Ngày: 19/12/2026 · Nguồn đối chiếu: `tests/oracle/edge_cases.yaml` trên `main`, `docs/qa/QA-09.md`, `docs/HANDOVER.md` §6 (GĐ-7/D-07, GĐ-8), Q04 và Q11 ở trên.

BA chỉ xác nhận quy tắc nghiệp vụ, không đặt số mới và không sửa oracle. Hiếu là người bỏ cờ `status: tentative` trong oracle nếu đồng ý.

| Ca | Đơn | Nội dung xác nhận | Kết luận BA | Còn mở |
|---|---|---|---|---|
| E17 | ORD-01482 (A) · ORD-01483 (B), MCH-031 | D-07: một ca cho cả cặp. B nhận tiền theo mã cổng → exposure 0, ngày payout 27/10, hết ân hạn 28/10 (hoàn tất Chủ nhật 25/10, dời sang thứ Hai, MoMo SLA 1 ngày làm việc). A mở lại công nợ → exposure +1.918.000. Hai book_correction, mỗi cái 2 người duyệt | **Xác nhận** | Q04 chưa có trả lời BTC |
| E21 | ORD-01236 (A) · ORD-01237 (B), MCH-029 | D-07 như trên. B exposure 0; A exposure +4.884.000. Hai book_correction × 2 người | **Xác nhận** | Q04 |
| E22 | ORD-00408 (A) · ORD-00409 (B), MCH-007 | D-07 như trên. B exposure 0; A exposure +125.000. Dưới ngưỡng 1.000.000 nhưng là đổi sổ nên vẫn 2 người duyệt (mặc định Q08) | **Xác nhận** | Q04 |
| E24 | ORD-01219, MCH-001 | CHARGEBACK sau payout. Exposure +339.000 = 239.000 + 100.000 theo dòng ghi nợ ngân hàng của ca. Một claim (1 người) + một book_correction Nợ 138 / Có 112 (2 người). Hạn phản hồi = ngày ghi nợ + `CHARGEBACK_RESPONSE_DAYS` (7 ngày), khóa `next_check_date` theo tham số này | **Xác nhận toàn bộ** | Số 7 ngày vẫn là **[Giả định]** (GĐ-8, Q11): chưa có nguồn công khai có ngày. Có nguồn hoặc trả lời BTC thì đổi tham số trong `config.py` và Hiếu cập nhật `next_check_date` |
| E26 | ORD-00104, MCH-040 | Đã đóng ở QA-09 theo xác nhận của Bảo (PR #5) và Duy (PR #51): tiền mặt SLA 0, giờ chốt 24; payout 04/09, hết ân hạn 07/09. Mã CASH_DRAWER_SHORT, exposure +50.000 | **Đồng ý, không cần xác nhận thêm** | Không |

Lý do giữ D-07: tiền đã về đúng đơn B, nên ghi exposure ở B sẽ đếm đôi. Đơn A chưa thu được tiền nên công nợ 131 mở lại theo số khách phải trả. Mọi bút toán đều chỉ là **đề xuất**, người duyệt bằng tên mới thực hiện; agent không tự ghi sổ. Nếu BTC trả lời Q04 khác, đảo ngược theo HANDOVER §6 (`rules_bank_cash_mkt.py` và oracle E17/E21/E22).
