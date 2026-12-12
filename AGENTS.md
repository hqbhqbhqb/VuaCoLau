# Ghi chú cho công cụ viết code tự động (Codex và tương tự)

Đọc trước: `README.md`, `docs/HANDOVER.md`, `Makefile`.

## Dự án không dùng Supabase hay database trên cloud

Dữ liệu chỉ nằm trong SQLite trên máy:

- `data/work/revenue_assurance.sqlite`: dữ liệu gốc, chỉ đọc.
- `data/work/results.sqlite`: ca, đề xuất, phiếu duyệt, audit, đồng ý.

Không làm những việc sau:

- tạo thư mục `supabase/` hay chạy `supabase init` (`.gitignore` và CI đã chặn thư mục này);
- thêm gói, khóa hay biến môi trường của Supabase hoặc database cloud khác.

Nếu PR có mục kiểm tra "Supabase Preview": mục này luôn bị bỏ qua, không cần làm gì.

## Dữ liệu cuộc thi là tài liệu mật

- Không commit dữ liệu.
- Không tải dữ liệu lên dịch vụ bên ngoài.
- Không dán dòng dữ liệu vào chỗ khác.
- Không commit `.env`, key, file ZIP, `*.sqlite`, `reports/*.csv`.
