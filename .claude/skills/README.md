# Skill thiết kế dùng chung (tạm thời)

Thư mục này để trợ lý AI của cả đội (Claude Code tự đọc `.claude/skills/`) dùng chung cách làm giao diện:

- `frontend-design` (Anthropic, xem LICENSE.txt): hướng dẫn làm giao diện có chủ đích, tránh kiểu "AI-generic".
- `ui-ux-pro-max` (nextlevelbuilder, MIT, xem LICENSE): dữ liệu tra cứu về style, màu, font, UX.

**Stack của đội là Streamlit (ADR-003).** Khi dùng các skill này, áp dụng vào Streamlit (theme trong `.streamlit/config.toml`, `st.markdown` CSS nhẹ), không chuyển sang React.

Thư mục này **sẽ được xóa tự động trước khi gắn tag nộp bài** (10:00 ngày 21/12/2026). Đừng để code của sản phẩm phụ thuộc vào nó.
