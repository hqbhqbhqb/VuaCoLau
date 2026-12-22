# HANDOVER — cập nhật 22/12/2026

> Cập nhật sau khi chốt `v1.0.0-rc1` (tag tại `85583fb`). Số ở mục 2 đo lại ngày 22/12/2026 trên code dự thi, máy có dữ liệu.
> Từ rc1 không thêm tính năng, chỉ sửa lỗi, giao diện và tài liệu (`docs/SCOPE_FREEZE.md`, README §7.1). Hướng dẫn đầy đủ cho người dùng ở `README.md`; file này dành cho người tiếp quản code.

## 1. Trạng thái 1 dòng

- **Engine:** đủ 22 mã nguyên nhân. `make pipeline` chạy 2.400 đơn trong dưới 1 giây: 0 đơn UNCLASSIFIED, 4 ca `needs_review`, 469 đề xuất (257 có đổi sổ).
- **AI:** Claude `claude-opus-5-5` qua `src/mra/ai/`: gói bằng chứng đã che theo merchant, guardrail G1–G9, cache `ai_cache/` 38 file. Eval holdout 21 ca: 21/21 khớp mã chính và số tiền (`docs/ai_eval.md`).
- **App:** Streamlit, trang chào chọn vai trò và cửa hàng, cùng 7 trang: Tổng quan, Việc cần xử lý, Chi tiết ca, Kênh thanh toán, Phê duyệt, Nhật ký hoạt động, Quyền chia sẻ. Có thêm server FastAPI (`make api`).
- **Kiểm thử:** 602 test. QA-10 đạt 16/16. QA-11 hồi quy từ clone sạch tại rc1 đạt.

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
make check-cache
make pipeline
make demo-slice
make run
```

Kết quả mong đợi trên code dự thi (đo 22/12/2026):

| Lệnh | Kỳ vọng |
|---|---|
| `make setup` | In `18/18 file khớp md5 + số dòng`. Dữ liệu chỉ nằm trong `data/raw/` và `data/work/` (bị ignore) |
| `make test` | `602 passed`, khoảng 2 phút. Máy chưa có dữ liệu: `309 passed, 244 skipped` |
| `make test-unit` | `309 passed, 293 deselected` (đúng phần CI chạy) |
| `make lint` | `All checks passed!` |
| `make check-cache` | `Kiểm tra 38 file cache, lỗi 0.` |
| `make pipeline` | Xem chi tiết ngay dưới bảng |
| `make demo-slice` | Xem chi tiết ngay dưới bảng |
| `make run` | Trang chào chọn vai trò và mã cửa hàng, rồi vào 7 trang ở mục 1. Bấm theo 4 tình huống: README §7.2 |
| `make api` | Server FastAPI ở `http://127.0.0.1:8000`, tài liệu ở `/docs`. Phạm vi theo header `X-Merchant-Id` |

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

Ghi chú:

- **`reports/run_summary.json`:** `make pipeline` ghi đè file này (file có commit).
  - Nếu `git diff` chỉ đổi `generated_at`, `commit`, `runtime_seconds`, `timings_seconds` thì bỏ qua bằng `git checkout reports/run_summary.json`.
  - Nếu số khác thì engine đã đổi; commit file cùng PR đổi engine.
- **File khác `make pipeline` ghi:**
  - `reports/order_results.csv` (bị ignore);
  - `data/work/results.sqlite`: ca, đề xuất, phiếu duyệt, audit, đồng ý, kết quả và nhật ký chạy AI.
  - Lệnh thoát mã 1 nếu còn đơn UNCLASSIFIED.
- **Demo lại từ đầu:** xóa `data/work/results.sqlite` rồi chạy `make pipeline` (mọi phiếu duyệt, audit và đồng ý sẽ mất).
- **AI ở `AI_MODE=cache`:** ca có trong `ai_cache/` hiện phân tích AI. Ca khác hiện "Chưa có phân tích AI" cùng bằng chứng và đề xuất của rule. Ở `AI_MODE=live`, app chỉ hiện ca đã chạy live bằng CLI, nên demo dùng `cache`. Đổi prompt hoặc schema thì `make check-cache` báo lệch; tạo lại cache theo README §7.5.
- **Người duyệt mô phỏng:** khai trong `config/users.yaml`. Luật duyệt ở `docs/DECISIONS.md` ADR-008.

## 3. Nhánh và PR đang mở

| Nhánh | PR | Trạng thái | Việc còn lại |
|---|---|---|---|
| `task/BA-QA09-xac-nhan-ca-bien` | [#87](https://github.com/hqbhqbhqb/VuaCoLau/pull/87) BA-QA09 | Đã merge 20/12 | Không |

Các PR QA #1, #3, #5, #8 ở bản 13/12 đã merge. Các nhánh `task/*`, `qa/*`, `feat/*`, `docs/*` đã merge thì xóa được.

## 4. Việc còn lại đến khi nộp

| Việc | Người | Bước tiếp theo | File |
|---|---|---|---|
| Bỏ cờ `tentative` của E17, E21, E22, E24 | Hiếu | #87 đã merge 20/12; bỏ cờ nếu đồng ý kết luận của BA | `tests/oracle/edge_cases.yaml` |
| Đóng lỗi M4-01 (thiếu cache AI 4 ca demo) | Duy | Không còn tái hiện tại `003adea`; xác nhận đóng | `docs/qa/QA-10-bugs.md` |
| Duyệt ADR-005…008 (quy tắc tạm của engine) | Duy, Bảo | Duyệt hoặc đảo ngược theo dòng "Đảo ngược" của từng ADR | `docs/DECISIONS.md` |
| Tag dự thi `v1.0.0-round2`, nghiệm thu ZIP 22/12, Go/No-Go 23/12 12:00, nộp trước 15:00 ngày 23/12 (GMT+7) | Bảo nộp | README §9 đã ghi tên tag; ghi hash của tag vào `Vua Cỏ Lau_Source Code.txt` | `docs/SCOPE_FREEZE.md`, `README.md`, `docs/video_script.md` |
| Q&A còn chờ BTC: Q04 (ORDER_MAPPING_ERROR), Q11 (hạn chargeback) | Bảo | BTC trả lời khác thì đảo ngược ADR-005, ADR-007 | `docs/business/qa_questions.md` |

## 5. Bug đã biết

| Mô tả | Cách tái hiện | Mức (P0/P1/P2) | Gợi ý sửa |
|---|---|---|---|
| M4-01: thiếu cache AI của bốn ca demo | Không còn tái hiện tại `003adea` (QA-10 kiểm lại) | P1, chờ đóng | Duy xác nhận đóng; `make check-cache` phải báo 0 lỗi |

Giới hạn còn lại (chi tiết ở README §8): so báo có với net settlement chỉ chạy cho đơn không có dấu hiệu lệch khác; chưa hỗ trợ đầy đủ đơn trả làm nhiều lần; lượt 2 của AI chưa chạy lần nào trên bộ dữ liệu được cấp, chỉ có test.

Đã đóng từ bản 13/12:

- E26 (ORD-00104, tiền mặt): oracle và engine đã khớp, đóng ở QA-09 (#68).
- FALSE_PAYMENT_SUCCESS 15 đơn: QA-07 đếm độc lập ra 10 + 5 (#40). Quy tắc giữ ở ADR-005.
- 4 lỗi I001 thứ tự import: `make lint` đã sạch.
- Trang ca chưa hiện cờ "cần xem lại": đã sửa ở DEV-14 (#31).
- Lỗi về theo dõi sau khi từ chối, hoàn tiền trùng, báo có lệch, ghi chú duyệt và hai quyết định cùng lúc: đã sửa ngày 22/12, liệt kê ở README §7.1.

## 6. Quyết định tạm (đã ghi DECISIONS.md)

Các quy tắc tạm của engine nay ở `docs/DECISIONS.md` ADR-005…008, trạng thái chờ Duy và Bảo duyệt. Bảng dưới để tra mã cũ sang ADR và file code.

| ID cũ | ADR | Quyết định (tóm tắt) | File |
|---|---|---|---|
| GĐ-7 / D-07 | ADR-005 | ORDER_MAPPING_ERROR: một ca cho cả cặp; đơn B exposure 0; 2 người duyệt | `src/mra/evaluate/rules_bank_cash_mkt.py` |
| TẠM-1 | ADR-005 | FALSE_PAYMENT_SUCCESS gồm cả 5 đơn chỉ có payment `failed` | `src/mra/evaluate/rules_payment.py` |
| TẠM-4 | ADR-005 | Thẻ không rõ tuyến: FEE_OVERCHARGE + `needs_review` | `src/mra/evaluate/rules_fees_books.py` |
| TẠM-5 | ADR-005 | PROVIDER_HOLD dùng lịch payout tham chiếu | `src/mra/evaluate/rules_payment.py` |
| TẠM-6 | ADR-005 | Hoa hồng / khấu trừ chỉ gắn khi đúng số hợp đồng | `src/mra/evaluate/rules_fees_books.py` |
| TẠM-7 | ADR-005 | `days_overdue` chỉ cho COD_NOT_REMITTED, SETTLEMENT_LATE, PROVIDER_HOLD | `src/mra/evaluate/classifier.py` |
| TẠM-2 | ADR-006 | Tách VAT làm tròn xuống | `src/mra/evaluate/rules_payment.py` |
| TẠM-3 | ADR-006 | Tài khoản 3387 (hủy, thu trùng) và 138 (tranh chấp, thiếu quỹ) | `src/mra/recommend/actions.py`, `rules_bank_cash_mkt.py` |
| GĐ-8 | ADR-007 | Hạn hồ sơ chargeback 7 ngày (giả định) | `src/mra/config.py` |
| — | ADR-007 | Cửa sổ ghép báo có: ngày đặt đơn đến +3 ngày làm việc | `src/mra/config.py`, `rules_bank_cash_mkt.py` |
| TẠM-8 | ADR-008 | Luật người duyệt 1 và 2, người sửa nháp không duyệt | `src/mra/governance/approvals.py`, `config/users.yaml` |
| TẠM-9 | ADR-008 | Đồng ý chia sẻ chỉ do chủ shop; doanh thu đã xác minh = net đơn NONE | `src/mra/governance/consent.py` |

Giả định của phần mở rộng (theo dõi sau duyệt, cảnh báo chargeback, ngưỡng gợi ý kênh) ghi ở README §8.

## 7. Liên hệ

- Engine, pipeline, duyệt và audit: Đức Anh (GitHub VuHuyDucAnh). Ghi câu hỏi vào PR hoặc issue.
- AI (prompt, cache, eval): Duy. Oracle và kiểm thử: Hiếu. Nghiệp vụ: Minh. Phạm vi, tag và nộp bài: Bảo.
- Khóa Claude: Đức Anh giữ; Bảo phụ trách hạn mức chi.
- Bước nào ở mục 2 không chạy được: mở issue, ghi lệnh, commit và kết quả thật.

## Phụ lục — tìm code ở đâu

| Việc | File |
|---|---|
| Tham số nghiệp vụ (ngày chốt, ngưỡng duyệt, ân hạn, thứ tự mã, giả định) | `src/mra/config.py` |
| Nạp dữ liệu chỉ đọc | `src/mra/loader.py`, `scripts/setup_data.py` |
| Lịch, hợp đồng, nối khóa, forecast (Phụ lục A) | `calendar.py`, `contracts.py`, `linking.py`, `forecast.py` |
| 22 mã: luật A / B / C / COD, chọn mã chính | `src/mra/evaluate/rules_*.py`, `classifier.py` |
| Đề xuất + nháp + bút toán, gợi ý kênh | `src/mra/recommend/actions.py`, `channels.py` |
| Duyệt, audit, đồng ý | `src/mra/governance/`, `src/mra/store.py` |
| Chạy 2.400 đơn, run_summary | `src/mra/pipeline.py`, `src/mra/cli.py` |
| AI: gói bằng chứng, che dữ liệu, client, guardrail, cache | `src/mra/ai/`, `src/mra/governance/masking.py`, `ai_cache/` |
| Mọi dữ liệu cho UI (luôn kèm `merchant_id`, sai merchant → `ScopeError`) | `src/mra/api.py` |
| Giao diện Streamlit, phiên vai trò và cửa hàng | `app/Home.py`, `app/session.py`, `app/pages/` |
| Server HTTP | `src/mra/server.py` |
