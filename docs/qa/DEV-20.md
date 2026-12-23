# DEV-20 · Biên bản rà code theo checklist 04 §8

**12/12 mục đạt tại `main` `0a16fee` (19/12/2026, sau #82).** Không có P0. Người rà: Bảo (làm thay Đức Anh), chờ Đức Anh và Hiếu xem lại.
Lượt 1 (18/12, trước các tính năng mở rộng): `docs/review/DEV-20_ra_soat.md` (#63). 
**Rà lại ngày 23/12/2026 tại `1045c13`:** chạy lại mục 1–10 và 12, vẫn đạt (mục 8: 44 passed; mục 9: 38 file, 0 lỗi). Khác bảng dưới ở hai chỗ: mục 1 có thêm một dòng chú thích ở `governance/masking.py:129`, không phải điều kiện logic; mục 7 `api.dataset()` nay ở `permissions_ui.py:42`. Mục 11: clone sạch gần nhất là tại rc1.

| # | Mục | Lệnh / cách kiểm | Kết quả |
| --- | --- | --- | --- |
| 1 | Không ID cứng trong điều kiện logic | `grep -rnE "ORD-[0-9]{5}\|MCH-[0-9]{3}\|PAY-[0-9]{6}\|BNK-[0-9]{6}" src/` | Đạt. 3 chỗ, không chỗ nào là điều kiện tính tiền: `cli.py:300` mặc định `--merchants` của lệnh in tóm tắt; `ai/investigator.py:23,38` danh sách ca demo và ca biên để chọn bộ chạy AI (eval). |
| 2 | Cột chữ tự do không vào điều kiện `if` | `grep -rnE "description\|memo\|latest_note\|reason_text\|symptom" src/mra/evaluate src/mra/linking.py` | Đạt. Chỉ có trong docstring nói rõ là không đọc các cột này để quyết định. |
| 3 | Không phân loại theo tiền tố `bank_ref` | `grep -rn "bank_ref" src/mra/evaluate` | Đạt. Không có kết quả. |
| 4 | Không dùng float cho tiền | `grep -rn "float(" src/mra` | Đạt. Không có kết quả. |
| 5 | Không có hàm thực thi | `grep -rniE "def (execute\|send_\|post_journal\|refund_now)" src/` | Đạt. Không có kết quả. |
| 6 | Tên khách chỉ ở loader và masking | `grep -rnE "customer_name\|payer_name" src/ app/` | Đạt. Chỉ ở `governance/masking.py` và danh sách trường của `ai/evidence.py`; mọi bản ghi vào gói AI đi qua `masker.record` (tên thành `KH-XXXX`). |
| 7 | Hàm public của `mra/api.py` nhận `merchant_id`; test cô lập xanh | `inspect` 29 hàm public | Đạt. 5 hàm không nhận merchant là hạ tầng: `dataset`, `store`, `reset`, `merchant_ids` (chỉ mã), `forecast_to_dict`. App chỉ gọi `api.dataset()` ở `permissions_ui.py:43` để tạo masker theo `scope.merchant_id`; `server.py` không gọi hai hàm này. |
| 8 | Test xáo dòng, cô lập, phạm vi phiên, che PII | `pytest tests/test_isolation.py tests/test_qa08_sqlite_shuffle.py tests/test_session_scope.py tests/test_masking.py` | Đạt. 44 passed. |
| 9 | Cache AI khớp hash prompt | `make check-cache` | Đạt. 38 file, 0 lỗi. |
| 10 | Không lộ khóa trong lịch sử | `git log -p --all \| grep -ciE "sk-ant-…\|api_key = '…'"`; `git log --all -- .env` | Đạt. 0 dòng; `.env` chưa từng được commit. |
| 11 | README chạy được từ clone sạch | Clone mới tại tag rc1 rồi chạy đúng lệnh README | Xem `docs/qa/QA-11.md`. |
| 12 | Không còn TODO trong luồng demo | `grep -rnE "TODO\|FIXME" src app` | Đạt. Không có kết quả. |
