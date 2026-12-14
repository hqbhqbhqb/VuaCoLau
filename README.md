# merchant-revenue-assurance-agent
Hack4Biz S1 Round 2 - Topic 2: AI Merchant Revenue Assurance Agent (MVP)

> Khung mục lục (DEV-01). Các mục được hoàn thiện dần: cài đặt/chạy (DEV-17), Testing (Hiếu).

## Mục lục

1. [Giới thiệu](#1-giới-thiệu)
2. [Cài đặt](#2-cài-đặt)
3. [Chuẩn bị dữ liệu](#3-chuẩn-bị-dữ-liệu)
4. [Chạy](#4-chạy)
5. [Cấu hình](#5-cấu-hình)
6. [Cấu trúc repo](#6-cấu-trúc-repo)
7. [Testing](#7-testing)
8. [Giả định và giới hạn](#8-giả-định-và-giới-hạn)
9. [Bản dự thi](#9-bản-dự-thi)

## 1. Giới thiệu

Agent đối soát doanh thu cho merchant nhỏ: mỗi đơn hàng lẽ ra phải nhận bao nhiêu tiền, vào ngày nào;
so với tiền thực về; chỉ ra đơn có vấn đề, ai xử lý và nên làm gì, kèm bằng chứng.

- Mọi số tiền và ngày do code tất định tính (Phụ lục A của đề).
- AI (Claude) chỉ giải thích và soạn đề xuất.
- Con người duyệt; hệ thống **không** tự chuyển tiền hay sửa sổ.

## 2. Cài đặt

Cần Python 3.11+, GNU make, git.

```bash
make install
```

## 3. Chuẩn bị dữ liệu

Bộ dữ liệu là tài liệu mật của cuộc thi, **không** nằm trong repo. Đặt file ZIP chính thức trên máy rồi chạy:

```bash
make setup ZIP="<đường dẫn ZIP chính thức>"
```

Lệnh này:

1. giải nén ZIP vào `data/raw/` (chặn mục có đường dẫn thoát ra ngoài thư mục);
2. kiểm 18 file CSV (14 trong `data/`, 4 trong `reference/`) theo `_manifest.json`: md5 và số dòng
   không tính header — lệch thì dừng và in tên file, giá trị kỳ vọng/thực tế;
3. kiểm `revenue_assurance.sqlite` đủ bảng, số dòng khớp manifest;
4. copy SQLite sang `data/work/` (hoặc `MRA_DATA_DIR`); engine chỉ mở bản này ở chế độ chỉ đọc.

Kết quả đúng in `18/18 file khớp md5 + số dòng`. Đã giải nén rồi thì chạy `make setup` (không `ZIP`)
để kiểm lại. `data/raw/`, `data/work/`, `*.zip`, `*.sqlite` đều nằm trong `.gitignore`.

## 4. Chạy

| Lệnh | Việc |
|---|---|
| `make test` | Toàn bộ pytest (test cần dữ liệu tự skip nếu thiếu) |
| `make test-unit` | `pytest -m "not data and not oracle"` (đúng phần CI chạy) |
| `make oracle` | `pytest -m oracle -q` |
| `python -m mra.cli forecast --check-practice` | Forecast 2.400 đơn → `reports/forecast.csv` (bị ignore), so với tập luyện tập: `practice match: 50/50` |
| `make pipeline` | Chạy 2.400 đơn (< 60 giây): `reports/run_summary.json` (số đơn theo mã chính và nhóm ưu tiên, exposure dương/âm, IN_TRANSIT, UNCLASSIFIED, commit), `reports/order_results.csv` (bị ignore) và bảng `cases`/`actions` trong `data/work/results.sqlite`. Thoát mã 1 nếu còn đơn UNCLASSIFIED |
| `make demo-slice` | In 3 ca demo: ORD-00047, ORD-02186 (MCH-018) và ORD-00373 (MCH-011) |
| `make run` | Mở app Streamlit (`AI_MODE=cache`) |
| `python -m mra.cli ai --cases demo --mode live` | Điều tra bốn ca demo bằng Claude, ghi kết quả đã kiểm tra và cache. Cần key. |
| `python -m mra.cli ai --cases demo --mode cache` | Đọc lại cache bốn ca demo và lưu kết quả vào SQLite. Thoát mã 1 nếu còn ca thiếu kết quả. |
| `make ai-ping` | Thử khóa Claude bằng 1 request rất nhỏ, dưới 0,01 USD (cần khóa, xem mục 5) |
| `make check-cache` | Kiểm `ai_cache/` khớp hash prompt và schema |
| `make export-prompts` | Sinh Prompt Engineering Document |

Lệnh AI cũng nhận `--cases hard` cho các mã khó và `--cases all` cho toàn bộ ca ngoại lệ. CLI
in chi phí ước tính của lượt chạy. Trang chi tiết chỉ đọc cache hoặc kết quả đã lưu và vẫn hiện
bằng chứng cùng đề xuất của hệ thống nếu thiếu phân tích AI.

## 5. Cấu hình

Sao chép `.env.example` thành `.env`. Tham số nghiệp vụ (ngày chốt, ngưỡng duyệt, ân hạn…) nằm trong
`src/mra/config.py`.
Tham số gọi Claude (model, effort, max_tokens, timeout) nằm trong `src/mra/ai/config.py`.

### Khóa Claude API

Chỉ người chạy `AI_MODE=live` (gọi Claude thật, ví dụ để tạo `ai_cache/`) mới cần khóa. App, test,
CI và giám khảo dùng `AI_MODE=cache` hoặc `off`: không gọi mạng, không cần khóa.

1. Đăng nhập theo một trong hai cách:
   - `ant auth login`: đăng nhập Claude Console trên trình duyệt, không phải cất khóa; SDK tự dùng
     tài khoản này. Cài `ant` trên macOS: `brew install anthropics/tap/ant`. Windows chưa có bản
     cài sẵn: dùng WSL, hoặc dùng cách khóa API bên dưới.
   - Khóa API: tạo trên Console, mục API keys, đặt tên theo người dùng để thu hồi riêng được. Mở
     `.env` và điền `ANTHROPIC_API_KEY=<khóa>`, không dấu cách, không ngoặc.
2. Chạy `make ai-ping`. Kết quả đúng in `Xong: khóa dùng được.` cùng chi phí ước tính. Nếu lỗi, lệnh
   in nguyên nhân và việc cần làm.

Giữ khóa an toàn:

- Chỉ để khóa trong `.env` của repo. Không đặt khóa làm biến môi trường chung của máy: công cụ khác
  trên máy có thể dùng khóa và trừ vào credit của nhóm.
- Không dán khóa vào code, chat, issue, PR hay ảnh chụp màn hình. CI và `make test` báo lỗi nếu
  repo có chuỗi giống khóa.
- Lộ khóa thì thu hồi ngay trên Console rồi tạo khóa mới.

## 6. Cấu trúc repo

```
src/mra/        engine (tính tiền, ngày, phân loại, đề xuất, quản trị, AI)
app/            giao diện Streamlit
tests/          pytest; tests/oracle/ là số kỳ vọng do QA chốt
scripts/        setup_data.py
docs/           quyết định, phương pháp, tài liệu QA và nghiệp vụ
```

## 7. Testing

_Hiếu hoàn thiện: 4 tình huống demo, 2 merchant view, ca biên._

## 8. Giả định và giới hạn

_Đang cập nhật._

## 9. Bản dự thi

_Tag và commit hash được ghi ở đây khi chốt bản dự thi._
