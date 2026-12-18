# DEV-20 · Biên bản rà code (bản rà trước, 18/12/2026)

Commit: `e937e3b` (main). Checklist: plan 04 §8. **Phải rà lại tại tag `v1.0.0-round2`** (Đức Anh, hạn 22/12).

| # | Mục | Kết quả | Ghi chú |
|---|---|---|---|
| 1 | Mã ORD/MCH/PAY/BNK trong điều kiện logic của `src/` | Đạt | Chỉ còn `DEMO_ORDERS`, `EVAL_EDGE_ORDERS` trong `ai/investigator.py`: danh sách ca để chạy cache AI, không dùng để phân loại. `egg-info` là README sinh tự động. |
| 2 | Cột chữ tự do (description, memo…) trong `evaluate/`, `linking.py` | Đạt | Chỉ xuất hiện trong docstring "không đọc để quyết định". |
| 3 | `bank_ref` trong `evaluate/` | Đạt | Không có. |
| 4 | `float(` trong `src/mra` | Đạt | Không có. |
| 5 | Hàm thực thi (`execute`, `send_`, `post_journal`, `refund_now`) | Đạt | Không có. |
| 6 | `customer_name`, `payer_name` | Đạt | Chỉ ở `governance/masking.py` và danh sách trường của `ai/evidence.py`; gói bằng chứng đi qua `Masker.record` (test `test_evidence.py` kiểm `KH-`). |
| 7 | Hàm public của `api.py` có `merchant_id` | Đạt | Ngoại lệ hợp lý: `merchant_ids()` (danh sách để chọn ở trang chào), `reset()` (xóa cache). |
| 8 | Test xáo dòng | Đạt | `tests/test_qa08_sqlite_shuffle.py` và các test rule có xáo thứ tự. |
| 9 | `make check-cache` | Đạt (rỗng) | `ai_cache/` chưa có file; chạy lại sau khi có khóa API và cache. |
| 10 | Key trong lịch sử git, `.env` trong lịch sử | Đạt | 0 kết quả trên mọi nhánh. |
| 11 | README chạy được từ clone sạch | Chưa rà lần này | Lần chạy gần nhất (DOC-01, 17/12) đạt; rà lại tại tag. |
| 12 | TODO/FIXME trong `src`, `app` | Đạt | Không có. |

Kết luận: không có P0/P1 ở commit này. Mục 9 và 11 phải chạy lại khi có cache AI và tag.
