# Changelog

Ghi theo PR đã merge vào `main`, nhóm theo ngày merge (giờ Việt Nam). Số `#n` là PR trên GitHub.

## v1.0.0-round2 · bản dự thi · thay đổi ngày 21–23/12/2026

- Giao diện: #96 giao diện tối mới cho cả app · #99 trang chào ngắn hơn (bỏ nhãn demo, nút tạm dừng, danh sách bước,
  dòng phiên bản). Sửa bố cục trên điện thoại, ẩn menu trang mặc định của Streamlit; trang Chi tiết ca hiện phiếu
  duyệt và nhật ký bằng tiếng Việt dễ đọc, ghi rõ số người duyệt áp dụng là số ở từng đề xuất.
- Tài liệu: tách sơ đồ tuần tự thành năm sơ đồ, mỗi luồng một sơ đồ (`docs/diagrams/sequence_1` đến `sequence_5`) ·
  #98 kịch bản video tiếng Anh khớp bản quay lại · #97 bỏ khỏi repo bộ skill thiết kế AI dùng chung.
- Tóm tắt AI cho chủ shop: prompt `owner-v3` tách số tiền đề xuất hoàn cho khách khỏi tiền của khách shop đang giữ
  sau phí; tạo lại 3 bản tóm tắt trong cache.
- Guardrail: G3 kiểm cả số tiền trong phần giải thích và chặn số viết tắt ("5 triệu"), S1 cũng chặn số viết tắt; G4 bắt
  thêm cách nói như đã làm xong ("vừa hoàn"); G9 chặn thêm lời đề nghị đòi hoặc hoàn tiền khi tiền còn đang về.
- Luật: đơn đã có khoản hoàn thì không đề xuất hoàn lần nữa; khách trả làm nhiều lần chưa vượt số phải trả thì không
  là thu trùng; báo có khác net settlement thì chuyển người xem. Mã, số tiền và đề xuất của 2.400 đơn không đổi; nháp
  của ORD-01090 có thêm một câu về phần hoàn lớn hơn số khách trả.
- Duyệt: từ chối một đề xuất phụ không làm ca rời khỏi theo dõi; ghi chú duyệt được che thông tin người mua trước khi
  lưu; không duyệt được cả hai phương án của ca thanh toán một phần (HTTP 422); quyết định trên đề xuất đã thay đổi
  hoặc hai quyết định cùng lúc thì chỉ một được nhận (HTTP 409).
- #100 gồm các mục Tóm tắt AI, Guardrail, Luật và Duyệt ở trên; `make test` 602 passed.
- 23/12, sau `1045c13` (rà soát lần cuối):
  - Kênh thanh toán: mọi kênh của 40 shop có gợi ý kèm so sánh VPBank (151 gợi ý); thẻ cổng dùng phí của thẻ, ví và QR qua
    cổng, không dùng phí cả kênh; thẻ EcomPay ghi đủ phí theo giao dịch và phí duy trì.
  - #103 bố cục mới cho trang Chi tiết ca và trang Phê duyệt (Hiếu): mã lỗi nằm ở mục Bằng chứng, mỗi lần mở một đề xuất,
    phiếu duyệt phải xác nhận trong hộp thoại; trang Phê duyệt chia Chờ duyệt, Theo dõi, Đã đóng và lọc theo mã đơn, bước duyệt.
  - Điện thoại: menu mở bằng nút và trượt ra trên màn hình rộng tối đa 620 px.
  - Chi tiết ca: tên lỗi tiếng Việt, AI có đồng ý với hệ thống không, số người duyệt theo từng đề xuất; ẩn câu AI nêu số
    người duyệt không khớp.
  - Guardrail: G2 kiểm cả mã viết trong câu chữ, G3 chỉ nhận trường tiền, G4 và G9 bắt thêm cách nói "hoàn tiền thành công",
    "hãy đòi tiền ngay". 38 câu trả lời đã lưu cho kết quả như cũ.
  - Luật: đơn trả nhiều lần mà lần đầu chưa đủ thì chuyển người kiểm, không đề xuất hoàn. Kết quả 2.400 đơn không đổi.
  - Duyệt: sửa nháp, đổi bộ phận duyệt hay rút rồi lập lại đề xuất thì phiếu cũ mất hiệu lực hẳn, kể cả khi nội dung quay
    về như cũ; nháp mở từ trước không ghi đè được đề xuất vừa đủ người duyệt; phiếu gửi
    từ trang đã cũ (bộ phận duyệt hoặc người sửa nháp vừa đổi) bị từ chối. Mở file kết quả của bản cũ thì phiếu không
    chắc còn đúng phải duyệt lại.
  - Đề xuất bị rút: các trang danh sách và API cũng bỏ phiếu của đề xuất mà engine không còn đưa ra; chạy pipeline cho
    một shop cũng vậy.
  - Nối dữ liệu: thanh toán ghi mã đơn của shop khác thì không nối và báo cần kiểm tra.
  - Tranh chấp thẻ: nhiều lần ghi nợ thì theo hạn sớm nhất; bộ lọc "Đã quá hạn" gồm cả ca quá hạn khiếu nại.
  - Theo dõi: ca đã duyệt mà lần nạp dữ liệu sau đã khớp thì hiện "Đã đóng" (ngoại lệ ghi trong README). Đơn đã hoàn
    tiền chỉ được coi là khớp khi sổ đã đảo đủ doanh thu và thuế GTGT; đơn hủy trả nhiều lần thì chuyển người kiểm.
  - Câu chữ: bỏ nhãn "Cảnh báo AML", sửa câu về những gì ngân hàng thấy.

## 20/12/2026

- #89 sửa chữ hiển thị: thẻ "MerchantQR – QR theo từng đơn" trên màn Kênh thanh toán hiện ghi chú nội bộ
  của đội (câu hỏi Q13); bỏ ghi chú, nghĩa câu giữ nguyên (`src/mra/recommend/vpbank_catalog.yaml`).
- #87 BA xác nhận nghiệp vụ ca biên E17, E21, E22, E24, E26 · #88 HANDOVER theo rc1, thêm ADR-005…008 · #90 tóm tắt AI
  cho chủ shop không nêu số người duyệt (`owner-v2`, kiểm S6; nay thay bằng `owner-v3`) · #91–#95 bản tiếng Anh của tài liệu nộp,
  tách riêng Use Cases & User Stories.

## v1.0.0-rc1 · 19/12/2026

Đóng băng tính năng (DEV-16). Từ đây không thêm tính năng, chỉ sửa lỗi, giao diện và tài liệu. `make test` 550 passed, `make check-cache` 38 file 0 lỗi,
QA-10 lượt đầu 15/16 tại `f4350d5`, mục 02 đạt khi kiểm lại tại `003adea` (#82), rà code 04 §8 đạt 12/12 (`docs/qa/DEV-20.md`).

## 19/12/2026

- #82 QA-10 biên bản kiểm thử M4 (16 mục, lượt đầu 15/16 tại `f4350d5`) và kiểm lại mục 02, 15 tại `003adea`;
  lỗi P1 M4-01 (thiếu cache) không còn tái hiện sau #69. #83 rà code 04 §8 lần 2 (`docs/qa/DEV-20.md`) ·
  #84 QA-11 hồi quy tự động từ clone sạch tại rc1.
- #85 rà nhất quán deck ↔ BRD ↔ code (PO-09): BRD/README/CHANGELOG sửa số liệu, phiên bản app 1.0.0 ·
  #86 QA-11 bấm lại 13 mục §6.2 bằng script trình duyệt, đạt 16/16; README §7 Testing chốt theo rc1 (DOC-04).
- Tính năng mở rộng: #73 EXT-03 ticket vận hành trên Chi tiết ca · #74 EXT-01 AI xin thêm bằng chứng
  một lượt · #75 EXT-05 thẻ Tín hiệu cho ngân hàng · #76 EXT-04 theo dõi ca sau duyệt đến khi engine hết
  thấy lệch + hạn khiếu nại tranh chấp thẻ · #77 EXT-02 server FastAPI bọc `mra.api` · #78 EXT-06 AI
  tóm tắt cho chủ shop (kiểm S1–S5) · #79 EXT-07 nháp cao theo nội dung, nền sáng, tên đội tiếng Việt,
  thêm 4 route chỉ đọc.
- #80 AI-07 eval độc lập 21 ca (mỗi mã gốc một ca chưa dùng để sửa prompt): 21/21 khớp mã chính và số
  tiền, 0 vi phạm G1–G9; `docs/ai_eval.md` có mục Kết luận và giới hạn.
- #68 QA-09 kiểm lại E26, cô lập merchant và che PII.
- #67 DOC-06/AI-07 kiểm hash prompt, báo cáo cache rỗng · #69 AI-07 chạy Claude thật 14 ca: `ai_cache/`,
  `docs/ai_eval.md`; G3 không gộp số tài khoản với số tiền; prompt cấm "thất thoát" ở ca chờ, "đã
  chuyển" ở mọi trường, số tiền lấy từ `records`.
- #70 trạng thái đề xuất bằng tiếng Việt ("Chờ duyệt"), ẩn nút Deploy của Streamlit · #71 BRD §7.1 điền số
  đồng thuận AI · #72 kịch bản video có khung AI của 4 ca demo.
- #81 tài liệu cập nhật theo EXT-01…07 và eval độc lập.

## 18/12/2026

- #64 UI-06 hoàn thiện Nhật ký và trang Quyền chia sẻ · #65 README lệnh eval AI, tài nguyên bên thứ ba ·
  #66 kịch bản video cảnh đồng ý theo giao diện mới.
- #54 UI-06 trang Nhật ký audit (lọc theo ca/người/việc) + trang Đồng ý chia sẻ (nút chia sẻ khóa khi
  chưa đồng ý); DEV-14 bắt buộc ghi lý do khi từ chối · #55 REC-01 gợi ý kênh từ số liệu của cửa hàng
  + thẻ VPBank.
- #56 BA-09 BRD · #57 tài liệu kỹ thuật (sequence diagram, business flow, `docs/API.md`, README §2–8, `make export-prompts`) · #58 AI-07 bộ eval 14 ca + `scripts/ai_eval.py` · #59 VID-01
  kịch bản video · #60 sửa review: kênh POS so với SoftPOS, đếm khớp mã AI, vai trò nhật ký chia sẻ ·
  #61 BA-08 mô hình tài chính (CapEx/OpEx/FTE/NPV/ROI 3 kịch bản) · #62 đếm khớp mã AI khi chỉ mã phụ
  sai · #63 DEV-20 biên bản rà code trước tag.

- Oracle và kiểm thử: #1 QA-01 oracle 3 ca demo · #3 QA-03 pytest oracle practice và demo · #8 QA-05
  ca chuyển khoản ORD-01319 và cô lập dữ liệu giữa shop · #5 QA-04 28 ca biên · #51 QA-08 kiểm thử tích
  hợp, đối chiếu SQL, xáo thứ tự dòng SQLite · #53 sửa CI đỏ sau khi merge oracle.
- Giao diện: #45 UI-02 KPI theo cửa hàng và kênh · #46 UI-03 tổng quan cửa hàng · #49 UI-04 hàng đợi
  ngoại lệ · #52 UI-05 kênh thanh toán và phương án VPBank · #26 PO-04 wireframe 7 màn + `docs/ux/DESIGN.md`.
- Nghiệp vụ: #25 BA-04 research log · #43 BA-05 dịch vụ VPBank · #48 BA-06 bảng tham số METHOD §2 ·
  #50 BA-07 tham số mô hình tài chính.

## 14/12/2026

- AI: #29 AI-02 che PII (token `KH-XXXX`, che số tài khoản, dò rò rỉ) · #32 AI-01 system prompt và
  3 ví dụ · #33 AI-03 guardrail G1–G9 · #36 AI-04 client, schema, cache, nhật ký usage · #37 AI-05 gói
  bằng chứng theo merchant · #38 AI-06 điều tra AI trong CLI và trang chi tiết ca · #30 PO-02
  `make ai-ping`, chặn commit khóa.
- Giao diện: #31 DEV-14 cờ cần xem lại, báo có ứng viên, trang Phê duyệt · #39 UI-01 chọn vai trò,
  cửa hàng, khóa phạm vi phiên.
- Kiểm thử: #40 QA-07 đếm tín hiệu độc lập bằng SQL.
- Quản lý: #34, #41, #42 PO-05 Workshop #2 · #35 PO-06 phạm vi MVP · #44 PO-01 bằng chứng thị trường
  cho ADR-002.

## 13/12/2026

- Engine: #18 DEV-10 nhóm luật C (ngân hàng, tiền mặt, sàn), 0 đơn chưa phân loại · #19 DEV-12 chạy
  đủ 2.400 đơn, `run_summary.json` · #20 DEV-13 duyệt 1/2 người, maker ≠ checker, audit, đồng ý.
- Tài liệu: #21 DEV-11 HANDOVER · #23 PO-01 ADR-001..004 · #27 PO-03 thiết kế AI v1 · #28 PM-04 Q&A
  đợt 1 · #22 chặn Supabase (AGENTS.md, CI).

## 12/12/2026

- Khung và dữ liệu: #6 DEV-01 khung repo + CI · #7 DEV-02 `setup_data` kiểm md5 + số dòng ·
  #9 DEV-03 lịch ngày làm việc · #10 DEV-04 hợp đồng theo ngày hiệu lực, tuyến thẻ · #11 DEV-05 nối khóa.
- Engine: #13 DEV-06 forecast đạt 50/50 practice · #14 DEV-07 lát cắt E2E ORD-00047 · #16 DEV-08 luật
  thanh toán + phân loại + hàng đợi · #17 DEV-09 luật phí và sổ sách + bút toán đề xuất.
- Tài liệu: #2 QA-02 điểm dễ sai · #12 BA-01 Q&A + glossary · #15 skill thiết kế dùng chung.
