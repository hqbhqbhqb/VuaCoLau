# API Specification · `mra.api`

**Giao diện nội bộ (Python).** Lớp HTTP mỏng (FastAPI, §6) bọc đúng các hàm này, không thêm logic. App Streamlit (`app/`) và lớp HTTP lấy
mọi dữ liệu cửa hàng qua `src/mra/api.py`, không đọc SQLite trực tiếp; CLI (`mra.cli`) và test còn gọi thẳng các module engine. Đối tác (cổng thanh toán, sàn, hãng vận chuyển, ngân
hàng) đều **mô phỏng** bằng dữ liệu SQLite chỉ đọc của BTC. Claude chỉ được gọi ở `AI_MODE=live` khi
tạo cache, không gọi từ app. Luồng gọi: năm sơ đồ tuần tự `sequence_1` đến `sequence_5` trong [`docs/diagrams/`](diagrams/).

Đăng nhập mô phỏng: lớp HTTP tin mã cửa hàng trong header (`X-Merchant-Id`). Đăng nhập và phân quyền thật dự kiến làm ở Vòng 3.

Quy ước chung:

- Mọi hàm liệt kê dưới đây, trừ `merchant_ids()`, đều nhận `merchant_id`. Bản ghi không thuộc merchant đó, hoặc không tồn tại → `ScopeError`
  (cùng một lỗi, không lộ bản ghi thuộc shop nào).
- Trả `dict`/`list` thuần; ngày dạng `YYYY-MM-DD`; tiền là số nguyên VND, exposure dương = shop cần
  đòi, âm = shop đang giữ tiền của khách.
- Không có hàm thực hiện. Đề xuất cần một người duyệt đi `proposed → ready_manual`; cần hai người thì đi
  `proposed → approved_1 → ready_manual`. Khi còn chờ duyệt, đề xuất có thể bị `rejected`; sửa nháp thì về lại `proposed`.

## 1. Chạy đối soát

| Hàm | Đầu vào | Đầu ra chính | Lỗi |
|---|---|---|---|
| `merchant_ids()` | — | Danh sách mã merchant (không tên) | Dữ liệu lỗi (xem §5) |
| `merchant_overview(merchant_id)` | merchant | 4 ô tiền: đang về, có rủi ro, tiền của khách, sổ cần sửa; `matched_count`, `unclassified_count`, `top_actions` (3 ca đầu hàng đợi) | `ScopeError` |
| `merchant_kpis(merchant_id)` | merchant | `overall`, `by_channel`, `bank`: tỷ lệ khớp (đơn khớp đủ ÷ đơn có ngày tiền về dự kiến không muộn hơn ngày chốt; đơn còn trong thời gian ân hạn tính là chưa khớp), phí hiệu dụng, khấu trừ, tốc độ settlement, exposure mở, tuổi nợ | `ScopeError` |
| `exception_queue(merchant_id, include_in_transit=False, **filters)` | lọc `code`, `owner_team`, `priority`, `aging_bucket` (1 giá trị hoặc danh sách) | Ca ngoại lệ theo thứ tự P1 trước, \|exposure\| lớn trước; IN_TRANSIT ẩn mặc định, NONE không bao giờ có | `ScopeError`; bộ lọc lạ → `ValueError` |
| `channel_recommendations(merchant_id)` | merchant | Đề xuất kênh `keep`/`switch`/`add` (bỏ kênh do chủ shop quyết; chưa quy tắc nào đề xuất bỏ kênh), `reason_vi` dẫn số đếm của shop, `option_rank`, `vpbank_option` (dịch vụ, so sánh, điều kiện, nguồn phí có ngày); với kênh sàn là MerchantQR cho khách mua lại ngoài sàn | `ScopeError` |
| `bank_signals(merchant_id)` | merchant | 5 tín hiệu ngân hàng quan tâm: tỷ lệ hoàn tiền, tiền bị trừ vì tranh chấp thẻ, thanh toán không khớp đơn, tiền chủ shop tự nạp (`owner_topups`: tín hiệu nguồn tiền; không phải cảnh báo AML), tiền không rõ nguồn; mỗi tín hiệu có `source`, `records`, `amount_vnd`; `consent_active`. Gói chia sẻ (§4) không chứa tín hiệu nào trong 5 tín hiệu này | `ScopeError` |
| `owner_summary(merchant_id)` | merchant | Tóm tắt AI cho chủ shop `{title_vi, summary_vi, first_step_vi}` từ cache đã qua kiểm S1–S6, hoặc `None` (UI dùng mẫu soạn sẵn và ghi rõ là mẫu) | `ScopeError` |
| `bank_lines(merchant_id, kinds=None)` | loại dòng sao kê | Dòng sao kê đã phân loại (`payout`, `owner_capital`, `interest`…), cờ `revenue`, `aml_flag` (tiền chủ shop nạp, đánh dấu là tín hiệu nguồn tiền; không phải cảnh báo AML); không có nội dung, số tài khoản | `ScopeError` |

Chạy cả 2.400 đơn ngoài app: `make pipeline` (`mra.pipeline.run`) ghi `reports/run_summary.json` và
bảng `cases`/`actions` trong `data/work/results.sqlite`.

## 2. Điều tra một ca

| Hàm | Đầu vào | Đầu ra chính | Lỗi |
|---|---|---|---|
| `forecast(order_id, merchant_id)` | đơn | `contractual_net_vnd`, `expected_payout_date`, `grace_end_date`, `rail`, `rail_unresolved`, `reference_net_vnd`, `reference_payout_date`; chưa thu thành công thì net hợp đồng và ngày payout là null, riêng khoản bị giữ hoặc thu một phần vẫn có thể có hai trường tham chiếu | `ScopeError` |
| `case(order_id, merchant_id)` | đơn | `case_id`, `primary_code`/`primary_name`, `secondary_codes`, `is_exception`, `loss_stage`, `exposure_vnd` (+ `case_exposure_vnd`), `owner_team`, `priority`, `days_overdue`, `next_check_date`, `evidence_ids`, `needs_review`, `missing_evidence`, `actions[]` (loại, người nhận, số tiền, bút toán, số người duyệt, nháp, trạng thái, phiếu duyệt), `follow_up` (`dang_theo_doi` = đang theo dõi, kèm `recheck_date`; `da_dong` = đã đóng; hoặc `None` khi còn đề xuất chờ duyệt, mọi đề xuất đều bị từ chối, hoặc ca không có đề xuất; riêng ca nay đã khớp (NONE) mà trước đó có ít nhất một đề xuất đã đủ người duyệt thì trả `da_dong`; một số ca không trả, xem "Khi nào ca hiện đã đóng" bên dưới), `chargeback_deadline` (`deadline`, `days_left`, `level`; chỉ ca có CHARGEBACK) | `ScopeError` |
| `money_path(order_id, merchant_id)` | đơn | Đơn → payment → vận đơn COD → dòng settlement → sao kê → sổ; `bank_candidates` cho chuyển khoản chưa gắn (cờ `shared` khi một báo có là ứng viên của nhiều đơn) | `ScopeError` |
| `ai_analysis(order_id, merchant_id)` | đơn | `source` (`off`, `cache`, `live`, `fallback`), `result` (`InvestigationResult` đã qua guardrail, hoặc `None`), `violations` (G1–G9), `round` (1; chỉ là 2 khi AI xin thêm bằng chứng, app tìm được bản ghi mới và đã lưu câu trả lời thứ hai), `requested` (lớp bằng chứng AI xin), `added` (mã bản ghi thêm vào lượt 2) | `ScopeError` |
| `case_tickets(order_id, merchant_id)` | đơn | Ticket vận hành của mọi đơn trong ca, đã che PII, sắp theo ngày mở; chỉ đọc, không tạo ticket | `ScopeError` |

**Thiếu bằng chứng:** `case` vẫn trả kết luận của rule, kèm `needs_review = True` và `missing_evidence`;
chuyển khoản nhiều ứng viên để người chọn. **AI quá giờ hoặc lỗi** (từ chối, JSON hỏng, `max_tokens`,
trượt cache, gói không an toàn, vi phạm guardrail trừ G7): `ai_analysis` trả `result = None`; UI vẫn
hiện bằng chứng, phép tính, đề xuất của rule và nhãn **"Chưa có phân tích AI"**. Chỉ bất đồng G7 được
hiện cạnh kết luận rule, rule là mặc định. `ai_analysis` trả nguyên văn câu chữ AI đã lưu, không lọc câu
nêu sai số người duyệt (trang chi tiết ca mới lọc khi hiển thị); số người duyệt luôn lấy từ
`actions[].required_approvals` của `case`.

**Đã hoàn tiền nhưng sổ chưa đảo đủ doanh thu:** đơn có khoản hoàn `completed` không bao giờ là NONE khi tổng Nợ 511 và
Nợ 3331 của đơn chưa đạt số đã hoàn (tối đa bằng phải thu theo hóa đơn). Khi không luật nào khác bắt được, đơn là
UNCLASSIFIED kèm lý do và không hiện là đã đóng.

**Khi nào ca hiện đã đóng:** ca đã duyệt trả `da_dong` khi lần nhập dữ liệu sau đã khớp. Đã kiểm bằng hai lần nhập với một ca
quyết toán trễ. Một số ca không trả `da_dong` sau khi sổ đã sửa. Cặp `ORDER_MAPPING_ERROR` khi đó được xét như hai đơn
riêng với `case_id` mới và rời `follow_up_cases`. Đơn có khoản hoàn bị trừ trên quyết toán thì chuyển cho người xem ở dạng
UNCLASSIFIED. Ca thu trùng, `CHARGEBACK` và `CASH_DRAWER_SHORT` vẫn là `dang_theo_doi` sau khi hoàn tiền hoặc ghi sổ.

## 3. Duyệt đề xuất

| Hàm | Đầu vào | Đầu ra chính | Lỗi |
|---|---|---|---|
| `pending_actions(merchant_id)` | merchant | Đề xuất `proposed`/`approved_1` theo thứ tự hàng đợi, `approvals_done`/`required_approvals` | `ScopeError` |
| `follow_up_cases(merchant_id)` | merchant | Ca mà mọi đề xuất không bị từ chối đã đủ người duyệt (ít nhất một đề xuất được duyệt): `follow_up` đang theo dõi (ngày kiểm lại) hoặc đã đóng (engine chạy lại không còn thấy lệch). Gồm cả ca nay đã khớp (NONE), engine không còn đề xuất, mà trước đó có ít nhất một đề xuất đã đủ người duyệt: đã đóng (ngoại lệ: "Khi nào ca hiện đã đóng", §2). Kèm `chargeback_deadline` | `ScopeError` |
| `eligible_approvers(action_id, merchant_id, *, teams=None)` | đề xuất | Tên được duyệt ở bước tiếp theo (rỗng nếu đã chốt) | `ScopeError` |
| `approve(action_id, approver, merchant_id, decision="approve", comment="")` | `decision`: `approve` hoặc `reject` | `action`, `status`, `step` (1 hoặc 2), `audit_event_id` | `ScopeError`; `ApprovalError` (từ chối mà không ghi lý do, thiếu tên, người không có trong `config/users.yaml`, người 1 không thuộc `owner_team`, người 2 không phải chủ shop/kế toán trưởng/kế toán dịch vụ, trùng người, là maker, đề xuất đã chốt, phương án còn lại của ca PARTIAL_PAYMENT đã được duyệt); `RuntimeError` (đề xuất vừa đổi) |
| `edit_draft(action_id, editor, merchant_id, draft_text)` | nháp mới | `action`, `status` (về `proposed`), `audit_event_id`; người sửa thành maker. Chưa màn hình nào trong MVP dùng hàm này | `ScopeError`; `ApprovalError` (đã chốt, nháp rỗng, người lạ) |

Cần 2 người khi số tiền **trên** 1.000.000 đ hoặc đổi sổ. Đủ người → `ready_manual`: "sẵn sàng thực
hiện thủ công ngoài hệ thống". Đề xuất đã đổi nội dung hoặc trạng
thái từ lúc được đọc (sửa ở phiên khác, hoặc hai người quyết định cùng lúc) → `RuntimeError`, không ghi gì, UI yêu cầu xem lại đề xuất.

`comment` được che trước khi lưu vào phiếu duyệt và audit: tên người mua thành token `KH-XXXX`; email và dãy từ 9 chữ số
(điện thoại, tài khoản) không dính liền chữ cái hay tiền tố mã như `ORD-` thành `[đã ẩn]`. Số tiền từ 100.000.000 đ viết trong ghi chú vì thế cũng bị ẩn.

Ca PARTIAL_PAYMENT có hai đề xuất thay thế nhau (thu nốt, hoặc giảm công nợ). Một đề xuất đã có phiếu duyệt thì đề xuất kia
chỉ từ chối được.

## 4. Đồng ý và audit

| Hàm | Đầu vào | Đầu ra chính | Lỗi |
|---|---|---|---|
| `record_consent(merchant_id, by, purpose=PURPOSE_FINANCING)` | chủ shop | Bản ghi đồng ý + 1 audit_event `consent_granted` | `ScopeError`; `ValueError` (không phải chủ shop của merchant, mục đích lạ) |
| `revoke_consent(merchant_id, consent_id, by)` | mã đồng ý | Bản ghi đã thu hồi + audit `consent_revoked` | `ScopeError` (đồng ý của shop khác); `ValueError` (đã thu hồi) |
| `consents(merchant_id)` | merchant | Lịch sử đồng ý, cờ `active` | `ScopeError` |
| `verified_revenue_share(merchant_id, requested_by=…, purpose=…, role="bank_rm", *, owner_consent_id=None)` | người yêu cầu và vai trò ghi vào audit; `owner_consent_id` (chỉ truyền theo tên) khi chủ shop tự chuẩn bị gói, khi đó vai trò lấy từ `config/users.yaml` | Số đơn đã xác minh, số tiền net đã xác minh và phần chia theo tháng (đơn NONE), cùng tiền đang về, exposure mở, tổng góp vốn của chủ và tổng lãi để dùng nội bộ. Trong các số này, màn hình của RM (chuyên viên quan hệ khách hàng VPBank) và gói chia sẻ cho tải về không có gì ngoài nhóm đầu (`app/Home.py`; `app/permissions_ui.py`, `PACKAGE_FIELDS`). Không route HTTP nào mở hàm này. Audit `verified_revenue_shared`. Không gửi đi đâu | `ScopeError`; `ConsentError` khi chưa đồng ý hoặc đã thu hồi; `ValueError` khi thiếu người yêu cầu hoặc mục đích lạ. Khi có `owner_consent_id`: `ApprovalError` nếu người đó không có trong `config/users.yaml`, `ConsentError` nếu không phải chủ shop hoặc mã không phải đồng ý đang hiệu lực |
| `audit_log(merchant_id, case_id=None, actor=None, event=None, date_from=None, date_to=None)` | bộ lọc | Sự kiện: thời điểm, người, vai trò, việc, ca, bản ghi nguồn, trước/sau | `ScopeError` (ca của shop khác) |

## 5. Lỗi dữ liệu và mã lỗi

| Lỗi | Khi nào | Hành vi |
|---|---|---|
| `ScopeError` (`PermissionError`) | Sai merchant, mã không tồn tại | Trang Chi tiết ca báo "Không tìm thấy đơn trong phạm vi cửa hàng và vai trò hiện tại.", không hiện gì của shop khác |
| `ApprovalError` (`ValueError`) | Sai luật duyệt | Báo lý do, không ghi phiếu |
| `RuntimeError` | Đề xuất đã đổi từ lúc được đọc | Không ghi gì, yêu cầu mở lại ca |
| `ConsentError` (`PermissionError`) | Chưa có đồng ý | Khóa nút chia sẻ |
| `FileNotFoundError`, `ValueError` từ `mra.loader` | Thiếu SQLite, thiếu bảng, cột tiền rỗng | Dừng; chạy lại `make setup` (kiểm md5 + số dòng 18 file) |
| Đơn UNCLASSIFIED | Engine không gán được mã | `make pipeline` thoát mã 1; hiện tại 0 đơn |
| `NotImplementedError` | `case` với đơn UNCLASSIFIED (hiện tại 0 đơn) | UI hiện "Chưa phân loại" kèm lý do; cần người xem đơn |

## 6. HTTP (FastAPI)

`make api` chạy `uvicorn mra.server:app` ở `127.0.0.1:8000`; tài liệu tương tác ở `/docs`, schema
xuất sẵn ở [`docs/openapi.json`](openapi.json) (`make openapi`). Mỗi route gọi một hàm ở trên; riêng route duyệt gọi `pending_actions` trước để đồng bộ đề xuất engine đã đổi hoặc rút.

| Route | Hàm |
|---|---|
| `GET /merchant-overview`, `/merchant-kpis`, `/bank-signals`, `/owner-summary` | `merchant_overview`, `merchant_kpis`, `bank_signals`, `owner_summary` |
| `GET /exception-queue` (lọc `code`, `owner_team`, `priority`, `aging_bucket`, `include_in_transit`) | `exception_queue` |
| `GET /orders/{order_id}/case`, `/forecast`, `/money-path`, `/ai-analysis`, `/tickets` | `case`, `forecast`, `money_path`, `ai_analysis`, `case_tickets` |
| `GET /pending-actions`, `/follow-up-cases`, `/audit-log`, `/consents` | `pending_actions`, `follow_up_cases`, `audit_log`, `consents` |
| `POST /actions/{action_id}/approve` (`approver`, `decision`, `comment`) | `approve` (route ghi duy nhất) |

**Ví dụ (rút gọn: phản hồi thật có thêm trường).** Khách bị trừ tiền hai lần nên exposure âm: shop đang giữ 922.807 đ tiền của khách.

```
GET /orders/ORD-00373/case
X-Merchant-Id: MCH-011

200 OK
{
  "case_id": "CASE-ORD-00373",
  "merchant_id": "MCH-011",
  "primary_code": "DUPLICATE_CAPTURE",
  "loss_stage": "excess",
  "exposure_vnd": -922807,
  "owner_team": "payment_ops",
  "priority": "P1",
  "needs_review": false,
  "evidence_ids": ["ORD-00373", "PAY-000368", "PAY-000369", "..."]
}
```

**Ví dụ: duyệt một đề xuất (rút gọn).** Không cần gọi gì trước: route tự đồng bộ đề xuất của shop từ engine rồi mới ghi phiếu. Duyệt lại chính đề xuất đó trả 422.

```
POST /actions/CASE-ORD-00047-A1/approve
X-Merchant-Id: MCH-018
{"approver": "Ops vận chuyển 1", "decision": "approve", "comment": ""}

200 OK
{
  "action": {"type": "claim", "amount_vnd": 418460, "required_approvals": 1, "status": "ready_manual"},
  "status": "ready_manual",
  "step": 1,
  "audit_event_id": 1
}

422, ví dụ từ chối mà không ghi lý do
{"detail": "Từ chối phải ghi lý do để người làm đề xuất biết cần sửa gì"}
```

Thiếu header `X-Merchant-Id` hoặc phần thân sai định dạng cũng trả 422; khi đó `detail` là một danh sách.

Header là mã của shop khác → 403; cửa hàng không có → 404.

- Header bắt buộc `X-Merchant-Id` là phạm vi phiên **mô phỏng**, chưa phải xác thực: chỉ chạy trên máy.
- Mã lỗi: cửa hàng không có → 404; `ScopeError` (shop khác hoặc mã không tồn tại, cùng một lỗi) → 403;
  `ApprovalError`/`ValueError` → 422 (gồm duyệt cả hai phương án của ca PARTIAL_PAYMENT); đề xuất đã đổi hoặc
  người khác vừa quyết định → 409.
- Không có route chuyển tiền, ghi sổ, sửa nháp, ghi đồng ý hay gửi tin. AI chỉ đọc theo `AI_MODE`.
