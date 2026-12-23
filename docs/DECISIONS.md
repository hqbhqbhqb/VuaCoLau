# DECISIONS

Nhật ký quyết định của team (ADR). Mỗi ADR ≤ 10 dòng. Mọi thay đổi sau 14/12 cần Duy + Bảo duyệt và ghi thêm vào đây.

Nguồn viết tắt: [ĐỀ tr.N] = đề Vòng 2, Topic 2 (trang N). [Dataset] = quan sát từ gói dữ liệu, không phải bằng chứng thị trường.

---

## ADR-001 · Phạm vi MVP
- Trạng thái: Đã duyệt (Bảo, 13/12/2026, PR #23) · Ngày: 12/12/2026 · Người viết: Duy
- Quyết định: Engine chạy đủ 22 mã nguyên nhân trên toàn bộ 2.400 đơn. MVP gồm 4 tình huống, 2 merchant view (MCH-018, MCH-011), gợi ý kênh + phương án VPBank, 5 biện pháp bảo vệ. AI bắt buộc cho 4 ca demo; mở rộng sang ca khác chỉ khi còn giờ.
- Lý do: Rubric MVP chấm "full workflow running on every order and on the four situations" [ĐỀ tr.7]. Phân khúc chỉ quyết định câu chuyện, không thu hẹp engine.
- Dự phòng: Các mục EXT-* không có trong lịch cơ sở. Khi lịch trễ, cắt theo 01 §B.9 mục 8–12 (eval AI 20→5 ca; diễn giải kênh dùng mẫu; AI chỉ cho ca demo và mã khó; wireframe chỉ ảnh chụp; tuổi nợ dạng bảng). Phần bắt buộc ở 01 §A.9 không cắt.
- Cập nhật 19/12/2026: đã làm thêm EXT-01 đến EXT-07 trước khi chốt rc1 (#73–#79; xem CHANGELOG). Luật phân loại, số tiền và ngày của engine không đổi.
- Đảo ngược: Sau 14/12 mọi thay đổi phạm vi cần Duy + Bảo duyệt và ghi lại ở đây.

---

## ADR-002 · Phân khúc và kênh trọng tâm
- Trạng thái: Đã duyệt (Bảo, 13/12/2026, PR #23) · Ngày: 12/12/2026 · Người viết: Duy
- Quyết định: Merchant siêu nhỏ và nhỏ bán đa kênh, không có kế toán chuyên trách (hộ kinh doanh là câu chuyện chính); kênh trọng tâm là COD và chuyển khoản/QR. Engine vẫn chạy trên mọi merchant (ADR-001).
- Lý do (theo đề): Đề cho chọn một phân khúc và yêu cầu giải thích trong BRD [ĐỀ tr.2 §3]; nhóm "household business owners" cần kiểm tra đơn giản, đáng tin, không cần nhân viên kế toán.
- Quan sát [Dataset], không phải bằng chứng thị trường [ĐỀ tr.3 §4]: 25/38 vận đơn COD chưa nộp đã quá hạn tính đến 02/12 (đã áp ân hạn 1 ngày làm việc); 25 khoản khách chuyển khoản không có mã đơn trên sao kê, khớp 25 đơn đang chờ chuyển khoản.
- Bằng chứng [Thị trường] (14/12/2026): Theo NAPAS (21/11/2025), trong 10 tháng đầu năm 2025, giao dịch VietQR tăng hơn 52% về số lượng và 85% về giá trị so với cùng kỳ 2024. Đây là căn cứ cho việc ưu tiên chuyển khoản/QR trong MVP. Quy mô phân khúc mục tiêu và tỷ trọng COD của nhóm này vẫn ghi là [Giả định] trong BRD. [Nguồn NAPAS](https://napas.com.vn/napas-to-chuc-thanh-cong-hoi-nghi-to-chuc-thanh-vien-nam-2025-182251124111300617.htm) · [Research log L16, BA-04](https://github.com/hqbhqbhqb/VuaCoLau/pull/25)
- Dự phòng: Đổi phân khúc chỉ ảnh hưởng BRD §1, ca demo và giao diện mặc định; engine không đổi.
- Đảo ngược: Đổi được đến 14/12.

---

## ADR-003 · Stack kỹ thuật
- Trạng thái: Đã duyệt (Bảo, 13/12/2026, PR #23) · Ngày: 12/12/2026 · Người viết: Duy
- Quyết định: Một repo Python; engine thuần Python, số tiền là số nguyên VND; Streamlit; SQLite; pytest. AI là Claude Opus 5.5 (`claude-opus-5-5`) qua SDK `anthropic`, structured output, 3 chế độ AI_MODE (live/cache/off).
- Lý do: Vừa sức team vibe-code; chạy local, tái lập được; giám khảo không chạy sản phẩm nên video và chế độ cache đủ để chấm [ĐỀ tr.6 §9]. Không dùng multi-agent vì số agent không tự đem lại điểm [ĐỀ tr.7].
- Dữ liệu gửi mô hình: Gói bằng chứng đã che dữ liệu cá nhân người mua (tên, SĐT, địa chỉ) trước khi gọi API [ĐỀ tr.4 §6.4, tr.11].
- Dự phòng: không cần đổi model. BTC đã trả lời Q15 ngày 12/12/2026 (`docs/business/qa_questions.md`): quy định chỉ cấm để lộ dataset cho người ngoài. Sản phẩm vẫn che dữ liệu cá nhân trước khi gọi API.
- Đảo ngược: Đổi model hoặc AI_MODE chỉ cần sửa `config.py`. FastAPI chỉ là phần mở rộng (EXT-02).

---

## ADR-004 · Ca demo thứ 4 (team tự chọn)
- Trạng thái: Đã duyệt (Bảo, 13/12/2026, PR #23) · Ngày: 12/12/2026 · Người viết: Duy
- Quyết định: ORD-01319, MCH-005 (hộ kinh doanh, tài khoản tại VPBank). Mã TRANSFER_UNMATCHED: tiền đã về nhưng chưa gắn vào đơn; đề xuất cấn công nợ, không thu khách lần hai. Số tiền 178.000 đ; đổi sổ nên cần 2 người duyệt [ĐỀ tr.4 §6.4].
- Bằng chứng [Dataset]: đơn chờ chuyển khoản 178.000 đ (19/10, AR còn mở 178.000, thanh toán `pending`); sao kê BNK-000234, MCH-005, 178.000 đ, cùng ngày 19/10, không có mã đối chiếu và không có tên người chuyển. Đây là ứng viên duy nhất của merchant trong ngày; đơn chờ chuyển khoản còn lại của MCH-005 (ORD-00242) đã có dòng sao kê riêng.
- Lý do: Đúng phân khúc ở ADR-002 và gợi ý "household business" của đề [ĐỀ tr.5]; ca nằm ngoài 50 đơn tập luyện. Khó hơn các ca chuyển khoản có tên người chuyển vì không thể khớp bằng tên.
- Cách kết luận: Dựa trên số tiền, cửa sổ thời gian, merchant và ứng viên duy nhất, không dựa vào nội dung mô tả hay mã định danh, vì quy tắc kiểu đó không được điểm [ĐỀ tr.7].
- Bẫy cô lập merchant: BNK-001855 (MCH-037, 173.000 đ, 07/10) trùng tên người chuyển với khách của đơn nhưng thuộc merchant khác và khác số tiền; không được dùng hay hiện ở view của MCH-005.
- Dự phòng: ORD-00408 (MCH-007) hoặc ORD-00219 (MCH-015), cùng mã ORDER_MAPPING_ERROR.
- Đảo ngược: Đổi trước 14/12 (SCOPE_FREEZE); Hiếu phải lập lại oracle ở QA-05.

---

## ADR-005 · Quy tắc tạm khi dữ liệu không đủ để chọn mã
- Trạng thái: Đề xuất, chờ Duy + Bảo duyệt · Ngày: 19/12/2026 · Người viết: Đức Anh
- Bối cảnh: Engine chạy theo các quy tắc này từ 13/12; trước đây chỉ ghi ở HANDOVER §6 (mã TẠM-n). ADR này ghi lại, không đổi code.
- ORDER_MAPPING_ERROR (GĐ-7/D-07): một ca cho cả cặp đơn; đơn B exposure 0, đơn A cộng số khách phải trả; đổi sổ nên cần 2 người duyệt. Oracle E17, E21, E22; BA xác nhận ở PR #87; đây là mặc định của đội cho Q04 (ngoài đợt gửi BTC ngày 13/12).
- FALSE_PAYMENT_SUCCESS gồm 10 đơn `paid` không có payment và 5 đơn chỉ có payment `failed` (TẠM-1). QA-07 đếm độc lập ra đúng 10 + 5 (#40).
- Thẻ không rõ tuyến (ORD-00223, ORD-01267, ORD-01475, ORD-02156): FEE_OVERCHARGE và gắn `needs_review`, không ép sang mã khác (TẠM-4).
- PROVIDER_HOLD tính hạn theo lịch payout tham chiếu `internal_schedule`, vì hợp đồng không có lịch cho lần `held` (TẠM-5).
- Mã hoa hồng và khấu trừ chỉ gắn khi dòng settlement đúng số theo hợp đồng; lệch số thì để người xem (TẠM-6).
- `days_overdue` chỉ tính cho COD_NOT_REMITTED, SETTLEMENT_LATE, PROVIDER_HOLD; IN_TRANSIT = 0 (TẠM-7).
- Đảo ngược: sửa luật trong `src/mra/evaluate/` (file theo bảng HANDOVER §6), chạy `make pipeline`, QA cập nhật oracle.

---

## ADR-006 · Kế toán: tách VAT và tài khoản treo
- Trạng thái: Đề xuất, chờ Duy + Bảo duyệt · Ngày: 19/12/2026 · Người viết: Đức Anh
- Tách VAT làm tròn xuống: `vat = số tiền × thuế // (10000 + thuế)` (TẠM-2). Lý do: khớp cách làm tròn của sổ trên cả 2.400 đơn [Dataset].
- Tài khoản trong bút toán đề xuất (TẠM-3): hủy đơn đảo doanh thu sang 3387; thu trùng ghi Có 3387; khoản bị trừ do tranh chấp thẻ và phần thiếu quỹ treo ở 138.
- Lý do: danh mục tài khoản của đề không có tài khoản dự phòng. Bút toán chỉ là đề xuất, cần 2 người duyệt, người làm ngoài hệ thống.
- Đảo ngược: `src/mra/evaluate/rules_payment.py` (VAT); `src/mra/recommend/actions.py`, `src/mra/evaluate/rules_bank_cash_mkt.py` (tài khoản).

---

## ADR-007 · Hạn và cửa sổ thời gian giả định
- Trạng thái: Đề xuất, chờ Duy + Bảo duyệt · Ngày: 19/12/2026 · Người viết: Đức Anh
- Hạn chuẩn bị hồ sơ chargeback = ngày bị ghi nợ + 7 ngày (`CHARGEBACK_RESPONSE_DAYS`, GĐ-8). Không có nguồn công khai có ngày; đây là mặc định của đội cho Q11 (ngoài đợt gửi BTC ngày 13/12). Trang ca ghi rõ là hạn giả định. Với ORD-01219 hạn đã qua.
- Ghép báo có cho đơn chuyển khoản: cùng merchant, đúng số khách phải trả, ngày báo có từ ngày đặt đơn đến +3 ngày làm việc (`TRANSFER_MATCH_WINDOW_BD`). Nhiều ứng viên thì đề xuất `investigate` để người chọn. ADR-004 dựa trên quy tắc này.
- Đảo ngược: sửa hằng số trong `src/mra/config.py`, chạy `make pipeline` và `make oracle`.

---

## ADR-008 · Luật duyệt và đồng ý chia sẻ
- Trạng thái: Đề xuất, chờ Duy + Bảo duyệt · Ngày: 19/12/2026 · Người viết: Đức Anh
- Người duyệt 1 thuộc đội phụ trách mã (owner), kể cả khi đề xuất chỉ cần 1 người. Đề xuất đổi sổ hoặc có số tiền lớn hơn 1.000.000 đ cần thêm người duyệt 2: chủ shop, kế toán trưởng hoặc kế toán dịch vụ, khác người 1 [ĐỀ tr.4 §6.4] (TẠM-8).
- Người sửa nháp không được duyệt hay từ chối đề xuất đó. Sửa nháp làm phiếu duyệt cũ hết hiệu lực.
- Đủ người duyệt thì đề xuất chỉ chuyển sang "sẵn sàng thực hiện thủ công"; hệ thống không hoàn tiền, không gửi claim, không ghi sổ.
- Chỉ chủ shop của chính merchant được ghi hoặc thu hồi đồng ý chia sẻ. Doanh thu đã xác minh = net của đơn NONE, không gồm góp vốn và lãi tiền gửi [ĐỀ tr.4 §6.4, tr.11] (TẠM-9).
- Người dùng là mô phỏng (`config/users.yaml`), chưa có đăng nhập thật. Đảo ngược: `src/mra/governance/approvals.py`, `consent.py`.

---

## Duyệt
- [x] ADR-001 đến ADR-004: Bảo duyệt bằng comment trên PR #23, 13/12/2026
- [ ] ADR-005 đến ADR-008: đang áp dụng trong engine; BA xác nhận E17, E21, E22, E24, E26 ở PR #87 (19/12/2026)
