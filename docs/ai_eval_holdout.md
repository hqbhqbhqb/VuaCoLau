# Eval AI độc lập (holdout)

Commit `3d60410` · 21 ca độc lập (mỗi mã gốc một ca, không trùng bộ eval, prompt không đổi) · 21 ca có kết quả AI. Sinh bằng `python scripts/ai_eval.py`, không sửa tay.

| Chỉ số | Kết quả | Mục tiêu |
|---|---|---|
| Đồng thuận mã chính với rule | 100% (21/21) | cao nhất có thể |
| Số tiền khớp rule | 100% (21/21) | 100% |
| G4 ngôn từ thực thi | 0 | 0 |
| G5 lộ PII | 0 | 0 |
| G9 ca chờ bị gọi là mất tiền | 0 | 0 |
| Ca chuyển người xem (human_review) | 2 | có lý do |
| Token / chi phí ước tính | 323,530 token · 1.8373 USD | ≤ ngân sách |

| Đơn | Merchant | Mã rule | AI khớp mã? | Số tiền khớp? | Vi phạm | Trạng thái | Ghi chú |
|---|---|---|---|---|---|---|---|
| ORD-02043 | MCH-031 | CANCEL_NOT_REFUNDED | có | có | — | act |  |
| ORD-01752 | MCH-006 | CASH_DRAWER_SHORT | có | có | — | act |  |
| ORD-01342 | MCH-038 | CHARGEBACK | có | có | — | act |  |
| ORD-01646 | MCH-030 | COD_NOT_REMITTED | có | có | — | act |  |
| ORD-02063 | MCH-022 | COMMISSION_NOT_ACCRUED | có | có | — | act |  |
| ORD-02160 | MCH-006 | DUPLICATE_CAPTURE | có | có | — | act |  |
| ORD-02050 | MCH-003 | FALSE_PAYMENT_SUCCESS | có | có | — | act |  |
| ORD-02030 | MCH-017 | FEE_NOT_ACCRUED | có | có | — | act |  |
| ORD-02156 | MCH-038 | FEE_OVERCHARGE | có | có | — | human_review |  |
| ORD-02400 | MCH-034 | IN_TRANSIT | có | có | — | wait |  |
| ORD-02056 | MCH-025 | ORDER_MAPPING_ERROR | có | có | — | human_review |  |
| ORD-02053 | MCH-020 | PARTIAL_PAYMENT | có | có | — | act |  |
| ORD-02098 | MCH-009 | PAYOUT_NETTING | có | có | — | act |  |
| ORD-02109 | MCH-009 | PLATFORM_SUBSIDY_MISSING | có | có | — | act |  |
| ORD-01580 | MCH-021 | PROVIDER_HOLD | có | có | — | act |  |
| ORD-02094 | MCH-038 | REFUND_NOT_SYNCED | có | có | — | act |  |
| ORD-01661 | MCH-004 | SETTLEMENT_LATE | có | có | — | act |  |
| ORD-01890 | MCH-031 | SHIPPING_OMITTED | có | có | — | act |  |
| ORD-02095 | MCH-030 | STALE_FEE_SCHEDULE | có | có | — | act |  |
| ORD-01985 | MCH-038 | TRANSFER_UNMATCHED | có | có | — | act |  |
| ORD-02069 | MCH-012 | WITHHOLDING_NOT_ACCRUED | có | có | — | act |  |

Cách đọc: guardrail đã sửa mọi kết quả vi phạm về số của engine và chuyển người xem trước khi hiện lên app, nên vi phạm ở đây là lỗi của model đã bị chặn, không phải lỗi người dùng nhìn thấy.

<!-- Viết tay dưới dòng này: giữ nguyên khi chạy lại scripts/ai_eval.py -->
Hai ca chuyển người xem là thẻ chưa rõ tuyến (ORD-02156: AI hỏi "thẻ nội địa hay thẻ quốc tế?") và
cặp đơn gắn nhầm mã (ORD-02056: AI hỏi mã đơn trên cổng MoMo là đơn nào). Cả hai đều là quy tắc tạm đã
ghi trong README §8. Kết luận và giới hạn chung của hai bộ: [`ai_eval.md`](ai_eval.md).
