# Workshop #2 · ghi chú PO-05

**Bản chuẩn bị trước buổi.** Lịch Vòng 2 hiển thị 19:00 ngày 14/12/2026 (GMT+7), giờ còn chờ Ban tổ chức xác nhận. Duy ghi chú và điểm danh khi tham dự. Bảo duyệt bản sau buổi. [Lịch Vòng 2](https://buildtolaunch.org/org/hack4biz/programs/round-2-mvp)

## Cần xác nhận với VPBank và BTC

| Chủ đề | Câu cần xác nhận | Ảnh hưởng nếu có trả lời mới |
|---|---|---|
| Kỳ vọng với đề xuất kênh | VPBank muốn thấy sản phẩm hoặc tiêu chí so sánh nào cho nhóm merchant nhỏ bán qua COD và chuyển khoản/QR? | Minh đối chiếu với BA-05. Duy cập nhật REC-01 và ADR-002 nếu tiêu chí làm thay đổi phân khúc hoặc kênh trọng tâm. |
| Phí và thời gian tiền về (Q13) | Có nguồn chính thức cho phí hoặc SLA của VPBank không? Với thông tin thiếu, đội có thể dùng giả định có lý do và ghi nhãn rõ không? | Trước khi có câu trả lời, dùng nguồn công khai có ngày. Nếu thiếu, ghi `[GIẢ ĐỊNH]` và lý do, không dùng phí sandbox. |
| Các câu hỏi đội đã gửi | Kiểm tra có phản hồi mới cho Q01–Q03 về đối soát hoặc Q14 về quyền truy cập repo dự thi không. | Chuyển nguyên ý đã xác nhận vào nhật ký Q&A. Báo chủ task liên quan nếu cần đổi cách tính, kiểm thử hoặc bàn giao. |

## Ghi sau buổi

- **Điểm mới và nguồn:** ghi người hoặc đơn vị xác nhận, nội dung, và link hoặc mốc thời gian.
- **Ảnh hưởng phạm vi:** đối chiếu với ADR-001 và ADR-002. Nếu có thay đổi, ghi quyết định đã được Duy và Bảo chốt để đưa vào PO-06.
- **Việc cần đổi:** cập nhật mục “Theo dõi trả lời” trong [nhật ký Q&A](qa_questions.md), ghi người thực hiện và hạn cho từng thay đổi. Cập nhật [ADR](../DECISIONS.md) khi có quyết định được xác nhận.
- **Điểm danh:** chờ Duy tham dự và xác nhận trên trang Vòng 2.

## Kết quả buổi 14/12/2026 (19:24–19:58, ghi từ transcript)

**Diễn giả:** chuyên gia phát triển giải pháp AI của VPBank. **Nguồn:** bản ghi buổi webinar "Hack4Biz x VPBank – Into the Banking World with AI". Đây là ý kiến chia sẻ trong buổi, **chưa phải clarifications log** của BTC. Bảo tổng hợp, Duy rà lại.

### Điều VPBank nói, và đội đã khớp hay chưa

| # | Ý chính của diễn giả | Đội đang làm | Việc cần làm |
|---|---|---|---|
| 1 | Làm theo 2 giai đoạn. Giai đoạn 1: AI **chỉ đọc**, chỉ ra chỗ lệch, người xác nhận. Giai đoạn 2, khi đã đủ trưởng thành sau thời gian dài kiểm chứng: mới cho cập nhật số liệu, vẫn phải có người duyệt, lưu vết và **khôi phục được**. | Khớp. App chỉ đề xuất; trạng thái `ready_manual` = thực hiện thủ công ngoài hệ thống; audit nối bằng chứng. | Deck/BRD gọi tên rõ "Giai đoạn 1 – chỉ đọc và đề xuất" và đặt giai đoạn 2 vào roadmap (ghi sổ có duyệt + hoàn tác). Bảo (PM-08/09), Duy (BRD). |
| 2 | AI **không tự thực hiện giao dịch tài chính**, không tự giải ngân. | Khớp guardrail "chỉ đề xuất" (AI_DESIGN §1). | Dùng nguyên câu này trên slide AI & guardrail. |
| 3 | Với đối soát doanh thu, VPBank dùng **mô hình truyền thống/quy tắc** cho phần đối soát; điều nhạy cảm không phải số tiền mà là **số tiền đó gắn với merchant nào**. | Khớp hướng: engine quy tắc quyết định số tiền và ngày; AI chỉ giải thích trên gói đã che. | Duy (AI-05) cân nhắc thay tên merchant bằng mã (`MCH-xxx`) trong gói gửi model; hiện tên tổ chức của merchant được giữ nguyên (AI_DESIGN §8). Đổi gói sẽ làm mất cache, nên quyết trước khi chạy `live` cho 4 ca demo. |
| 4 | Bảo mật khi dùng model bên ngoài: **che dữ liệu trước khi gửi, khôi phục lại sau khi nhận** (mask → gọi model → unmask); về pháp lý thì có NDA giữa tổ chức. | Đã che PII theo token ổn định. | Kiểm UI hiện lại tên thật cho người dùng đã đăng nhập đúng merchant (unmask chỉ ở tầng hiển thị), còn prompt/log/cache vẫn che. Nói rõ trong Prompt doc + video. |
| 5 | Biết AI đúng hay không: **test AI trên bộ ca lớn + người nghiệp vụ xác nhận**; sản phẩm luôn có lỗi, tối ưu liên tục theo phản hồi. | Có oracle (QA-01..05), eval AI-07, guardrail. | Slide "Chúng tôi kiểm thế nào": số ca test, 50/50 practice, 0 vi phạm PII, % đồng thuận AI–rule. |
| 6 | Chứng minh giá trị bằng **ROI**: thời gian người làm 1 ca × số ca → số giờ → số nhân sự → số tiền tiết kiệm. | Chưa có trong BRD. | Minh (mô hình tài chính) dựng phép tính. Dữ liệu đội có: 359 ca ngoại lệ / 2.400 đơn (`run_summary.json`). Thời gian thủ công 30–60 phút/ca là con số diễn giả nêu, ghi [GIẢ ĐỊNH]. |
| 7 | Mô hình kinh doanh thực tế với VPBank: **miễn phí**, chi phí nằm trong dự án; lợi ích là tăng CASA, dòng tiền qua VPBank, bán chéo và cho vay. Không thu phí premium. | Phù hợp tính năng chia sẻ doanh thu đã xác minh có đồng ý (DEV-13). | BRD + slide giá trị cho VPBank: free cho merchant VPBank → CASA + dữ liệu dòng tiền làm căn cứ cấp hạn mức. Minh, Bảo. |
| 8 | Hộ kinh doanh chỉ quan tâm 2 thứ: **kiếm thêm tiền** và **làm đúng thuế**. Tài sản sẵn có của VPBank là máy POS/QR: 100% giao dịch đi qua đó là căn cứ cho vay. | Câu chuyện "tiền về đủ, đúng hạn" + chia sẻ doanh thu cho ngân hàng. | Đóng khung lời giới thiệu: "giúp chủ shop không mất tiền và có số doanh thu đáng tin để vay vốn". Đề xuất kênh nhấn MerchantQR/POS của VPBank (REC-01, BA-05). |
| 9 | Tách **quy tắc/biểu phí** khỏi AI; khi sàn, ví, hãng vận chuyển đổi phí hay lịch trả tiền thì cập nhật theo **ngày hiệu lực**. | Khớp: hợp đồng tra theo ngày hiệu lực (DEV-04); AI không giữ biểu phí. | Slide kiến trúc: "Biểu phí là dữ liệu có ngày hiệu lực, không nằm trong prompt". Roadmap: cảnh báo khi đối tác đổi biểu phí. |
| 10 | Để AI học từ kế toán: **ghi lại cách người dùng xử lý thật** (duyệt, sửa, từ chối, lý do), dùng làm dữ liệu cải tiến sau này. | Đã có audit + comment khi duyệt/từ chối, `edit_draft`. | Ghi lý do từ chối thành trường bắt buộc nếu UI cho phép (Hiếu, UI); roadmap: dùng nhật ký này để cải thiện đề xuất. Không thêm việc mới vào MVP nếu lệch lịch. |
| 11 | Quy trình duyệt cho khách nhỏ phải gọn: khách chỉ muốn biết **còn thiếu gì** và nhận trả lời ngay. Nhiều tầng duyệt chưa chắc giảm rủi ro. | Duyệt 1 người, 2 người khi > 1.000.000 đ hoặc đổi sổ; DESIGN.md ưu tiên rõ ràng. | Màn chi tiết ca hiện rõ "thiếu bằng chứng gì" (`missing_evidence`) — DEV-14. |
| 12 | Không giới hạn model: dùng model nào cũng được miễn hiệu quả (có nhắc Bedrock do AWS tài trợ). | Dùng Claude (ADR-003). | Trả lời Q16 → cập nhật nhật ký Q&A. |
| 13 | Câu hỏi của đội khác: "tiền mặt tại quầy nên làm cùng màn hình hay để sau?" — diễn giả hẹn chuyên gia trả lời qua BTC. | Engine có `CASH_DRAWER_SHORT`. | Theo dõi câu trả lời BTC gửi; nếu có thì ghi vào nhật ký Q&A. |

### Không đổi phạm vi

Không ý nào ở trên buộc đổi ADR-001..004 hay SCOPE_FREEZE. Phần lớn là **cách kể chuyện** (deck, BRD, video) và vài chỉnh nhỏ trong việc đang có (AI-05, DEV-14, UI). Việc nào làm lệch lịch đường găng thì để roadmap.

### Câu nói đáng dùng lại trên slide

- AI giai đoạn đầu chỉ đọc và chỉ ra; con người xác nhận, rồi mới tới ghi sổ.
- AI không tự thực hiện giao dịch tài chính.
- Dữ liệu nhạy cảm là "số tiền này của merchant nào", nên đối soát dùng quy tắc, AI chỉ giải thích trên bằng chứng đã che.
