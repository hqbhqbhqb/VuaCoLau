# Phạm vi MVP Vòng 2 · PO-06

> **Kế hoạch lịch sử (bản 14/12/2026).** Các mục EXT-01 đến EXT-07 ghi là ngoài phạm vi ở dưới đã được làm ngày 19/12/2026: xem [CHANGELOG](../CHANGELOG.md) và [Prompt Engineering](en/PROMPT_ENGINEERING.md).

**Bản trình duyệt ngày 14/12/2026.** Duy đề xuất dùng nội dung dưới đây để bàn giao 15–16/12. Chốt sau khi đối chiếu kết quả Workshop #2 và SYNC-1, Bảo duyệt, Hiếu, Minh và Đức Anh xác nhận đã đọc trước 22:00. [Ghi chú Workshop #2](business/workshop2_notes.md) · [ADR đã duyệt](DECISIONS.md)

**Tên đề xuất cho deck và video:** Merchant Revenue Assurance Agent · Vua Cỏ Lau. Phần tên sản phẩm lấy theo tiêu đề app hiện tại, tên đội dùng để nhận diện. Duy và Bảo xác nhận cách ghi cuối trong bước duyệt.

## Must · phải có trong bản dự thi

- **Đối soát đầu cuối.** Phân tích, dự báo tiền thu ròng và ngày payout theo hợp đồng, đánh giá 22 mã trên toàn bộ 2.400 đơn, rồi đề xuất cách xử lý. Engine quyết định số tiền và ngày. Ca IN_TRANSIT chỉ theo dõi và chờ đến hạn.
- **Demo đủ bốn ca.** ORD-00047 (COD quá hạn), ORD-00373 (ưu tiên tiền khách bị thu hai lần), ORD-02186 (tiền đang về, chờ) và ORD-01319 (tiền đã về, đề xuất khớp sổ với hai người duyệt). Giữ hai góc nhìn merchant MCH-018 và MCH-011, cùng đề xuất kênh và phương án VPBank có căn cứ.
- **AI và bảo vệ người dùng.** Cache có đầu ra hợp lệ cho cả bốn ca. AI giải thích và soạn nháp trên bằng chứng đã che, guardrail kiểm đầu ra. App chỉ đề xuất, có người duyệt bằng tên, hai người khác nhau nếu vượt 1.000.000 VND hoặc đổi sổ. Audit nối với bằng chứng và người duyệt, có consent, che PII và cách ly dữ liệu theo merchant.
- **Hồ sơ khớp bản chạy.** README có mục Testing. Đủ 11 sản phẩm nộp, video 3–5 phút có phụ đề tiếng Anh, quay từ đúng tag và hiện commit hash. BRD tối đa 20 trang chưa tính phụ lục, deck tối đa 10 slide nội dung.

## Should · giữ nếu đường găng còn đúng lịch

Theo thứ tự cắt trong plan B.9, giảm eval AI xuống 5 ca, dùng mẫu diễn giải cho gợi ý kênh, giới hạn AI ở bốn ca demo và các mã khó đã chốt, dùng ảnh chụp cho gói wireframe, rồi dùng bảng thay biểu đồ tuổi nợ. Bốn ca demo vẫn cần cache AI và được kiểm thử đầu cuối dù dùng phương án rút gọn.

## Cut · ngoài lịch cơ sở

EXT-01 gọi AI lượt hai tự lấy thêm bằng chứng, EXT-02 FastAPI/OpenAPI, EXT-03 nối ticket, EXT-04 theo dõi đến khi đóng, EXT-05 thẻ tín hiệu ngân hàng, EXT-06 tóm tắt AI riêng cho chủ shop và EXT-07 trau chuốt UI. Trong MVP, hiển thị yêu cầu bằng chứng cho người duyệt và dùng service layer theo plan.

## Bàn giao khi Duy và Bảo đi thi 15–16/12

| Vướng mắc | Ai xử lý và cách xử lý |
|---|---|
| Build, test đỏ hoặc xung đột merge | Hiếu điều phối với Đức Anh. Nếu sau 2 giờ chưa có phản hồi, chọn sửa đổi nhỏ nhất, ghi cách kiểm tra trong PR. |
| Quy tắc nghiệp vụ hoặc oracle lệch | Minh đối chiếu bằng chứng, METHOD và các mặc định dưới đây. Nếu sau 2 giờ chưa có phản hồi, ghi quyết định **TẠM** và căn cứ vào DECISIONS để Duy và Bảo rà ngày 17/12. |
| Phạm vi hoặc ưu tiên | Chờ Duy và Bảo ngày 17/12. Nếu chặn đường găng, chọn phương án có thể đảo ngược trong phạm vi đã thống nhất, ghi người chịu trách nhiệm và việc cần xác nhận lại. |
| Claude API hoặc key | Dùng `AI_MODE=off` cho test và `cache` nếu có đầu ra hợp lệ. Hiếu ghi vướng mắc. Đức Anh giữ key, Bảo phụ trách hạn mức. |
| BuildToLaunch hoặc form của BTC | Hiếu lưu ảnh và thời điểm. Bảo hoặc Duy liên hệ BTC khi trở lại. |

Ngày 15/12, Đức Anh tiếp tục engine; Hiếu theo dõi QA/UI và Minh xử lý quy tắc nghiệp vụ. Tối 16/12, Đức Anh cập nhật HANDOVER với lệnh chạy, nhánh đang mở và lỗi đã biết. Sáng 17/12, Hiếu chạy tích hợp, Duy tiếp tục AI-04/05, Bảo cập nhật kế hoạch. Đức Anh nghỉ ngày 17/12 theo handover.

### Mặc định khi Q&A còn mở

| Chủ đề | Mặc định dùng để tiếp tục |
|---|---|
| Payment `partial` hoặc `held` (Q01–Q02) | Forecast để trống net và ngày chính thức. Evaluate dùng số tiền và lịch nội bộ tham chiếu để định mức exposure và kiểm quá ân hạn, có nhãn rõ. |
| Thẻ chưa rõ tuyến (Q03) | Gắn `RAIL_UNRESOLVED`, để trống net hợp đồng, vẫn tính ngày. Exposure tham chiếu theo tuyến nội địa, ghi nhãn giả định. |
| Tiền của khách và phê duyệt | Ưu tiên khoản thu trùng, đề xuất hoàn toàn bộ lần thu sau. COD claim theo net sau phí hãng. Đổi sổ luôn cần hai người duyệt, ngưỡng tiền áp dụng khi **lớn hơn** 1.000.000 VND. |
| Ghép chuyển khoản hoặc gắn nhầm đơn | Cùng merchant, cùng số tiền, ngày báo có từ ngày đặt đơn đến sau tối đa 3 ngày làm việc. Một ứng viên thì đề xuất, nhiều ứng viên thì người duyệt chọn. Với gắn nhầm cặp đơn, gộp một case và xử lý công nợ của đơn gắn nhầm theo plan D.3. |
| AI, hàng đợi và hạn tranh chấp | Khi AI khác rule, giữ rule và đánh dấu cần người xem. Ưu tiên hàng đợi theo loss stage, bỏ IN_TRANSIT và NONE khỏi hàng đợi mặc định. Hạn khiếu nại dùng cấu hình hiện tại và ghi nhãn giả định đến khi Minh có nguồn. |
| Phí và SLA VPBank (Q13) | Dùng nguồn công khai có ngày. Khi thiếu dữ liệu, ghi rõ giả định và lý do, không dùng số phí sandbox. |

**Mốc chung:** Demo đủ điều kiện 19/12 22:00. Chỉ sửa lỗi P0 sau khi chốt rc1 ngày 20/12. Gắn tag dự thi 21/12 19:00, nghiệm thu ZIP 22/12, Go/No-Go 23/12 12:00 và Bảo nộp trước 15:00. Mốc giờ dùng GMT+7.

[Nguồn quyết định phạm vi và giao thức blocker](https://github.com/hqbhqbhqb/VuaCoLau/blob/plan/plan/01_MASTER_PLAN.md) · [Nhật ký Q&A](business/qa_questions.md) · [Thông báo định dạng nộp bài](https://github.com/hqbhqbhqb/VuaCoLau/blob/plan/plan/07_THONG_BAO_BTC.md)
