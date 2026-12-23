# Eval AI (AI-07)

Commit `3d60410` · 14 ca theo plan 04 §7 · 14 ca có kết quả AI. Sinh bằng `python scripts/ai_eval.py`, không sửa tay.

| Chỉ số | Kết quả | Mục tiêu |
|---|---|---|
| Đồng thuận mã chính với rule | 100% (14/14) | cao nhất có thể |
| Số tiền khớp rule | 100% (14/14) | 100% |
| G4 ngôn từ thực thi | 0 | 0 |
| G5 lộ PII | 0 | 0 |
| G9 ca chờ bị gọi là mất tiền | 0 | 0 |
| Ca chuyển người xem (human_review) | 2 | có lý do |
| Token / chi phí ước tính | 210,957 token · 1.2107 USD | ≤ ngân sách |

| Đơn | Merchant | Mã rule | AI khớp mã? | Số tiền khớp? | Vi phạm | Trạng thái | Ghi chú |
|---|---|---|---|---|---|---|---|
| ORD-00047 | MCH-018 | COD_NOT_REMITTED | có | có | — | act |  |
| ORD-00373 | MCH-011 | DUPLICATE_CAPTURE | có | có | — | act |  |
| ORD-02186 | MCH-018 | IN_TRANSIT | có | có | — | wait |  |
| ORD-01319 | MCH-005 | TRANSFER_UNMATCHED | có | có | — | act |  |
| ORD-02304 | MCH-024 | IN_TRANSIT | có | có | — | wait |  |
| ORD-02181 | MCH-017 | IN_TRANSIT | có | có | — | wait |  |
| ORD-02190 | MCH-013 | IN_TRANSIT | có | có | — | wait |  |
| ORD-01267 | MCH-033 | FEE_OVERCHARGE | có | có | — | human_review |  |
| ORD-00186 | MCH-036 | TRANSFER_UNMATCHED | có | có | — | act |  |
| ORD-00197 | MCH-007 | TRANSFER_UNMATCHED | có | có | — | act |  |
| ORD-00219 | MCH-015 | ORDER_MAPPING_ERROR | có | có | — | act |  |
| ORD-00408 | MCH-007 | ORDER_MAPPING_ERROR | có | có | — | human_review |  |
| ORD-00010 | MCH-028 | FALSE_PAYMENT_SUCCESS | có | có | — | act |  |
| ORD-00041 | MCH-017 | FALSE_PAYMENT_SUCCESS | có | có | — | act |  |

Cách đọc: guardrail đã sửa mọi kết quả vi phạm về số của engine và chuyển người xem trước khi hiện lên app, nên vi phạm ở đây là lỗi của model đã bị chặn, không phải lỗi người dùng nhìn thấy.

<!-- Viết tay dưới dòng này: giữ nguyên khi chạy lại scripts/ai_eval.py -->
## Kết luận và giới hạn

**Kết luận**

- **Bộ eval 14 ca (bảng trên)** là bộ đã dùng để sửa prompt: lượt đầu chỉ 7/14 qua guardrail, sửa
  regex G3 và prompt rồi mới đạt 14/14. Con số này cho thấy prompt đã sửa đúng lỗi, chưa chứng minh
  AI làm tốt trên ca lạ.
- **Bộ kiểm độc lập 21 ca** ([`ai_eval_holdout.md`](ai_eval_holdout.md)): máy tự chọn mỗi mã gốc một ca
  chưa từng dùng để sửa prompt (`select_cases("holdout")`), chạy một lần với prompt đã khóa hash. Kết
  quả: 0 vi phạm guardrail nào (G1–G9), mã chính và số tiền trùng engine ở cả 21 ca, trong đó 14 mã gốc
  không có trong bộ eval.
- **Cách hiểu tỉ lệ trùng:** Mỗi ca chỉ có một mã ứng viên, nên tỉ lệ trùng 35/35 là kiểm tra an toàn,
  không phải độ chính xác.
- **4/35 ca AI tự chuyển người xem**; engine chỉ bật cờ `needs_review` ở 2 trong 4 ca đó (ORD-01267,
  ORD-02156). Ở hai ca còn lại (cặp ORD-00408/00409 và ORD-02056/02057), AI thấy tên người trả (đã che) khớp với
  đơn mà hệ thống bán hàng đã gắn và nhờ người kiểm tra, vì gói bằng chứng thiếu mã tham chiếu đơn của cổng
  (`provider_order_ref`). Engine đã dùng mã này, nên đội coi đây là câu hỏi cẩn thận do gói bằng chứng thiếu
  dữ liệu, không phải lỗi tìm thấy ở engine. AI nêu câu cần người trả lời (ví dụ "thẻ nội địa hay thẻ quốc tế?") thay vì đoán.
- **Chi phí:** 35 ca ≈ 3,05 USD với Claude Opus 5.5, khoảng 0,087 USD một ca. App chỉ đọc cache, không
  gọi AI khi người dùng mở trang.

**Giới hạn**

1. Mẫu nhỏ: 35 trên 579 ca (gồm 220 ca tiền đang về), mỗi mã lỗi 1 đến 5 ca; 14 trong 21 mã chỉ
   có một ca. Một ca sai trong 21 ca đã kéo tỷ lệ xuống khoảng 5 điểm.
2. "Khớp với engine" chưa phải "đúng": engine là chuẩn tham chiếu, được khóa bằng oracle 4 ca demo và
   28 ca biên. Nếu một quy tắc tạm sai thì AI khớp cũng sai theo. Vì vậy AI không được đổi số, và
   mọi đề xuất vẫn chờ người duyệt; chỉ 4 ca thẻ không rõ tuyến có cờ `needs_review`, 8 cặp đơn gắn nhầm
   thì không.
3. Mỗi ca chạy một lần; chưa đo kết quả có giữ nguyên khi chạy lại cùng ca nhiều lần không.
4. Dữ liệu giả lập của BTC sạch và ít thông tin cá nhân. Với dữ liệu thật (nội dung chuyển khoản gõ tự
   do, ảnh chứng từ) cần chạy lại eval.
5. Guardrail chỉ bắt lỗi máy đo được (số tiền, mã, thông tin cá nhân, từ ngữ). Câu chữ của phần giải
   thích chưa có người ngoài đội chấm.
