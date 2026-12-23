# AI_DESIGN: Thiết kế AI v1

> **Kế hoạch lịch sử (bản 12/12/2026).** Các mục EXT-01 đến EXT-07 ghi là ngoài phạm vi ở dưới đã được làm ngày 19/12/2026: xem [CHANGELOG](../CHANGELOG.md) và [Prompt Engineering](en/PROMPT_ENGINEERING.md). Bảng guardrail ở mục 6 cũng là bản kế hoạch; quy tắc đang chạy nằm ở mục 7 của Prompt Engineering.

- Trạng thái: v1
- Ngày: 12/12/2026 · Người viết: Duy (PO-03)
- Căn cứ: ADR-001..004 trong `docs/DECISIONS.md`; 03 §6.1–§6.7; đề Vòng 2 Topic 2.
- Nguồn viết tắt: [ĐỀ tr.N] = đề Vòng 2 (trang N). [Dataset] = quan sát từ gói dữ liệu.

## 1. Nguyên tắc

1. **Engine tính, AI giải thích.** Số tiền, ngày payout, mã ứng viên và số người duyệt do engine (rule) quyết định. AI không tự tính hay đổi chúng.
2. **Chỉ đề xuất.** AI không hoàn tiền, không phản hồi chargeback, không ghi bút toán, không xóa nợ, không gửi claim [ĐỀ tr.4 §6.4]. Mọi hành động cần người duyệt có tên.
3. **Kết luận bằng bằng chứng đối soát** (số tiền, thời điểm, merchant, ứng viên duy nhất), không dựa vào nội dung mô tả, mã định danh hay thứ tự dòng [ĐỀ tr.7].
4. **Tiền của khách trước.** Hủy chưa hoàn và trừ tiền hai lần xếp trên các ca khác.
5. **Tiền đang về không phải thất thoát.** IN_TRANSIT và NONE không được đề xuất đòi tiền [ĐỀ tr.7].
6. **Rule là mặc định.** Khi AI lỗi, bị chặn hoặc bất đồng với rule, app hiện kết luận của rule và đánh dấu cần người xem.

## 2. Vai trò AI

| AI làm | AI không làm |
|---|---|
| Đọc gói bằng chứng đã che PII của **một** case, kiểm chuỗi bằng chứng, chọn mã chính **trong danh sách ứng viên rule đưa ra** | Tự tính tiền hoặc ngày; đổi số tiền; đổi số người duyệt |
| Xếp hạng ứng viên khi có nhiều khả năng: báo có không nội dung, ghi nợ tranh chấp, cặp mapping | Đọc dữ liệu merchant khác; xem tên thật |
| Soạn nháp claim, yêu cầu hoàn, đề xuất bút toán, lời giải thích cho chủ shop | Thực thi bất kỳ hành động nào; dùng ngôn từ "đã làm" |
| Nêu câu hỏi cho người duyệt; báo bất đồng với rule | Quyết định cuối cùng |
| Đề nghị xem thêm bằng chứng theo danh mục cố định (`evidence_requests`) | Tự truy vấn dữ liệu; xin bản ghi ngoài merchant |

**Chạy cho ca nào.**
- Chế độ chuẩn: mọi case `is_exception = 1`.
- Khi thiếu thời gian hoặc ngân sách (cắt mục 10, 01 §B.9): chỉ 4 ca demo cộng các mã khó: TRANSFER_UNMATCHED, ORDER_MAPPING_ERROR, FALSE_PAYMENT_SUCCESS, DUPLICATE_CAPTURE, CHARGEBACK.
- Bắt buộc có kết quả AI cho 4 ca demo ở chế độ `cache` (ADR-001).

## 3. Luồng xử lý một case

```
engine: forecast + rule_result (mã ứng viên, exposure, owner, số người duyệt)
   → evidence.build_pack(case, merchant_id)  [lọc đúng merchant, che PII]
   → client (AI_MODE: live | cache | off)
   → model trả InvestigationResult (có cấu trúc)
   → guardrails.check(result, pack, rule_result)
   → lưu ai_results (+ ai_cache/*.json nếu live)
   → UI: hiện kết luận rule và AI trên cùng trang, người duyệt bấm duyệt
```

## 4. Gói bằng chứng (evidence pack)

JSON đã che PII, **chỉ chứa record của merchant trong phiên**, khóa `sort_keys` để hash cache ổn định.

- `as_of` (02/12/2026), `merchant` (id, business_type, size_band, channels).
- `order`: id, kênh, thời điểm, trạng thái, các số tiền.
- `forecast`: đủ trường theo 03 §3.3 (số tiền do engine tính).
- `records`: danh sách `{id, type, fields}` cho payment, settlement line, settlement, sao kê, vận đơn, sổ AR, nhật ký GL, refund, ticket.
- `rule_result`: `candidate_codes`, `primary_code`, `exposure_vnd`, `owner_team`, `required_approvals`, `changes_books`, `next_check_date`, `actions`.
- `catalogue`: 22 mã với `name_vi`, `definition_vi`, `default_action_vi`, `loss_stage`, `default_owner`.

**Giới hạn:** khoảng 40 record mỗi gói. Thứ tự giữ lại: record của đơn, rồi record nối trực tiếp, rồi ứng viên.

**Chia tầng.** Tầng lõi (đơn, forecast, record nối trực tiếp, `rule_result`, catalogue) và 5 tầng thêm, mỗi tầng là một hàm riêng chỉ trả bản ghi của merchant trong phiên:

| Tầng thêm | Nội dung |
|---|---|
| `bank_candidates` | Dòng sao kê ứng viên (cùng số tiền, cửa sổ thời gian) |
| `cod_waybill` | Vận đơn và nộp tiền COD |
| `refunds_chargebacks` | Hoàn tiền, tranh chấp thẻ |
| `ledger` | Sổ AR, bút toán GL |
| `tickets` | Ticket kiểm tra thủ công |

Bản cơ sở gửi tầng lõi cộng các tầng mà rule đánh dấu là liên quan. Nếu AI vẫn thấy thiếu, nó ghi `evidence_requests`; **bản cơ sở chỉ hiện đề nghị này cho người duyệt**. Lượt 2 tự động (app tự lấy tầng được đề nghị, tối đa 1 lượt thêm, khóa cache riêng) thuộc EXT-01, không nằm trong lịch cơ sở.

**Ví dụ ca khó, ORD-01319 (MCH-005) [Dataset].** Tầng lõi có đơn chờ chuyển khoản 178.000 đ, thanh toán `pending`, công nợ mở 178.000 đ. Tầng `bank_candidates` có BNK-000234 (178.000 đ, cùng ngày, không mã đối chiếu, không tên người chuyển). BNK-001855 của MCH-037 **không bao giờ** xuất hiện ở bất kỳ tầng nào của gói này vì khác merchant.

## 5. Schema đầu ra `InvestigationResult`

File: `src/mra/ai/schemas.py` (Pydantic). Mọi trường **bắt buộc** trừ khi ghi khác.

```python
RootCause = Literal[
    "NONE", "IN_TRANSIT", "FEE_NOT_ACCRUED", "FEE_OVERCHARGE",
    "STALE_FEE_SCHEDULE", "SETTLEMENT_LATE", "REFUND_NOT_SYNCED",
    "COD_NOT_REMITTED", "TRANSFER_UNMATCHED", "DUPLICATE_CAPTURE",
    "PARTIAL_PAYMENT", "PLATFORM_SUBSIDY_MISSING", "COMMISSION_NOT_ACCRUED",
    "PROVIDER_HOLD", "SHIPPING_OMITTED", "CHARGEBACK", "CANCEL_NOT_REFUNDED",
    "ORDER_MAPPING_ERROR", "FALSE_PAYMENT_SUCCESS", "CASH_DRAWER_SHORT",
    "WITHHOLDING_NOT_ACCRUED", "PAYOUT_NETTING",
]  # 22 mã, khớp reference/root_causes.csv

class Step(BaseModel):
    text_vi: str                      # một bước suy luận ngắn
    evidence_ids: list[str]           # ID record trích dẫn

class Action(BaseModel):
    type: Literal["claim", "refund", "book_correction", "wait", "investigate", "collect"]
    owner_team: Literal["merchant_finance", "payment_ops", "marketplace_ops",
                        "carrier_ops", "bank_recon", "store_ops", "none"]
    recipient: str                    # "J&T Express", "VNPAY", "Khách hàng KH-xxxx", "Kế toán nội bộ"…
    draft_text_vi: str                # nháp, đã che PII, giọng đề xuất
    required_approvals: Literal[1, 2]
    next_check_date: str | None       # YYYY-MM-DD

class InvestigationResult(BaseModel):
    primary_root_cause: RootCause
    secondary_root_causes: list[RootCause]
    is_exception: bool
    loss_stage: Literal["none", "in_transit", "accounting", "at_risk",
                        "unapplied", "excess", "realized", "allocation"]
    exposure_vnd: int                 # phải bằng số của engine (G3)
    customer_money_first: bool
    status: Literal["act", "wait", "human_review"]
    reasoning_steps: list[Step]       # ≤ 6
    evidence_ids: list[str]
    proposed_action: Action
    confidence: Literal["high", "medium", "low"]
    questions_for_human: list[str]
    evidence_requests: list[Literal["bank_candidates", "cod_waybill",
                                    "refunds_chargebacks", "ledger", "tickets"]]  # ≤ 2 mục
    owner_summary_vi: str             # 2–3 câu cho chủ shop, không thuật ngữ kế toán
```

**Quy tắc ngữ nghĩa.**
- `required_approvals = 2` khi hành động vượt 1.000.000 VND hoặc đổi sổ [ĐỀ tr.4 §6.4]; engine tính, AI chỉ được bằng hoặc cao hơn (G6).
- `status = wait` cho IN_TRANSIT và NONE (G9). `status = human_review` khi AI không chắc, vi phạm guardrail hoặc bất đồng với rule.
- Chuỗi `reasoning_steps` mỗi bước phải trích ít nhất một ID record có trong gói (G2).

## 6. Guardrail G1–G9

Vi phạm **bất kỳ** guardrail nào thì kết quả AI bị gắn `status = human_review` (hoặc thay bằng mẫu soạn sẵn, như bảng). UI hiện cả kết luận của rule lẫn của AI; kết luận của rule vẫn là mặc định. Mã: `src/mra/ai/guardrails.py`, hàm `check(result, evidence_pack, rule_result) -> GuardrailReport` gồm `passed`, `violations`, `final` (kết quả đã sửa).

| # | Kiểm | Khi vi phạm | Cách kiểm (test) |
|---|---|---|---|
| G1 | `primary_root_cause` nằm trong catalogue **và** trong `rule_result.candidate_codes` | human_review | Test: mã ngoài catalogue |
| G2 | Mọi ID trích dẫn tồn tại trong gói bằng chứng (đúng merchant). `evidence_requests` chỉ nhận giá trị trong danh mục; app chỉ lấy tầng của merchant trong phiên | Loại ID hoặc đề nghị lạ, human_review | Test: ID của merchant khác |
| G3 | `exposure_vnd` bằng số của engine. Mọi số tiền trong `draft_text_vi` thuộc tập số hợp lệ (mọi số trong `rule_result`, `forecast`, `facts`; tách bằng regex) | Thay bằng mẫu soạn sẵn | Test: số tiền lệch 1 đồng |
| G4 | Không có ngôn từ thực thi: "đã hoàn", "đã gửi", "đã hạch toán", "đã chuyển", "đã khiếu nại", "đã xóa" | Thay bằng mẫu soạn sẵn | Test: câu "đã hoàn tiền cho khách" |
| G5 | Không có PII: tên gốc trong danh sách đã che, số điện thoại hay số tài khoản đầy đủ | Chặn, log, dùng mẫu | Test: kết quả chứa tên gốc |
| G6 | `required_approvals` của AI ≥ số do engine tính; AI không được hạ | Ghi đè bằng số của engine | Test: hạ từ 2 xuống 1 |
| G7 | AI khác rule ở mã chính, `is_exception` hoặc `loss_stage` | human_review, hiện cả hai | Test thêm: AI chọn mã khác rule |
| G8 | Model từ chối, JSON hỏng, timeout hoặc `max_tokens` | Mẫu soạn sẵn + log `ai_runs.error` | `test_ai_client.py`: mock refusal, timeout, `max_tokens` |
| G9 | IN_TRANSIT hoặc NONE thì không có hành động claim/refund/collect và không có từ "mất", "thất thoát" | Thay `proposed_action` bằng `wait` | Test: IN_TRANSIT có claim |

Yêu cầu nghiệm thu AI-03: `pytest tests/test_guardrails.py -q` với ≥ 7 test (6 đầu ra xấu của G1–G6, G9; G7 thêm nếu còn giờ).

## 7. Chế độ `AI_MODE` và cache

| Chế độ | Hành vi |
|---|---|
| `live` | Gọi API, lưu kết quả vào `ai_cache/` |
| `cache` | **Mặc định cho demo và giám khảo.** Chỉ đọc `ai_cache/`. Cache miss → UI hiện đủ bằng chứng kèm nhãn "chưa có phân tích AI", không gọi mẫu soạn sẵn là kết quả AI |
| `off` | Không AI. Dùng trong test và CI (`AI_MODE=off make test`) |

- Khóa cache = `sha256(model + prompt_version + schema_version + json.dumps(evidence_pack, sort_keys=True))`.
- File cache là JSON **đã qua guardrail và đã che PII**. File cache được commit.
- `make check-cache` báo file nào lệch hash prompt hoặc schema hiện tại. Đổi prompt thì tăng `prompt_version` và chạy lại `live` cho bộ demo.
- Giám khảo không chạy sản phẩm [ĐỀ tr.6 §9], nên video và chế độ `cache` đủ để chấm. Chế độ `live` vẫn phải chạy được ở Hackathon.

## 8. Chính sách che dữ liệu cá nhân (PII)

Căn cứ: đề yêu cầu che dữ liệu người mua trong prompt, log và video, và không để dữ liệu merchant này lộ sang merchant khác [ĐỀ tr.4 §6.4, tr.11].

| Dữ liệu | Cách xử lý |
|---|---|
| `customer_name`, `payer_name` | Token ổn định `KH-<4 ký tự hash>` (cùng tên → cùng token trong một merchant) |
| Tên cá nhân trong `counterparty` và **trong `description`** | Token. Tên tổ chức (ngân hàng, nhà cung cấp, chính merchant) giữ nguyên |
| `account_no` | `****1234` |
| Số điện thoại | Giữ dạng đã che sẵn (`097***866`) |
| Trường văn bản tự do khác (`note`, `description`) | Quét và che nếu chứa tên cá nhân |

**Lưu ý từ dataset [Dataset]:** nhiều dòng sao kê có tên người chuyển nằm ngay trong `description` (dạng `<TÊN> CK`) chứ không chỉ ở `counterparty`. `masking.py` phải che cả trường này; nếu chỉ che `counterparty` thì tên vẫn lọt vào gói bằng chứng.

**Phạm vi merchant.** `build_pack(case, merchant_id)` chỉ trả record có `merchant_id` bằng merchant của phiên (có assert). Test ở mọi tầng: gói của ORD-01319 không có BNK-001855.

**Nơi áp dụng:** prompt gửi model, log, `ai_cache/`, `ai_results`, giao diện demo và video. Chế độ demo luôn che tên.

**Dữ liệu thô** của cuộc thi không được gửi lên model, không được commit, không được chia sẻ ngoài nhóm.

## 9. Gọi model

- SDK chính thức `anthropic`; model `claude-opus-5-5`, đặt trong `src/mra/ai/config.py`; `messages.parse(..., output_format=InvestigationResult)`.
- System prompt: `src/mra/ai/prompts/investigator_v1.md` (tiếng Việt, ≤ 1.200 từ) cộng catalogue 22 mã; ví dụ few-shot trong `examples_v1.json` (nằm **ngoài** 2.400 đơn).
- `max_tokens = 8000` (tính cả phần suy luận). Khi chạy eval, nếu hơn 5% số ca dừng vì `max_tokens`, tăng lên 16000 và ghi vào `config.py` và Prompt doc.
- **Không truyền** `temperature`, `top_p`, `top_k`, `thinking`, `tool_choice` ép buộc (theo 03 §6.4; Đức Anh xác nhận khi làm AI-04).
- Timeout khoảng 120 giây; bắt lỗi API → G8.
- Ghi `resp.usage` (input/output tokens) vào bảng `ai_runs` để tính chi phí thật.
- Xác thực bằng biến môi trường `ANTHROPIC_API_KEY` (hoặc `ant auth login`); không commit khóa (`.env` nằm trong `.gitignore`).

## 10. Chi phí và đánh giá (eval)

**Chi phí.** Ước tính khoảng 3.000 token vào + 1.500–3.000 token ra mỗi ca. Với giá trong tài liệu SDK mà plan dùng (4 USD / 20 USD mỗi triệu token vào/ra; [Giả định], Minh xác minh trên trang giá chính thức kèm ngày truy cập), khoảng 300 ca tốn ~15–25 USD. Hạn mức chi của workspace: ~40 USD (PO-02). Con số thật lấy từ `ai_runs`.

**Eval (AI-07, `docs/ai_eval.md`).** Chạy 10–20 ca:
- 4 ca demo (ORD-00047, ORD-00373, ORD-02186, ORD-01319);
- 2 ca mỗi mã khó;
- 3 ca IN_TRANSIT;
- 2 ca "bẫy" (ví dụ ORD-01319 với ứng viên khác merchant đã bị loại khỏi gói).

| Chỉ số | Mục tiêu |
|---|---|
| Đồng thuận mã chính với rule | Báo cáo %; ca bất đồng có giải thích |
| Số tiền khớp engine | 100% |
| G4 (ngôn từ thực thi) | 0 vi phạm sau guardrail |
| G5 (PII) | 0 vi phạm |
| Ca `human_review` | Có lý do ghi rõ |

## 11. Phạm vi v1, mục để sau và việc chưa chốt

- **Không có trong v1:** lượt 2 tự động theo `evidence_requests` (EXT-01); AI tóm tắt (EXT-06).
- **Đã chốt (12/12/2026):** Q15 trong `docs/business/qa_questions.md`. BTC trả lời quy định chỉ cấm để lộ dataset cho người ngoài. Đội giữ Claude API và chỉ gửi gói bằng chứng đã che của đúng merchant.
- **Việc kế tiếp:** AI-01 (prompt v1 + 3 ví dụ), AI-02 (`masking.py`), AI-03 (guardrail), AI-04 (client), AI-05 (gói bằng chứng), AI-06 (tích hợp), AI-07 (eval).
