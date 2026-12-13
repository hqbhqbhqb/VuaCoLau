# HANDOVER — 13/12/2026, commit `ddd203b`

> Đức Anh nghỉ 17/12. File viết sớm, ngày 13/12, khi DEV-01…10, DEV-12 và DEV-13 đã merge.
> Có PR mới trước 17/12 thì cập nhật lại các mục 1, 3 và 4.

## 1. Trạng thái 1 dòng

- Engine đã đủ 22 mã (nhóm luật A, B, C) và phần quản trị.
- `make pipeline` chạy 2.400 đơn trong dưới 1 giây: 0 đơn UNCLASSIFIED, 4 ca `needs_review`.
- App mới có trang chủ và trang Chi tiết ca bản tối thiểu.
- Phần AI mới có tham số gọi model (`src/mra/ai/config.py`) và lệnh thử khóa `make ai-ping`;
  chưa có client, cache và prompt (AI-04…06).

## 2. Chạy từ đầu (máy trống)

Cần:

- Python 3.11 trở lên, GNU make, bash, git. Trên Windows dùng Git Bash hoặc WSL.
- Không cần API key. Mọi lệnh dưới đây chạy với `AI_MODE=off` hoặc `cache`, không gọi mạng.
  Chỉ `make ai-ping` và `AI_MODE=live` cần khóa (README, mục Khóa Claude API).
  Khóa của nhóm do Đức Anh giữ; `make ai-ping` đã chạy được với khóa này ngày 13/12/2026.
  Cần khóa thì xin Đức Anh qua tin nhắn riêng rồi lưu vào `.env`.

```bash
git clone https://github.com/hqbhqbhqb/VuaCoLau.git
cd VuaCoLau
make install
make setup ZIP="<đường dẫn ZIP chính thức>"
make test
make pipeline
make demo-slice
make run
```

Kết quả mong đợi ở commit `ddd203b`:

| Lệnh | Kỳ vọng |
|---|---|
| `make setup` | In `18/18 file khớp md5 + số dòng`. Dữ liệu chỉ nằm trong `data/raw/` và `data/work/` (bị ignore) |
| `make test` | `236 passed`, không xfail, khoảng 50 giây. Máy chưa có dữ liệu: `79 passed, 157 skipped` |
| `make test-unit` | `79 passed, 157 deselected` (đúng phần CI chạy) |
| `make lint` | `All checks passed!` |
| `make pipeline` | Xem chi tiết ngay dưới bảng |
| `make demo-slice` | Xem chi tiết ngay dưới bảng |
| `make run` | Trang chủ (chân trang có commit, `AI_MODE`, ngày chốt) và trang **Chi tiết ca** (chi tiết dưới bảng) |

`make pipeline` in ra:

- `Chạy 2400 đơn (all) · 2392 ca · UNCLASSIFIED 0 · cần xem lại 4 ca`
- Exposure `+62.569.719 đ / -17.436.254 đ`
- IN_TRANSIT `220 đơn, 126.448.053 đ`
- 469 đề xuất, exit 0

`make demo-slice` in 3 ca:

- **ORD-00047:** COD_NOT_REMITTED, +418.460 đ, carrier_ops, đề xuất claim J&T.
- **ORD-02186:** IN_TRANSIT, không hành động, kiểm lại 04/12/2026.
- **ORD-00373:** DUPLICATE_CAPTURE, −922.807 đ, payment_ops, 3 đề xuất:
  - hoàn 931.000 đ — 1 người duyệt;
  - bút toán 931.000 đ — 2 người duyệt;
  - đòi phí 8.193 đ — 1 người duyệt.

Trang **Chi tiết ca** của `make run` có:

- chọn merchant tạm thời (chờ UI-01);
- dải "đường đi của tiền";
- các đề xuất;
- ô chọn người duyệt;
- nhật ký audit.

Ghi chú:

- **`reports/run_summary.json`:** `make pipeline` ghi đè file này (file có commit).
  - Nếu `git diff` chỉ đổi `generated_at`, `commit`, `runtime_seconds`, `timings_seconds` thì bỏ qua bằng `git checkout reports/run_summary.json`.
  - Nếu số khác thì engine đã đổi; commit file cùng PR đổi engine.
- **File khác `make pipeline` ghi:**
  - `reports/order_results.csv` (bị ignore);
  - `data/work/results.sqlite`: ca, đề xuất, phiếu duyệt, audit, đồng ý. File của bản cũ được tự thêm cột.
  - Lệnh thoát mã 1 nếu còn đơn UNCLASSIFIED.
- **Demo lại từ đầu:** xóa `data/work/results.sqlite` rồi chạy `make pipeline` (mọi phiếu duyệt, audit và đồng ý sẽ mất).
- **Lệnh chưa làm:** `make check-cache` và `make export-prompts` mới chỉ in TODO (AI-04, DOC-06).
- **Người duyệt mô phỏng:** khai trong `config/users.yaml`.
  - Người duyệt 1 phải thuộc đội owner của đề xuất.
  - Người duyệt 2 phải là chủ shop, kế toán trưởng hoặc kế toán dịch vụ.
  - Thử duyệt 2 bước trên app: ORD-00373 (MCH-011) → đề xuất bút toán → "Ops thanh toán 1" → "Kế toán trưởng MCH-011".

Sau khi merge 4 PR QA đang mở (#1, #3, #8, #5; xem mục 3):

- Đã thử gộp cục bộ trên `ddd203b`: không xung đột.
- `make test` kỳ vọng `294 passed, 1 xfailed`. Xfail là `tests/test_isolation.py::test_evidence_pack_is_scoped`, chờ AI-05 vì chưa có `mra.ai.evidence`.
- `make lint` sẽ báo 4 lỗi thứ tự import (mục 5).

## 3. Nhánh và PR đang mở

| Nhánh | PR | Trạng thái | Việc còn lại |
|---|---|---|---|
| `qa/qa-01-demo-oracle` | [#1](https://github.com/hqbhqbhqb/VuaCoLau/pull/1) QA-01 | Mở, base `main` | Merge trước tiên, vì #3 và #8 xếp chồng lên nhánh này |
| `qa/qa-03-oracle-tests` | [#3](https://github.com/hqbhqbhqb/VuaCoLau/pull/3) QA-03 | Mở, base `qa/qa-01-demo-oracle`; Đức Anh đã approve | Sau #1: đổi base sang `main` rồi merge |
| `qa/qa-05-merchant-isolation` | [#8](https://github.com/hqbhqbhqb/VuaCoLau/pull/8) QA-05 | Mở, base `qa/qa-03-oracle-tests` | Sau #3: đổi base sang `main` rồi merge |
| `qa/qa-04-edge-oracle` | [#5](https://github.com/hqbhqbhqb/VuaCoLau/pull/5) QA-04 | Mở, base `main`; có comment E26 của Đức Anh | Hiếu trả lời E26 (mục 5) rồi merge |

Các nhánh `task/DEV-*` còn trên remote đều đã merge, xóa được.

## 4. Việc dở (theo mã task)

| Task | % xong | Bước tiếp theo cụ thể | File liên quan |
|---|---|---|---|
| DEV-14 · Trang Chi tiết ca + hộp phê duyệt + panel AI (Đức Anh, hạn 19/12) | ~30% (ước) | (1) Hiện cờ `needs_review` + `missing_evidence`. (2) Hoàn thiện dải 5 cột cho 4 ca demo (ORD-00047, ORD-02186, ORD-00373, ORD-01319). (3) Thêm trang `5_Phe_duyet.py` liệt kê đề xuất đang chờ của merchant. (4) Panel AI, sau AI-06 | `app/pages/3_Chi_tiet_ca.py`; `api.case`, `api.money_path`, `api.approve`, `api.eligible_approvers`, `api.edit_draft`, `api.audit_log` |
| UI-06 · Trang Audit + Đồng ý (Hiếu) | API đã có, UI chưa làm | Xem các hàm api ngay dưới bảng | `app/pages/6_Audit.py`, `app/pages/7_Dong_y.py`; `src/mra/api.py` |
| QA-07 · `signal_counts.yaml` (Hiếu) | Chưa có file | Đếm độc lập rồi so với `by_primary_code` trong `reports/run_summary.json`; xác nhận FALSE_PAYMENT_SUCCESS (mục 5) | `tests/oracle/signal_counts.yaml` |
| AI-04/05/06 (Duy, Hiếu) | `src/mra/ai/` mới có `config.py` (model, effort, max_tokens, timeout, fallback, giá) và `ping.py` | `make check-cache`, `make export-prompts` còn TODO. Test xfail `test_evidence_pack_is_scoped` tự chuyển thành pass khi có `mra.ai.evidence.build_pack` | `Makefile`, `src/mra/ai/` |

Hàm api cho UI-06:

- `api.audit_log(merchant_id, case_id=None, actor=, event=, date_from=, date_to=)`
- `api.record_consent`, `api.revoke_consent`, `api.consents`
- `api.verified_revenue_share`: báo `ConsentError` khi chưa có đồng ý. Dùng lỗi này để khóa nút chia sẻ.

## 5. Bug đã biết

| Mô tả | Cách tái hiện | Mức (P0/P1/P2) | Gợi ý sửa |
|---|---|---|---|
| Oracle E26 (ORD-00104, tiền mặt) để trống ngày payout; engine ra 04/09/2026, ân hạn 07/09/2026 | `python -m mra.cli forecast` → dòng ORD-00104 trong `reports/forecast.csv`, so với E26 trong `tests/oracle/edge_cases.yaml` (PR #5) | P2 | Engine theo Phụ lục A: CASH SLA 0, giờ chốt 24. 3 đơn tiền mặt trong practice của BTC đều có ngày. Đề nghị QA sửa oracle; dev không tự sửa oracle |
| FALSE_PAYMENT_SUCCESS ra 15 đơn: 10 đơn `paid` không có payment, 5 đơn chỉ có payment `failed` | `make pipeline` → `by_primary_code.FALSE_PAYMENT_SUCCESS` | P2, chờ xác nhận | QA-07 đếm độc lập. Nếu chốt 10 thì Minh/Duy quyết mã cho 5 đơn còn lại |
| Trang ca chưa hiện cờ "cần xem lại". 4 đơn FEE_OVERCHARGE chưa rõ tuyến thẻ: ORD-00223, ORD-01267, ORD-01475, ORD-02156 | `make run` → Chi tiết ca → ORD-00223: không có cảnh báo | P2 | DEV-14: đọc `needs_review`, `missing_evidence` từ `api.case` |
| Sau khi merge các PR QA, `make lint` báo 4 lỗi I001 (thứ tự import) ở `tests/oracle/loader.py`, `tests/test_demo_cases.py`, `tests/test_isolation.py`, `tests/test_practice_set.py` | Merge #1, #3, #8, #5 rồi chạy `make lint` | P2 (CI không chạy lint nên không đỏ) | `.venv/bin/python -m ruff check --fix tests` |

## 6. Quyết định tạm (đã ghi DECISIONS.md)

`docs/DECISIONS.md` chưa có trong repo (PO-01 của Duy). Các quyết định dưới đây đã ghi trong mô tả PR tương ứng. Duy và Bảo chép sang DECISIONS.md hoặc đảo ngược. Mã "TẠM-n" chỉ dùng tạm để tra.

| ID | Quyết định | Lý do | Cách đảo ngược |
|---|---|---|---|
| GĐ-8 | `CHARGEBACK_RESPONSE_DAYS = 7` (hạn khiếu nại chargeback); với ORD-01219 hạn đã qua | Không có nguồn có ngày (Q11) | Sửa `src/mra/config.py`; UI ghi nhãn "giả định" |
| GĐ-7 / D-07 | ORDER_MAPPING_ERROR: một ca cho cả cặp đơn; đơn B exposure 0, đơn A + số khách phải trả; đổi sổ nên cần 2 người duyệt | Gói dữ liệu không có ví dụ mẫu (03 §5.2) | `src/mra/evaluate/rules_bank_cash_mkt.py`; oracle E17/E21/E22 đang `tentative` |
| TẠM-1 | FALSE_PAYMENT_SUCCESS gồm cả 5 đơn chỉ có payment `failed` | 04 §5 có dòng "Payment failed: 5" | `src/mra/evaluate/rules_payment.py` |
| TẠM-2 | Tách VAT làm tròn xuống: `vat = số tiền × thuế // (10000 + thuế)` | Khớp cách làm tròn của sổ trên cả 2.400 đơn | `rules_payment.py` (hàm tách VAT) |
| TẠM-3 | Hủy đơn: đảo doanh thu sang 3387. Thu trùng: Có 3387. Khoản bị trừ do tranh chấp và phần thiếu quỹ: treo ở 138 | Danh mục tài khoản của đề không có tài khoản dự phòng | `src/mra/recommend/actions.py`, `rules_bank_cash_mkt.py` |
| TẠM-4 | Thẻ không rõ tuyến (4 đơn): FEE_OVERCHARGE + `needs_review`, không ép mã | Dữ liệu không ghi tuyến thẻ | `src/mra/evaluate/rules_fees_books.py` |
| TẠM-5 | PROVIDER_HOLD dùng lịch payout tham chiếu (`internal_schedule`) | Hợp đồng không có lịch cho lần `held` | `rules_payment.py` |
| TẠM-6 | Mã hoa hồng / khấu trừ chỉ gắn khi dòng settlement đúng số theo hợp đồng. Lệch số thì để người xem | Tránh gắn sai mã | `rules_fees_books.py` |
| TẠM-7 | `days_overdue` chỉ tính cho COD_NOT_REMITTED, SETTLEMENT_LATE, PROVIDER_HOLD; IN_TRANSIT = 0; mã khác ghi `-` | Chỉ các mã này gắn với hạn tiền về | `src/mra/evaluate/classifier.py` |
| TẠM-8 | Duyệt: xem quy tắc ngay dưới bảng | 03 §5.5 | `src/mra/governance/approvals.py`, `config/users.yaml` |
| TẠM-9 | Đồng ý: xem quy tắc ngay dưới bảng | ĐỀ tr.4 §6.4, tr.11 | `src/mra/governance/consent.py` |

Quy tắc duyệt (TẠM-8):

- Người duyệt 1 thuộc đội owner, kể cả khi đề xuất chỉ cần 1 người.
- Người duyệt 2 chỉ là chủ shop, kế toán trưởng hoặc kế toán dịch vụ.
- Người sửa nháp (maker) không được duyệt hay từ chối.
- Sửa nháp làm phiếu duyệt cũ hết hiệu lực.

Quy tắc đồng ý (TẠM-9):

- Chỉ chủ shop của chính merchant được ghi hoặc thu hồi đồng ý.
- Doanh thu đã xác minh = net của các đơn NONE, không gồm góp vốn và lãi tiền gửi.

## 7. Liên hệ

- Hiếu điều phối 17/12. Duy (AI) có mặt 17/12. Đức Anh quay lại 18/12.
- Câu hỏi về engine: ghi vào PR hoặc issue cho Đức Anh (GitHub VuHuyDucAnh).
- Bước nào trong mục 2 không chạy được: ghi vào task QA-08 (03 §7, DEV-11).

## Phụ lục — tìm code ở đâu

| Việc | File |
|---|---|
| Tham số nghiệp vụ (ngày chốt, ngưỡng duyệt, ân hạn, thứ tự mã) | `src/mra/config.py` |
| Nạp dữ liệu chỉ đọc | `src/mra/loader.py`, `scripts/setup_data.py` |
| Lịch, hợp đồng, nối khóa, forecast (Phụ lục A) | `calendar.py`, `contracts.py`, `linking.py`, `forecast.py` |
| 22 mã: luật A / B / C / COD, chọn mã chính | `src/mra/evaluate/rules_*.py`, `classifier.py` |
| Đề xuất + nháp + bút toán | `src/mra/recommend/actions.py` |
| Duyệt, audit, đồng ý | `src/mra/governance/`, `src/mra/store.py` |
| Chạy 2.400 đơn, run_summary | `src/mra/pipeline.py`, `src/mra/cli.py` |
| Mọi dữ liệu cho UI (luôn kèm `merchant_id`, sai merchant → `ScopeError`) | `src/mra/api.py` |
