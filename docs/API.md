# API Specification · `mra.api`

**Giao diện nội bộ (Python), không phải HTTP.** App Streamlit (`app/`), CLI (`mra.cli`) và test chỉ gọi
`src/mra/api.py`; không ai đọc SQLite trực tiếp. Đối tác (cổng thanh toán, sàn, hãng vận chuyển, ngân
hàng) đều **mô phỏng** bằng dữ liệu SQLite chỉ đọc của BTC. Claude chỉ được gọi ở `AI_MODE=live` khi
tạo cache, không gọi từ app. Luồng gọi: [`docs/diagrams/sequence.mmd`](diagrams/sequence.mmd).

Quy ước chung:

- Mọi hàm nhận `merchant_id`. Bản ghi không thuộc merchant đó, hoặc không tồn tại → `ScopeError`
  (cùng một lỗi, không lộ bản ghi thuộc shop nào).
- Trả `dict`/`list` thuần; ngày dạng `YYYY-MM-DD`; tiền là số nguyên VND, exposure dương = shop cần
  đòi, âm = shop đang giữ tiền của khách.
- Không có hàm thực hiện. Trạng thái đề xuất chỉ đi `proposed → approved_1 → ready_manual` (hoặc
  `rejected`).

## 1. Chạy đối soát

| Hàm | Đầu vào | Đầu ra chính | Lỗi |
|---|---|---|---|
| `merchant_ids()` | — | Danh sách mã merchant (không tên) | Dữ liệu lỗi (xem §5) |
| `merchant_overview(merchant_id)` | merchant | 4 ô tiền: đang về, có rủi ro, tiền của khách, sổ cần sửa; `matched_count`, `unclassified_count`, `top_actions` (3 ca đầu hàng đợi) | `ScopeError` |
| `merchant_kpis(merchant_id)` | merchant | `overall`, `by_channel`, `bank`: tỷ lệ khớp, phí hiệu dụng, khấu trừ, tốc độ settlement, exposure mở, tuổi nợ | `ScopeError` |
| `exception_queue(merchant_id, include_in_transit=False, **filters)` | lọc `code`, `owner_team`, `priority`, `aging_bucket` (1 giá trị hoặc danh sách) | Ca ngoại lệ theo thứ tự P1 trước, \|exposure\| lớn trước; IN_TRANSIT ẩn mặc định, NONE không bao giờ có | `ScopeError`; bộ lọc lạ → `ValueError` |
| `channel_recommendations(merchant_id)` | merchant | Đề xuất kênh `keep`/`switch`/`add`/`drop`, `reason_vi` dẫn số đếm của shop, `option_rank`, `vpbank_option` (dịch vụ, so sánh, điều kiện, nguồn phí có ngày) hoặc `None` cho kênh sàn | `ScopeError` |
| `bank_lines(merchant_id, kinds=None)` | loại dòng sao kê | Dòng sao kê đã phân loại (`payout`, `owner_capital`, `interest`…), cờ `revenue`, `aml_flag`; không có nội dung, số tài khoản | `ScopeError` |

Chạy cả 2.400 đơn ngoài app: `make pipeline` (`mra.pipeline.run`) ghi `reports/run_summary.json` và
bảng `cases`/`actions` trong `data/work/results.sqlite`.

## 2. Điều tra một ca

| Hàm | Đầu vào | Đầu ra chính | Lỗi |
|---|---|---|---|
| `forecast(order_id, merchant_id)` | đơn | `contractual_net_vnd`, `expected_payout_date`, `grace_end_date`, `rail`, `rail_unresolved`, `reference_net_vnd`; để trống khi chưa thu thành công | `ScopeError` |
| `case(order_id, merchant_id)` | đơn | `case_id`, `primary_code`/`primary_name`, `secondary_codes`, `is_exception`, `loss_stage`, `exposure_vnd` (+ `case_exposure_vnd`), `owner_team`, `priority`, `days_overdue`, `next_check_date`, `evidence_ids`, `needs_review`, `missing_evidence`, `actions[]` (loại, người nhận, số tiền, bút toán, số người duyệt, nháp, trạng thái, phiếu duyệt) | `ScopeError` |
| `money_path(order_id, merchant_id)` | đơn | Đơn → payment → vận đơn COD → dòng settlement → sao kê → sổ; `bank_candidates` cho chuyển khoản chưa gắn (cờ `shared` khi một báo có là ứng viên của nhiều đơn) | `ScopeError` |
| `ai_analysis(order_id, merchant_id)` | đơn | `source` (`off`, `cache`, `live`, `fallback`), `result` (`InvestigationResult` đã qua guardrail, hoặc `None`), `violations` (G1–G9) | `ScopeError` |

**Thiếu bằng chứng:** `case` vẫn trả kết luận của rule, kèm `needs_review = True` và `missing_evidence`;
chuyển khoản nhiều ứng viên để người chọn. **AI quá giờ hoặc lỗi** (từ chối, JSON hỏng, `max_tokens`,
trượt cache, gói không an toàn, vi phạm guardrail trừ G7): `ai_analysis` trả `result = None`; UI vẫn
hiện bằng chứng, phép tính, đề xuất của rule và nhãn **"Chưa có phân tích AI"**. Chỉ bất đồng G7 được
hiện cạnh kết luận rule, rule là mặc định.

## 3. Duyệt đề xuất

| Hàm | Đầu vào | Đầu ra chính | Lỗi |
|---|---|---|---|
| `pending_actions(merchant_id)` | merchant | Đề xuất `proposed`/`approved_1` theo thứ tự hàng đợi, `approvals_done`/`required_approvals` | `ScopeError` |
| `eligible_approvers(action_id, merchant_id, teams=None)` | đề xuất | Tên được duyệt ở bước tiếp theo (rỗng nếu đã chốt) | `ScopeError` |
| `approve(action_id, approver, merchant_id, decision="approve", comment="")` | `decision`: `approve` hoặc `reject` | `action`, `status`, `step` (1 hoặc 2), `audit_event_id` | `ScopeError`; `ApprovalError` (từ chối mà không ghi lý do, thiếu tên, người không có trong `config/users.yaml`, người 1 không thuộc `owner_team`, người 2 không phải chủ shop/kế toán trưởng/kế toán dịch vụ, trùng người, là maker, đề xuất đã chốt) |
| `edit_draft(action_id, editor, merchant_id, draft_text)` | nháp mới | `action`, `status` (về `proposed`), `audit_event_id`; người sửa thành maker | `ScopeError`; `ApprovalError` (đã chốt, nháp rỗng, người lạ) |

Cần 2 người khi số tiền **trên** 1.000.000 đ hoặc đổi sổ. Đủ người → `ready_manual`: "sẵn sàng thực
hiện thủ công ngoài hệ thống". Đề xuất vừa đổi ở phiên khác → `RuntimeError`, UI yêu cầu mở lại ca.

## 4. Đồng ý và audit

| Hàm | Đầu vào | Đầu ra chính | Lỗi |
|---|---|---|---|
| `record_consent(merchant_id, by, purpose=PURPOSE_FINANCING)` | chủ shop | Bản ghi đồng ý + 1 audit_event `consent_granted` | `ScopeError`; `ValueError` (không phải chủ shop của merchant, mục đích lạ) |
| `revoke_consent(merchant_id, consent_id, by)` | mã đồng ý | Bản ghi đã thu hồi + audit `consent_revoked` | `ScopeError` (đồng ý của shop khác); `ValueError` (đã thu hồi) |
| `consents(merchant_id)` | merchant | Lịch sử đồng ý, cờ `active` | `ScopeError` |
| `verified_revenue_share(merchant_id, requested_by=…, purpose=…)` | người yêu cầu | Doanh thu đã xác minh (đơn NONE), theo tháng, tiền đang về, exposure mở, góp vốn và lãi tách riêng; audit `verified_revenue_shared`. Không gửi đi đâu | `ConsentError` khi chưa đồng ý hoặc đã thu hồi; `ValueError` khi thiếu người yêu cầu |
| `audit_log(merchant_id, case_id=None, actor=None, event=None, date_from=None, date_to=None)` | bộ lọc | Sự kiện: thời điểm, người, vai trò, việc, ca, bản ghi nguồn, trước/sau | `ScopeError` (ca của shop khác) |

## 5. Lỗi dữ liệu và mã lỗi

| Lỗi | Khi nào | Hành vi |
|---|---|---|
| `ScopeError` (`PermissionError`) | Sai merchant, mã không tồn tại | UI báo "không thuộc merchant đang chọn", không hiện gì của shop khác |
| `ApprovalError` (`ValueError`) | Sai luật duyệt | Báo lý do, không ghi phiếu |
| `ConsentError` (`PermissionError`) | Chưa có đồng ý | Khóa nút chia sẻ |
| `FileNotFoundError`, `ValueError` từ `mra.loader` | Thiếu SQLite, thiếu bảng, cột tiền rỗng | Dừng; chạy lại `make setup` (kiểm md5 + số dòng 18 file) |
| Đơn UNCLASSIFIED | Engine không gán được mã | `make pipeline` thoát mã 1; hiện tại 0 đơn |
| `NotImplementedError` | Hàm của task chưa làm | UI ẩn phần đó, test đánh dấu xfail |
