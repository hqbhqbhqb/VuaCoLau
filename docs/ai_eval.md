# Eval AI (AI-07)

Commit `f4350d5` · 14 ca theo plan 04 §7 · 14 ca có kết quả AI. Sinh bằng `python scripts/ai_eval.py`, không sửa tay.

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

Cách đọc: guardrail đã sửa mọi kết quả vi phạm về số của engine và chuyển người xem trước khi hiện lên app, nên vi phạm ở đây là lỗi của model đã bị chặn, không phải lỗi người dùng nhìn thấy. Kết luận và giới hạn: Duy viết dưới đây sau khi đọc bảng.
