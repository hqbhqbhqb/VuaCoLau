# DECISIONS

Nhật ký quyết định của team (ADR). Mỗi ADR ≤ 10 dòng. Mọi thay đổi sau 14/12 cần Duy + Bảo duyệt và ghi thêm vào đây.

Nguồn viết tắt: [ĐỀ tr.N] = đề Vòng 2, Topic 2 (trang N). [Dataset] = quan sát từ gói dữ liệu, không phải bằng chứng thị trường.

---

## ADR-001 · Phạm vi MVP
- Trạng thái: Đề xuất, chờ Bảo duyệt · Ngày: 12/12/2026 · Người viết: Duy
- Quyết định: Engine chạy đủ 22 mã nguyên nhân trên toàn bộ 2.400 đơn. MVP gồm 4 tình huống, 2 merchant view (MCH-018, MCH-011), gợi ý kênh + phương án VPBank, 5 biện pháp bảo vệ. AI bắt buộc cho 4 ca demo; mở rộng sang ca khác chỉ khi còn giờ.
- Lý do: Rubric MVP chấm "full workflow running on every order and on the four situations" [ĐỀ tr.7]. Phân khúc chỉ quyết định câu chuyện, không thu hẹp engine.
- Dự phòng: Các mục EXT-* không có trong lịch cơ sở. Khi lịch trễ, cắt theo 01 §B.9 mục 8–12 (eval AI 20→5 ca; diễn giải kênh dùng mẫu; AI chỉ cho ca demo và mã khó; wireframe chỉ ảnh chụp; tuổi nợ dạng bảng). Phần bắt buộc ở 01 §A.9 không cắt.
- Đảo ngược: Sau 14/12 mọi thay đổi phạm vi cần Duy + Bảo duyệt và ghi lại ở đây.

---

## ADR-002 · Phân khúc và kênh trọng tâm
- Trạng thái: Đề xuất, chờ Bảo duyệt · Ngày: 12/12/2026 · Người viết: Duy
- Quyết định: Merchant siêu nhỏ và nhỏ bán đa kênh, không có kế toán chuyên trách (hộ kinh doanh là câu chuyện chính); kênh trọng tâm là COD và chuyển khoản/QR. Engine vẫn chạy trên mọi merchant (ADR-001).
- Lý do (theo đề): Đề cho chọn một phân khúc và yêu cầu giải thích trong BRD [ĐỀ tr.2 §3]; nhóm "household business owners" cần kiểm tra đơn giản, đáng tin, không cần nhân viên kế toán.
- Quan sát [Dataset], không phải bằng chứng thị trường [ĐỀ tr.3 §4]: 25/38 vận đơn COD chưa nộp đã quá hạn tính đến 02/12 (đã áp ân hạn 1 ngày làm việc); 25 khoản khách chuyển khoản không có mã đơn trên sao kê, khớp 25 đơn đang chờ chuyển khoản.
- Bằng chứng [Thị trường] (14/12/2026): Theo NAPAS (21/11/2025), trong 10 tháng đầu năm 2025, giao dịch VietQR tăng hơn 52% về số lượng và 85% về giá trị so với cùng kỳ 2024. Đây là căn cứ cho việc ưu tiên chuyển khoản/QR trong MVP. Quy mô phân khúc mục tiêu và tỷ trọng COD của nhóm này vẫn ghi là [Giả định] trong BRD. [Nguồn NAPAS](https://napas.com.vn/napas-to-chuc-thanh-cong-hoi-nghi-to-chuc-thanh-vien-nam-2025-182251124111300617.htm) · [Research log L16, BA-04](https://github.com/hqbhqbhqb/VuaCoLau/pull/25)
- Dự phòng: Đổi phân khúc chỉ ảnh hưởng BRD §1, ca demo và giao diện mặc định; engine không đổi.
- Đảo ngược: Đổi được đến 14/12.

---

## ADR-003 · Stack kỹ thuật
- Trạng thái: Đề xuất, chờ Bảo duyệt · Ngày: 12/12/2026 · Người viết: Duy
- Quyết định: Một repo Python; engine thuần Python, số tiền là số nguyên VND; Streamlit; SQLite; pytest. AI là Claude Opus 5.5 (`claude-opus-5-5`) qua SDK `anthropic`, structured output, 3 chế độ AI_MODE (live/cache/off).
- Lý do: Vừa sức team vibe-code; chạy local, tái lập được; giám khảo không chạy sản phẩm nên video và chế độ cache đủ để chấm [ĐỀ tr.6 §9]. Không dùng multi-agent vì số agent không tự đem lại điểm [ĐỀ tr.7].
- Dữ liệu gửi mô hình: Gói bằng chứng đã che dữ liệu cá nhân người mua (tên, SĐT, địa chỉ) trước khi gọi API [ĐỀ tr.4 §6.4, tr.11].
- Dự phòng: Nếu BTC trả lời Q&A #13 là không được gửi gói bằng chứng lên API, chuyển sang model chạy trên máy, đo lại 2 ca, cập nhật Prompt doc.
- Đảo ngược: Đổi model hoặc AI_MODE chỉ cần sửa `config.py`. FastAPI chỉ là phần mở rộng (EXT-02).

---

## ADR-004 · Ca demo thứ 4 (team tự chọn)
- Trạng thái: Đề xuất, chờ Bảo duyệt · Ngày: 12/12/2026 · Người viết: Duy
- Quyết định: ORD-01319, MCH-005 (hộ kinh doanh, tài khoản tại VPBank). Mã TRANSFER_UNMATCHED: tiền đã về nhưng chưa gắn vào đơn; đề xuất cấn công nợ, không thu khách lần hai. Số tiền 178.000 đ; đổi sổ nên cần 2 người duyệt [ĐỀ tr.4 §6.4].
- Bằng chứng [Dataset]: đơn chờ chuyển khoản 178.000 đ (19/10, AR còn mở 178.000, thanh toán `pending`); sao kê BNK-000234, MCH-005, 178.000 đ, cùng ngày 19/10, không có mã đối chiếu và không có tên người chuyển. Đây là ứng viên duy nhất của merchant trong ngày; đơn chờ chuyển khoản còn lại của MCH-005 (ORD-00242) đã có dòng sao kê riêng.
- Lý do: Đúng phân khúc ở ADR-002 và gợi ý "household business" của đề [ĐỀ tr.5]; ca nằm ngoài 50 đơn tập luyện. Khó hơn các ca chuyển khoản có tên người chuyển vì không thể khớp bằng tên.
- Cách kết luận: Dựa trên số tiền, cửa sổ thời gian, merchant và ứng viên duy nhất, không dựa vào nội dung mô tả hay mã định danh, vì quy tắc kiểu đó không được điểm [ĐỀ tr.7].
- Bẫy cô lập merchant: BNK-001855 (MCH-037, 173.000 đ, 07/10) trùng tên người chuyển với khách của đơn nhưng thuộc merchant khác và khác số tiền; không được dùng hay hiện ở view của MCH-005.
- Dự phòng: ORD-00408 (MCH-007) hoặc ORD-00219 (MCH-015), cùng mã ORDER_MAPPING_ERROR.
- Đảo ngược: Đổi trước 14/12 (SCOPE_FREEZE); Hiếu phải lập lại oracle ở QA-05.

---

## Duyệt
- [ ] Bảo duyệt bằng comment trên PR (ghi ngày giờ)
