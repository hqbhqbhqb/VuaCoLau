# QA-10 · Theo dõi lỗi M4

**M4-01 · P1 · Thiếu cache AI của bốn ca demo**

| Thuộc tính | Nội dung |
| --- | --- |
| Trạng thái | Tái hiện 2/2 lần tại `f4350d5` trên hai SQLite riêng. Không còn tái hiện tại `003adea`, chờ Duy xác nhận đóng. |
| Mốc kiểm tra | `f4350d5`, ngày 19/12/2026, checklist 04 §6.2 dòng 02 và yêu cầu AI áp dụng cho bốn ca |
| Kiểm tra lại / review | Hiếu / Duy |
| Ảnh | `02-cache-log.png`, `02-cache.png`, `05-case-b.png`, `08-case-b.png`, `09-case-b.png` |
| Ảnh đối chứng khi chủ động tắt AI | `15-home.png`, `15-off.png` |

## Cách tái hiện tại `f4350d5`

1. Dùng checkout sạch tại commit trên, nạp dữ liệu H4B cục bộ theo README. Trong môi trường Python đã cài của dự án, chạy các lệnh PowerShell dưới đây.
2. Chọn Chủ shop, MCH-018, mở Ngoại lệ và ORD-00047. Xem mục Phân tích AI cùng phần nháp. Lặp lại với ORD-00373 (MCH-011), ORD-02186 (MCH-018, bật Hiện tiền đang về) và ORD-01319 (MCH-005).

```powershell
$env:AI_MODE = 'cache'
python -m mra.cli run --all --report data/work/m4-summary.json
python -m mra.ai.cache --check
python -m mra.cli ai --cases demo --mode cache
python -m streamlit run app/Home.py
```

**Kỳ vọng.** Đủ bốn kết quả đọc lại từ cache hợp lệ. Mỗi ca có diễn giải theo trình tự và mã bằng chứng. Riêng ORD-00047 cần nháp đòi J&T, không lộ PII và không khẳng định đã gửi.

**Thực tế.** Trình kiểm tra duyệt 0 tệp và báo 0 lỗi. Lệnh đọc bốn ca trả mã 1 với 4 lần `cache_miss`. SQLite ghi bốn dòng `source=fallback` và không có `result_json` nào. Cả bốn màn hình đều ghi “Chưa có phân tích AI”. Nháp hệ thống vẫn hiện cho ca có hành động. Chưa thể xác minh nội dung, trích dẫn hoặc PII trong đầu ra AI thật.

**Tác động.** Thiếu thành phần bắt buộc để demo AI ở M4. Ứng dụng vẫn chạy, các số tiền và ngày của bốn ca khớp oracle. Xếp P1 theo 04 §11. Chưa có bằng chứng hash sai hay lỗi tính tiền.

## Điều kiện đóng

- Đội cung cấp cache đã được duyệt theo đúng prompt và schema của bản demo. Không đưa khóa hay dữ liệu thô vào repo.
- Từ checkout sạch, chạy lại kiểm tra hash và đọc cache. Yêu cầu đủ 4/4 kết quả, không có lỗi đọc, mã thoát 0. Không dùng riêng kết quả “0 lỗi” khi không có tệp.
- Mở lại bốn ca trên Streamlit. Kiểm tra mã chứng từ từng bước, số tiền, nháp, quyết định chờ của ORD-02186, không lộ PII hoặc tuyên bố đã thực hiện. Chụp ảnh thay thế cho mục 02 và ghi hash commit đã xác minh.
- Kiểm tra lại chế độ tắt AI trong phiên riêng. Ghi kết quả dòng 15 độc lập với dòng 02.

## Kết quả kiểm tra lại

Tại [003adea](https://github.com/hqbhqbhqb/VuaCoLau/commit/003adea01bc7e10dea967f40f18df6a4dcab1057), sau [PR #69](https://github.com/hqbhqbhqb/VuaCoLau/pull/69), kiểm tra 38 tệp cache hợp lệ và đọc 4/4 ca demo với mã thoát 0. Không gọi API AI trực tuyến.

| Mục 02 · Đơn | Quan sát trên Streamlit | Ảnh phân tích và nháp |
| --- | --- | --- |
| ORD-00047 | Nháp đòi J&T 418.460 đ, vận đơn SHP-000003, ngày dự kiến 14/09. Cần duyệt trước khi gửi. | `02-00047.png`, `02-00047-draft.png` |
| ORD-00373 | Đề xuất hoàn 931.000 đ cho giao dịch trùng và đòi lại phí 8.193 đ. | `02-00373.png`, `02-00373-draft.png` |
| ORD-02186 | Chờ khoản 120.990 đ, kiểm tra lại 04/12. Không yêu cầu đòi tiền. | `02-02186.png`, `02-02186-draft.png` |
| ORD-01319 | Đề xuất cấn công nợ 178.000 đ, tránh thu khách lần hai. | `02-01319.png`, `02-01319-draft.png` |

Cả 18 bước hiển thị đều có mã bằng chứng. Trong phần AI hiển thị của bốn ca, không phát hiện thông tin cá nhân, mã shop khác hay lời khẳng định đã gửi.

**Mục 15 · Đạt độc lập.** Phiên `AI_MODE=off` trên dữ liệu riêng hiển thị “Chưa có phân tích AI” và “Nháp (chưa gửi)” cho ORD-00047. Không hiện nháp gợi ý từ AI. Ảnh `15-off.png` nằm cùng tám ảnh trên trong gói nội bộ `QA-10-retest-003adea.zip`.
