# merchant-revenue-assurance-agent
Hack4Biz S1 Round 2 - Topic 2: AI Merchant Revenue Assurance Agent (MVP)

English: [README.md](README.md)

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

## Bắt đầu nhanh

```bash
git clone https://github.com/hqbhqbhqb/VuaCoLau.git && cd VuaCoLau
make install
make setup ZIP="<đường dẫn tuyệt đối tới ZIP chính thức>"
make pipeline   # 2.400 đơn, UNCLASSIFIED 0
make run        # http://localhost:8501, không cần khóa API
```

Ít thời gian? Đọc 7.2 (bốn tình huống), 7.3 (hai merchant view) và 8 (giới hạn). Video quay trên commit 1045c13; một số màn hình đã đổi sau đó (xem mục 9).

## 1. Giới thiệu

MRA kiểm tra từng đơn hàng của shop nhỏ qua hợp đồng, thanh toán, quyết toán, ngân hàng và sổ sách, rồi cho chủ shop
biết khi nào cần đòi tiền, khi nào cần trả lại tiền cho khách và khi nào chỉ cần chờ.

- Mọi số tiền và ngày do code tất định tính (Phụ lục A của đề).
- AI (Claude) chỉ giải thích bằng chứng, viết câu hỏi cho người duyệt và soạn nháp.
- Con người duyệt; hệ thống **không** tự chuyển tiền hay sửa sổ.

## 2. Cài đặt

Cần:

- Python 3.11 trở lên, GNU make, bash, git.
- Node.js, chỉ cho test logic giao diện JS không bắt buộc (`node --test tests/*.mjs`); app không cần Node.js.
- Đã chạy trên macOS (bash, Python 3.11) và Windows (PowerShell, gọi thẳng lệnh Python trong
  `Makefile`, xem `docs/qa/QA-08.md`). Trên Windows nên dùng WSL có GNU make, hoặc chạy các lệnh Python trong
  `Makefile` bằng PowerShell sau khi đặt `$env:PYTHONUTF8 = '1'` (Git Bash không có sẵn `make`).
- Không cần khóa API: app, test và CI chạy với `AI_MODE=cache` hoặc `off`, không gọi mạng.

```bash
git clone https://github.com/hqbhqbhqb/VuaCoLau.git
cd VuaCoLau
make install
```

`make install` tạo `.venv`, cài gói cùng pytest và ruff. Lệnh dùng `python3.11` nếu có, không thì dùng `python3`. Nếu lệnh
dừng vì `python3` đó cũ hơn 3.11 thì cài Python 3.11, rồi xóa môi trường cũ và chạy lại:

```bash
rm -rf .venv
make install PYTHON_BOOTSTRAP=python3.11
```

`pyproject.toml` chỉ đặt phiên bản tối thiểu. Phiên bản trong môi trường macOS của đội ngày 23/12/2026: pandas 3.1.2, streamlit 1.68.0, pydantic 2.14.4, anthropic 2.22.0, PyYAML 6.0.5, python-dotenv 1.2.4, fastapi 0.168.3, uvicorn 0.58.0, pytest 9.2.0, ruff 0.17.8, httpx 0.29.0. Nếu phiên bản mới hơn gây lỗi thì cài đúng các phiên bản này.

`make help` in danh sách lệnh. Lệnh nào cũng dùng `.venv/bin/python` nếu `.venv` đã có.

## 3. Chuẩn bị dữ liệu

Bộ dữ liệu là tài liệu mật của cuộc thi, **không** nằm trong repo. Đặt file ZIP chính thức trên máy rồi chạy:

```bash
make setup ZIP="<đường dẫn tuyệt đối tới ZIP chính thức, không dùng ~>"
```

Lệnh này:

1. giải nén ZIP vào `data/raw/` (chặn mục có đường dẫn thoát ra ngoài thư mục);
2. kiểm 18 file CSV (14 trong `data/`, 4 trong `reference/`) theo `_manifest.json`: md5 và số dòng
   không tính header — lệch thì dừng và in tên file, giá trị kỳ vọng/thực tế;
3. kiểm `revenue_assurance.sqlite` đủ bảng, số dòng khớp manifest;
4. copy SQLite sang `data/work/` (hoặc `MRA_DATA_DIR`); engine chỉ mở bản này ở chế độ chỉ đọc.

Kết quả đúng in `18/18 file khớp md5 + số dòng` và `SQLite: 18/18 bảng khớp số dòng`. Đã giải nén rồi
thì chạy `make setup` (không `ZIP`) để kiểm lại. `data/raw/`, `data/work/`, `*.zip`, `*.sqlite` đều nằm
trong `.gitignore`. Tập luyện tập 50 đơn (`practice_set/`) nằm trong `data/raw/`; test so 50/50 tự bỏ
qua nếu thiếu.

## 4. Chạy

Các lệnh dưới đây giả định đã có môi trường ảo `.venv` do `make install` tạo. Mọi lệnh `python …` và `pytest …` trong README
này dùng Python của môi trường đó: chạy `source .venv/bin/activate` trước, hoặc gọi `.venv/bin/python -m mra.cli …` và
`.venv/bin/python -m pytest …`. Các lệnh `make` tự tìm `.venv`.

| Lệnh | Việc |
|---|---|
| `make test` | Toàn bộ pytest (test cần dữ liệu tự skip nếu thiếu) |
| `make test-unit` | `pytest -m "not data and not oracle"` (đúng phần CI chạy) |
| `make oracle` | `pytest -m oracle -q` |
| `make lint` | `ruff check` cho `src`, `tests`, `app`, `scripts`, `tools` |
| `python -m mra.cli forecast --check-practice` | Forecast 2.400 đơn → `reports/forecast.csv` (bị ignore), so với tập luyện tập: `practice match: 50/50` |
| `make pipeline` | Chạy 2.400 đơn (< 1 giây): `reports/run_summary.json` (số đơn theo mã chính và nhóm ưu tiên, exposure dương/âm, IN_TRANSIT, UNCLASSIFIED, commit), `reports/order_results.csv` (bị ignore) và bảng `cases`/`actions` trong `data/work/results.sqlite`. Thoát mã 1 nếu còn đơn UNCLASSIFIED |
| `python -m mra.cli case <ORD> --merchant <MCH>` | In một ca: mã chính, exposure, owner, forecast, bằng chứng, đề xuất + nháp |
| `make demo-slice` | In 3 ca demo: ORD-00047, ORD-02186 (MCH-018) và ORD-00373 (MCH-011) |
| `make run` | Mở app Streamlit (`AI_MODE=cache`). Không dùng AI: `AI_MODE=off make run` |
| `python -m mra.cli ai --cases demo --mode live` | Điều tra bốn ca demo bằng Claude, ghi kết quả đã kiểm tra và cache. Cần key. |
| `python -m mra.cli ai --cases demo --mode cache` | Đọc lại cache bốn ca demo và lưu kết quả vào SQLite. Thoát mã 1 nếu còn ca thiếu kết quả. |
| `python -m mra.cli ai-summary --mode live` | AI tóm tắt cho chủ shop 3 cửa hàng demo (MCH-018, MCH-011, MCH-005), chỉ lưu bản qua kiểm S1–S6. Cần key |
| `make api` | Server FastAPI ở `http://127.0.0.1:8000/docs` (chỉ đọc + duyệt, xem `docs/API.md` §6) |
| `make ai-ping` | Thử khóa Claude bằng 1 request rất nhỏ, dưới 0,01 USD (cần khóa, xem mục 5) |
| `make check-cache` | Kiểm `ai_cache/` khớp hash prompt và schema |
| `make export-prompts` | Sinh `docs/PROMPT_ENGINEERING.md` từ code (prompt, SHA256, model, schema, guardrail, che PII, commit). Lệnh ghi đè các ghi chú viết tay trong file đó; muốn giữ thì dùng `python tools/export_prompt_doc.py --out <file mới>` |

Lệnh AI cũng nhận `--cases hard` cho các mã khó và `--cases all` cho toàn bộ ca ngoại lệ. CLI
in chi phí ước tính của lượt chạy. Trang chi tiết chỉ đọc cache hoặc kết quả đã lưu và vẫn hiện
bằng chứng cùng đề xuất của hệ thống nếu thiếu phân tích AI.

**App (`make run`).** Lần đầu chạy Streamlit, bấm Enter ở dòng hỏi `Email:`. Mở `http://localhost:8501`, chọn vai trò và merchant (phiên bị khóa vào merchant
đó). Các trang: 1 Tổng quan (4 ô tiền, KPI, AI tóm tắt, thẻ Tín hiệu cho ngân hàng), 2 Ngoại lệ (hàng đợi), 3 Chi tiết ca (đường đi của tiền,
bằng chứng, phân tích AI, ticket vận hành, hạn khiếu nại tranh chấp thẻ, duyệt, audit), 4 Kênh thanh toán (KPI theo kênh, gợi ý kênh, phương án VPBank),
5 Phê duyệt (đề xuất chờ duyệt, ca đang theo dõi đến khi đóng), 6 Nhật ký hoạt động (audit, lọc theo ca/người/việc), 7 Quyền chia sẻ
(chủ shop ghi/thu hồi đồng ý; nút chia sẻ khóa khi chưa đồng ý).
Phần "Báo cáo" bên trong Tổng quan cho thấy tỷ lệ khớp, thời gian tiền về, tuổi nợ, khấu trừ và số ca chưa xử lý của shop.

**Demo lại từ đầu:** xóa `data/work/results.sqlite` rồi chạy `make pipeline` (mất mọi phiếu duyệt,
audit và đồng ý). `make pipeline` ghi đè `reports/run_summary.json`; nếu chỉ đổi `generated_at`,
`commit`, thời gian chạy thì `git checkout reports/run_summary.json`.

Giao diện lập trình: [`docs/API.md`](docs/API.md). Sơ đồ tuần tự:
[1. Chạy đối soát](docs/diagrams/sequence_1_run.mmd),
[2. Điều tra một ca](docs/diagrams/sequence_2_investigate.mmd),
[3. Tạo cache AI](docs/diagrams/sequence_3_cache_build.mmd),
[4. Duyệt và theo dõi](docs/diagrams/sequence_4_approve.mmd),
[5. Nhật ký audit và đồng ý](docs/diagrams/sequence_5_audit_consent.mmd).
Luồng nghiệp vụ: [`docs/diagrams/business_flow.mmd`](docs/diagrams/business_flow.mmd) (As-Is / To-Be).

## 5. Cấu hình

Sao chép `.env.example` thành `.env`. Biến môi trường đã đặt sẵn (ví dụ `AI_MODE=off` của `make test`)
luôn thắng `.env`.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `AI_MODE` | `cache` | `cache`: chỉ đọc `ai_cache/`, không gọi mạng. `off`: không AI (test, CI). `live`: CLI gọi Claude, cần khóa; app chỉ hiện ca đã chạy live. Demo dùng `cache` |
| `MRA_DATA_DIR` | `data/work` | Thư mục chứa `revenue_assurance.sqlite` (chỉ đọc) và `results.sqlite` (kết quả, duyệt, audit, đồng ý) |
| `ANTHROPIC_API_KEY` | trống | Chỉ cần cho `AI_MODE=live` và `make ai-ping` |

| File | Nội dung |
|---|---|
| `src/mra/config.py` | Tham số nghiệp vụ: ngày chốt 02/12/2026, ngày nghỉ 02/09, ân hạn 1 ngày làm việc, SLA COD 7 ngày, ngưỡng duyệt 1.000.000 đ, hạn phản hồi chargeback 7 ngày (giả định), thứ tự mã. Giải thích và nguồn: `docs/METHOD.md` §2 |
| `src/mra/ai/config.py` | Tham số gọi Claude: model, effort, max_tokens, timeout, số lần thử lại, giá ước tính |
| `config/users.yaml` | Người duyệt mô phỏng (tên chung chung): đội vận hành phụ trách ca làm người duyệt 1; chủ shop, kế toán trưởng, kế toán dịch vụ làm người duyệt 2 |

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
src/mra/
  config.py            tham số nghiệp vụ (ngày chốt, ngưỡng, ân hạn, thứ tự mã)
  loader.py            đọc SQLite chỉ đọc, ép kiểu tiền/ngày
  calendar.py          ngày làm việc, giờ chốt, ân hạn
  contracts.py         hợp đồng theo ngày hiệu lực, chọn tuyến thẻ
  linking.py           nối đơn ↔ payment ↔ settlement ↔ sao kê; phân loại sao kê
  forecast.py          net hợp đồng + ngày payout (Phụ lục A)
  evaluate/            rules_payment, rules_fees_books, rules_bank_cash_mkt, rules_cod; classifier
  recommend/actions.py đề xuất, người nhận, bút toán, số người duyệt
  analyze.py           KPI theo merchant và kênh; tín hiệu cho ngân hàng
  followup.py          theo dõi ca sau duyệt, hạn khiếu nại tranh chấp thẻ
  governance/          approvals (1/2 người, maker ≠ checker), audit, consent, masking (che PII)
  ai/                  evidence (gói bằng chứng, lượt 2), client, cache, guardrails G1–G9, investigator,
                       owner_summary (tóm tắt cho chủ shop, kiểm S1–S6), prompts/, schemas, config, ping
  store.py             results.sqlite: cases, actions, approvals, audit_events, consents, ai_runs
  pipeline.py, cli.py  chạy 2.400 đơn, dòng lệnh
  api.py               facade duy nhất cho UI và test (luôn nhận merchant_id)
  server.py            FastAPI bọc api.py; schema ở docs/openapi.json
app/                   Streamlit: Home.py, session.py (khóa merchant), pages/1–7
config/users.yaml      người duyệt mô phỏng
tests/                 pytest; tests/oracle/ là số kỳ vọng do QA tính độc lập
scripts/               setup_data.py, qa_signals.py/.sql (đếm SQL độc lập), qa08_compare.py, ai_eval.py
ai_cache/              kết quả AI đã qua guardrail (35 ca + owner_summary/ 3 shop), kiểm bằng make check-cache
tools/                 export_prompt_doc.py
reports/               run_summary.json (có commit); *.csv bị ignore
docs/                  API.md, PROMPT_ENGINEERING.md (prompt từ code + ghi chú), AI_DESIGN.md, METHOD.md,
                       DECISIONS.md, SCOPE_FREEZE.md, HANDOVER.md, diagrams/, qa/, business/, ux/
  en/                  bản tiếng Anh: API.md, BRD.md, USE_CASES.md, PROMPT_ENGINEERING.md, video_script.md,
                       financial_model.xlsx, diagrams/, ux/
```

## 7. Testing

### 7.1 Cách chạy và kết quả đo

Đo ngày 22/12/2026 trên code dự thi, macOS, Python 3.11, đủ dữ liệu (`data/raw/` + `data/work/`), `AI_MODE=off`.
Lần chạy đủ trước đó từ clone sạch tại tag `v1.0.0-rc1` (`85583fb`, 19/12/2026) mất 290 giây từ clone đến hết
bảng (biên bản: [`docs/qa/QA-11.md`](docs/qa/QA-11.md)).

Code đổi từ `v1.0.0-rc1`:

- **Luật:** đơn đã có khoản hoàn thì không đề xuất hoàn lần nữa; ca được gắn cờ cần người xem lại và phần đã hoàn
  xong được trừ khỏi exposure. Khách trả làm nhiều lần mà tổng chưa vượt số phải trả thì không bị coi là thu trùng.
  Báo có khác net settlement thì đơn để UNCLASSIFIED kèm lý do cho người xem, không tính là đã khớp. Trên bộ dữ liệu được cấp, mã, số tiền
  và đề xuất của cả 2.400 đơn không đổi; chỉ nháp của ORD-01090 có thêm một câu (khoản hoàn lớn hơn số khách trả
  100.000 đ, cần đối chiếu với sàn).
- **Guardrail AI:** G2 kiểm cả mã bản ghi viết trong câu chữ, không chỉ ID trích dẫn. G3 kiểm cả số tiền trong phần giải
  thích, không chỉ trong nháp, chỉ nhận các trường đúng là tiền (không nhận số người duyệt, số ngày hay tỷ lệ), và chặn
  số viết tắt như "5 triệu". G4 bắt thêm cách nói như đã làm xong, ví dụ "vừa hoàn" và "Hoàn tiền thành công";
  G4 cũng có thể chặn nhầm câu mô tả đúng một khoản hoàn tiền có trong hồ sơ. G9 chặn
  thêm lời đòi hoặc hoàn tiền khi tiền còn đang về, ví dụ "Hãy đòi tiền ngay". Các kiểm này tìm theo mẫu chữ nên không bắt
  được mọi cách nói; giới hạn đã biết nằm ở [`docs/PROMPT_ENGINEERING.md`](docs/PROMPT_ENGINEERING.md) mục 7.
- **AI tóm tắt cho chủ shop:** prompt phiên bản 3 tách hai số: số tiền đề xuất hoàn cho khách, và tiền của khách
  shop đang giữ sau phí (nhỏ hơn khi có phí). S1 chặn thêm số viết tắt và số đơn bị viết thành số tiền; kiểm S6 mới không cho nêu số người duyệt. Đã tạo
  lại 3 bản tóm tắt trong cache.
- **Duyệt:** từ chối một đề xuất phụ không còn làm ca rời khỏi danh sách theo dõi; tên người mua, số điện thoại và
  email trong ghi chú duyệt được che trước khi lưu; hai phương án của ca thanh toán một phần không thể cùng được
  duyệt; quyết định dựa trên đề xuất đã thay đổi thì bị từ chối.
- **App:** giao diện tối mới, trang chào ngắn hơn, ẩn menu trang mặc định của Streamlit. Trang Chi tiết ca và trang Phê duyệt
  có bố cục mới. Trang Chi tiết ca gọi tên vấn đề bằng tiếng Việt dễ hiểu; mã lỗi nằm ở mục Bằng chứng. Mỗi lần chỉ mở một
  đề xuất, mỗi đề xuất ghi số người duyệt của nó, và phiếu chỉ được lưu sau khi xác nhận trong hộp thoại. Trên màn hình
  rộng tối đa 620 px, menu trượt ra khi bấm nút menu.
- **Khác:** bỏ ghi chú nội bộ khỏi chữ của thẻ MerchantQR ở trang Kênh thanh toán, số phiên bản là 1.0.0, và bỏ khỏi
  repo bộ skill thiết kế AI dùng chung khi phát triển.

| Lệnh | Kết quả |
|---|---|
| `make test` | `602 passed` (khoảng 2–3 phút) |
| `make oracle` | `109 passed, 493 deselected` |
| `make test-unit` | `309 passed, 293 deselected` (phần CI chạy, không cần dữ liệu) |
| `node --test tests/*.mjs` | `pass 19, fail 0` (logic giao diện JS) |
| `make lint` | `All checks passed!` |
| `make check-cache` | `Kiểm tra 38 file cache, lỗi 0.` (35 ca + 3 bản tóm tắt chủ shop) |
| `python -m mra.cli forecast --check-practice` | `practice match: 50/50` |
| `make pipeline` | `Chạy 2400 đơn (all) · 2392 ca · UNCLASSIFIED 0 · cần xem lại 4 ca`; exposure `+62.569.719 đ / -17.436.254 đ`; IN_TRANSIT `220 đơn, 126.448.053 đ`; 469 đề xuất; dưới 1 giây (macOS; QA-10 đo 2,7–4,7 giây trên Windows) |
| `python scripts/qa_signals.py --check` | `OK: 25 queries` (25 truy vấn SQL độc lập khớp `tests/oracle/signal_counts.yaml`) |
| `python scripts/qa08_compare.py --report <run_summary.json>` | `SQL vs pipeline: 14/14`, `Edge orders: 31/31` |

Máy chưa có dữ liệu: test cần dữ liệu tự skip, `make test-unit` vẫn chạy được.

Biên bản kiểm thử trong repo: [`docs/qa/QA-10.md`](docs/qa/QA-10.md) (bấm tay 16 mục trên Windows),
[`docs/qa/QA-11.md`](docs/qa/QA-11.md) (hồi quy trên rc1), [`docs/qa/DEV-20.md`](docs/qa/DEV-20.md)
(rà code: không hardcode, cô lập merchant, che PII, không thực thi), [`docs/qa/QA-08.md`](docs/qa/QA-08.md)
(kiểm thử tích hợp) và [`docs/qa/QA-09.md`](docs/qa/QA-09.md) (kiểm lại lỗi QA-08, cô lập merchant, che PII).

### 7.2 Bốn tình huống demo

Số kỳ vọng do QA tính tay độc lập (`tests/oracle/demo_cases.yaml`, `tests/oracle/team_case.yaml`),
không lấy từ code. Ngày chốt: hết ngày 02/12/2026. Chạy lại cả bốn:

```bash
make demo-slice
.venv/bin/python -m mra.cli case ORD-01319 --merchant MCH-005
AI_MODE=off .venv/bin/python -m pytest tests/test_demo_cases.py tests/test_isolation.py -v
```

Kết quả: 3 ca `test_demo_case[...]` và 5 test cô lập (gồm `test_team_transfer`) đều `PASSED`.

#### Tình huống 1 · ORD-00047 (MCH-018) · Tiền có rủi ro: J&T giữ COD

- **Record dùng:** ORD-00047 (WEB, đặt 02/09/2026, giao 03/09, khách trả 436.000 đ); PAY-000045 (COD,
  `collected_by_carrier`); SHP-000003 (J&T, COD 436.000 đ, phí hãng 17.540 đ, hạn nộp 14/09,
  `pending`, chưa có `remitted_at`); CTR-0211; JNL-00047 (AR mở 418.460 đ). Không có settlement, không
  có báo có ngân hàng.
- **Kết luận:** COD_NOT_REMITTED, P2, `at_risk`, exposure **+418.460 đ**, owner `carrier_ops`, quá hạn
  78 ngày. Đề xuất: đòi J&T Express **418.460 đ**, **1 người duyệt** (đội vận chuyển), không đổi sổ.
- **Vì sao đúng:** 02/09 là ngày nghỉ → ngày gốc 03/09; COD cộng 7 ngày làm việc → payout 14/09 (khớp
  hạn nộp của hãng); hết ân hạn 15/09 < 02/12 → quá hạn. Phí = 436.000 × 150 bps + 11.000 = 17.540;
  net = 418.460 đ. Đề claim COD theo net sau phí hãng. Số tiền ≤ 1.000.000 đ và không đổi sổ → 1 người.
- **Lệnh chạy lại:** `.venv/bin/python -m mra.cli case ORD-00047 --merchant MCH-018`;
  `pytest "tests/test_demo_cases.py::test_demo_case[ORD-00047]"`.

#### Tình huống 2 · ORD-00373 (MCH-011) · Tiền của khách: trừ 2 lần

- **Record dùng:** PAY-000368/TXN-000362 và PAY-000369/TXN-000363 (VNPAY QR, cùng 931.000 đ, hoàn tất
  14/09 lúc 11:12:56 và 11:15:56, phí 8.193 đ mỗi lần); STL-00203 (15/09, gồm cả hai giao dịch) =
  BNK-000512 (1.845.614 đ); JNL-00373 (sổ chỉ ghi một lần thu); CTR-0121.
- **Kết luận:** DUPLICATE_CAPTURE, **P1** (tiền của khách, đứng đầu hàng đợi MCH-011), `excess`,
  exposure **−922.807 đ**, owner `payment_ops`. Ba đề xuất:
  - A1 hoàn **931.000 đ** cho khách theo TXN-000363 (lần thu sau), 1 người duyệt;
  - A2 bút toán Nợ 112 922.807 + Nợ 138 8.193 / Có 3387 931.000, **2 người duyệt** (đổi sổ);
  - A3 đòi VNPAY hoàn phí 8.193 đ, 1 người duyệt.
- **Vì sao đúng:** phí = (931.000 × 88 + 5.000) // 10.000 = 8.193; net = 922.807. Đã nhận
  1.845.614 = 2 × 922.807 → shop giữ thừa một lần thu. Chọn lần **sau** theo `completed_at`, không theo
  thứ tự dòng. Hoàn về đúng nguồn khách đã trả. Bút toán đổi sổ nên cần người duyệt thứ hai khác người 1
  (ví dụ "Ops thanh toán 1" rồi "Kế toán trưởng MCH-011").
- **Lệnh chạy lại:** `.venv/bin/python -m mra.cli case ORD-00373 --merchant MCH-011`;
  `pytest "tests/test_demo_cases.py::test_demo_case[ORD-00373]" tests/test_rules_payment.py -k 00373`.

#### Tình huống 3 · ORD-02186 (MCH-018) · Không mất, không đòi: COD đang về

- **Record dùng:** ORD-02186 (WEB, đặt thứ Bảy 21/11/2026 18:58, giao 22/11, 134.000 đ); PAY-002183
  (GHTK, COD); SHP-000136 (COD 134.000 đ, phí 13.010 đ, hạn nộp 02/12, `pending`); CTR-0210; JNL-02186
  (AR mở 120.990 đ — bình thường vì chưa tới hạn).
- **Kết luận:** **IN_TRANSIT**, P5, không phải ngoại lệ, exposure **0**, **không có đề xuất**. Hiện
  "đang về 120.990 đ", **kiểm lại 04/12/2026**. Không hiện chữ "mất", "thất thoát".
- **Vì sao đúng:** thứ Bảy → ngày gốc thứ Hai 23/11; cộng 7 ngày làm việc → payout 02/12; hết ân hạn
  03/12. Ngày chốt 02/12 ≤ 03/12 → chưa quá hạn, nên là tiền đang về chứ không phải thất thoát. Ngày kiểm
  lại là ngày làm việc sau hạn ân hạn. Nếu khi đó vẫn chưa có tiền, engine mới mở COD_NOT_REMITTED cho
  đội vận chuyển. AI cũng bị guardrail G9 chặn mọi đề xuất đòi tiền cho ca này.
- **Lệnh chạy lại:** `.venv/bin/python -m mra.cli case ORD-02186 --merchant MCH-018`;
  `pytest "tests/test_demo_cases.py::test_demo_case[ORD-02186]"`.

#### Tình huống 4 (đội chọn) · ORD-01319 (MCH-005, hộ kinh doanh) · Chuyển khoản không nội dung

- **Record dùng:** ORD-01319 (POS, 19/10/2026, 191.000 − 13.000 = 178.000 đ, `pending_transfer`);
  PAY-001320 (chuyển khoản, `pending`, 178.000 đ); BNK-000234 (19/10, +178.000 đ, không mã đối soát,
  không ghi tên người chuyển); JNL-01319 (Nợ 131 / Có 511 178.000; AR mở 178.000; chưa ghi 112);
  CTR-0053. Bẫy bị loại: BNK-000212 (cùng shop, sai ngày và số tiền), BNK-001855 (thuộc **MCH-037**).
- **Kết luận:** TRANSFER_UNMATCHED, P3, `unapplied`, exposure **0**, owner `bank_recon`. Đề xuất:
  bút toán ghi nhận báo có và cấn công nợ **Nợ 112 / Có 131 178.000 đ**, **2 người duyệt** (đổi sổ):
  người 1 đội đối soát ngân hàng, người 2 chủ hộ hoặc kế toán dịch vụ. **Không** yêu cầu khách trả lần nữa.
- **Vì sao đúng:** chưa có lần thu thành công → forecast để trống (đúng tập luyện tập). Ứng viên = báo
  có **cùng merchant**, đúng số khách phải trả, ngày trong cửa sổ [19/10; +3 ngày làm việc] → chỉ
  BNK-000234. Không dùng nội dung mô tả, mã hay thứ tự dòng. BNK-001855 của shop khác không bao giờ
  được xét, kể cả khi tên người chuyển trùng tên người mua — test kiểm cả gói bằng chứng AI không chứa nó.
- **Lệnh chạy lại:** `.venv/bin/python -m mra.cli case ORD-01319 --merchant MCH-005`;
  `pytest tests/test_isolation.py -v`.

### 7.3 Hai merchant view

Trang 1 Tổng quan và 4 Kênh thanh toán của app; số lấy từ `api.merchant_overview` và `api.merchant_kpis` tại
02/12/2026. Chạy lại: `make run`, chọn merchant; hoặc `pytest tests/test_merchant_overview.py -v`.

| Chỉ số | MCH-018 | MCH-011 |
|---|---|---|
| Loại hình trong bộ dữ liệu (ví dụ về hộ kinh doanh là MCH-005, tình huống 4) | công ty, quy mô nhỏ | công ty, quy mô vừa |
| Kênh (số đơn) | POS 27, WEB 32 | SHOPEE 11, TIKTOK 20, WEB 28 |
| Đơn / khớp đầu-cuối (NONE) | 59 / 45 | 59 / 46 |
| Tỷ lệ khớp (đơn có ngày payout không muộn hơn ngày chốt) | 80,36% (45/56) | 83,64% (46/55) |
| Đang về (IN_TRANSIT) | 6 ca, 1.511.869 đ | 5 ca, 3.614.346 đ |
| Có rủi ro (P2, exposure dương) | 7 ca, 1.853.890 đ | 3 ca, 1.838.585 đ |
| Tiền của khách (P1) | 0 | 2 ca, 1.720.047 đ |
| Sổ cần sửa (P4) | 1 ca | 3 ca |
| Phí hiệu dụng / khấu trừ | 1,94% / 1,94% | 7,12% / 7,68% |
| 3 việc đầu hàng đợi | ORD-00710 COD 743.510 đ; ORD-00047 COD 418.460 đ; ORD-01213 SETTLEMENT_LATE 335.920 đ | ORD-00373 thu trùng −922.807 đ; ORD-00700 hủy chưa hoàn −797.240 đ; ORD-00985 COD 1.723.585 đ |

Cách đọc các số này:

- **Tỷ lệ khớp.** Cách tính này chặt: đơn đã qua ngày payout nhưng còn trong một ngày làm việc ân hạn vẫn tính là chưa khớp. Đơn như vậy không phải ngoại lệ và không phải mất tiền. MCH-018 có 5 đơn như vậy (3 POS, 2 WEB), MCH-011 có 2 đơn. Không tính các đơn này thì tỷ lệ là 88,24% (45/51) với MCH-018 và 86,79% (46/53) với MCH-011. Khi đó POS của MCH-018 đạt 100% (23/23); vì vậy kênh này hiện 88,46% dù có 0 ngoại lệ.
- **Phí cổng thanh toán.** Thẻ gợi ý về cổng thanh toán chỉ tính phí của thẻ, ví điện tử và QR qua cổng: 1,73% với MCH-018 (61.405 đ trên 3.559.000 đ) và 1,50% với MCH-011 (152.531 đ trên 10.175.000 đ). Bảng kênh ghi một số khác là phí hiệu dụng của cả kênh WEB (2,56% và 1,19%), gồm cả phí hãng vận chuyển thu hộ COD và các đơn VietQR, chuyển khoản không mất phí. Hãy so hai mức này với EcomPay: thẻ ghi nợ nội địa 0,7% cộng 1.500 đ mỗi giao dịch; thẻ quốc tế phát hành tại Việt Nam 1,4%–2,2% cộng 2.500–3.000 đ mỗi giao dịch và 700.000 đ mỗi tháng (chưa gồm VAT). Thẻ gợi ý trong app ghi đủ các khoản này. Tính riêng các khoản thẻ đã quyết toán, shop trả 2,15% (MCH-018, 8 khoản) và 2,20% (MCH-011, 3 khoản). Nếu tất cả đều là thẻ ghi nợ nội địa thì EcomPay tốn khoảng 1,28% và 0,93%, nên có thể rẻ hơn với thẻ nội địa. Đội vẫn khuyên tạm giữ cổng hiện tại: mỗi shop mới có một lỗi cổng, và riêng phí duy trì 700.000 đ mỗi tháng cho thẻ quốc tế đã cao hơn toàn bộ phí cổng của từng shop trong dữ liệu.
- **QR trả trước.** Cả hai shop đã nhận một phần thanh toán trên web bằng VietQR (MCH-018: 3/32 đơn, MCH-011: 8/28 đơn). "Thêm QR trả trước" nghĩa là mời khách đang chọn COD dùng QR trước tiên. Trong dữ liệu quyết toán hiện nay của hai shop, VietQR và chuyển khoản không mất phí, còn VietQR Pay có phí niêm yết 0,3%. Thay đổi này có lợi khi QR thay cho COD (phí hãng vận chuyển bằng 8,92% doanh số COD đã quyết toán ở MCH-018, 2,55% ở MCH-011) hoặc khi bớt được việc khớp tay, không có lợi khi thay một khoản chuyển khoản miễn phí vốn đã khớp.

Xem thêm trong app:

| Nội dung | Số liệu | Xem ở đâu |
|---|---|---|
| P3 Tiền chưa xác định (cả 40 shop; MCH-018 và MCH-011 không có, MCH-005 có 2 ca) | 33 ca, 41 đơn, +7.419.000 đ | bộ lọc P3 "Chưa xác định" ở hàng đợi; không ô nào ở Tổng quan tính nhóm này |
| Tỷ lệ khớp, thời gian tiền về (phần Báo cáo) | MCH-018 80,36% (45/56), trung vị 2 ngày làm việc; MCH-011 83,64% (46/55), trung vị 2 ngày làm việc | Tổng quan → "Báo cáo" |
| Ca chưa xử lý (MCH-018 / MCH-011) | 8 / 8 | cùng phần Báo cáo |

Điểm đáng chú ý:

- **MCH-018:** rủi ro dồn ở kênh WEB (8/8 ca ngoại lệ, 1.853.890 đ; hai ca COD quá hạn đứng đầu
  hàng đợi). POS khớp 88,46%, phí hiệu dụng 0,77% so với 2,56% của WEB.
- **MCH-011:** hai ca tiền của khách đứng đầu dù số tiền nhỏ hơn ca COD 1.723.585 đ — đúng nguyên tắc
  "tiền của khách trước". Phí hiệu dụng ở sàn cao (SHOPEE 9,97%, TIKTOK 11,99%) so với WEB 1,19%;
  1 dòng phạt payout 15.000 đ (ORD-00655).
- **Gợi ý kênh + phương án VPBank:** trang 4 Kênh thanh toán tính và xếp hạng từ số liệu của chính cửa hàng
  (`api.channel_recommendations`). Chạy lại: `pytest tests/test_channels.py -q`.
  - **MCH-018, bốn gợi ý:** #1 WEB, thêm QR trả trước (10/32 đơn là COD, 2 ca chưa nộp tiền) → VPBank MerchantQR;
    #2 WEB, giữ cổng thanh toán (1 ca báo thành công nhưng không có tiền, phí qua cổng 1,73%), so với VPBank EcomPay;
    #3 WEB, thêm QR theo từng đơn (2 đơn chuyển khoản tay) → VPBank MerchantQR; #4 POS, giữ (27 đơn, phí hiệu dụng
    0,77%, chưa có lỗi cổng, COD trễ hay chuyển khoản tay), so với VPBank SoftPOS.
  - **MCH-011, năm gợi ý:** #1 WEB, thêm QR trả trước (5/28 đơn là COD, 1 ca chưa nộp tiền) → VPBank MerchantQR; #2 WEB,
    giữ cổng thanh toán (1 ca trừ tiền hai lần, phí qua cổng 1,50%), so với VPBank EcomPay; #3 Shopee, giữ (11 đơn, phí
    hiệu dụng 9,97%, 1 lần phạt); #4 TikTok Shop, giữ (20 đơn, phí hiệu dụng 11,99%), cả hai so với
    VPBank MerchantQR cho khách quen đặt ngoài sàn; #5 WEB, thêm QR theo từng đơn
    (1 đơn chuyển khoản tay) → VPBank MerchantQR.
  - **Khi nào phương án VPBank tốt hơn** (ghi trên từng thẻ): QR trả trước khi khách chịu trả trước; EcomPay chỉ khi lỗi
    cổng lặp lại và tổng phí, gồm cả phí duy trì, không cao hơn phí qua cổng shop đang trả; QR theo từng đơn chỉ khi VPBank cấp được QR động
    theo đơn hoặc tài khoản định danh cho shop.
- **Các kênh đội khuyên giữ và dịch vụ VPBank gần nhất (Đề §6.3).** Trong app, mọi kênh của cả 40 shop đều có gợi ý kèm so sánh với VPBank (151 gợi ý, không gợi ý nào thiếu). Với kênh nên giữ, app hiện phần so sánh ngắn và điều kiện; bảng này ghi đủ số liệu:

| Shop, kênh | Lựa chọn của đội | Dịch vụ VPBank gần nhất | So sánh | Khi nào VPBank là lựa chọn tốt hơn |
|---|---|---|---|---|
| MCH-011, Shopee (11 đơn) và TikTok Shop (20 đơn) | Giữ | MerchantQR (VietQR Pay) cho đơn shop nhận trên website riêng | Phí niêm yết 0,3% chưa gồm VAT, tiền về gần như theo thời gian thực, so với phí hiệu dụng 9,97% (Shopee) và 11,99% (TikTok Shop) trong dữ liệu mô phỏng. Hai mức phí này không so ngang nhau được: phí sàn còn trả cho lượt xem và nguồn khách mua, và MerchantQR không thu được tiền của đơn đặt trên sàn | Khách quen đặt hàng trên website riêng của shop và trả tiền trước |
| MCH-018, POS (27 đơn) | Giữ: 0 ngoại lệ, phí hiệu dụng 0,77% (24.385 đ trên 3.169.000 đ đã quyết toán, trong đó 1.141.000 đ là VietQR không mất phí; tính riêng thẻ, ví điện tử và QR qua cổng là 1,20%; không gồm đơn tiền mặt) | SoftPOS, hoặc POS/SmartPOS | Thẻ ghi nợ nội địa 0,7%, thẻ quốc tế phát hành tại Việt Nam 1,2%–2,2%, cộng phí duy trì hoặc thuê máy: SoftPOS 50.000 đ/tháng (miễn khi doanh số từ 100 triệu đồng/tháng), POS 3G 160.000 đ hoặc SmartPOS 200.000 đ/tháng (cả hai miễn khi doanh số từ 60 triệu đồng/tháng). Với doanh số hiện tại, chỉ một tháng phí này đã cao hơn toàn bộ phí POS trong dữ liệu | Doanh số thẻ đạt mức được miễn phí, hoặc nhà cung cấp hiện tại bắt đầu trả tiền trễ hay để xảy ra lỗi |

  Phí VPBank: biểu phí VPBank công bố ngày 24/07/2026, hiệu lực từ 01/08/2026, chưa gồm VAT. Tốc độ tiền về của MerchantQR: theo báo chí, 04/09/2026. Thời gian tiền về: POS của MCH-018 hiện có trung vị 1,5 ngày làm việc; T+1 ngày làm việc với POS và SoftPOS của VPBank là giả định của đội, vì không trang VPBank nào nêu. Nguồn: BRD Phụ lục A, S1 và S3.

### 7.4 Ca biên

28 ca biên (31 đơn) do QA chốt trong `tests/oracle/edge_cases.yaml`. Tất cả khớp engine (`Edge orders:
31/31`). E17, E21, E22 và E24 được đánh dấu `tentative` (tạm): BA của đội đã xác nhận các quy tắc này ngày 19/12/2026,
BTC chưa xác nhận (câu hỏi mở Q04 và Q11 trong `docs/business/qa_questions.md`, tài liệu nội bộ).

Chạy lại bằng các lệnh dưới đây. Tùy chọn `--report /tmp/run_summary.json` giữ nguyên file `reports/run_summary.json` đã
commit.

```bash
.venv/bin/python scripts/qa_signals.py --check
AI_MODE=off .venv/bin/python -m mra.cli run --all --report /tmp/run_summary.json
AI_MODE=off .venv/bin/python scripts/qa08_compare.py --report /tmp/run_summary.json
AI_MODE=off .venv/bin/python -m pytest tests/test_rules_payment.py tests/test_rules_fees_books.py \
  tests/test_rules_bank_cash_mkt.py tests/test_forecast.py tests/test_pipeline.py -q
```

| ID | Quy tắc | Đơn | Kỳ vọng (mã, exposure, người duyệt) | Test |
|---|---|---|---|---|
| E01 | Ngày nghỉ 02/09, khấu trừ GrabFood | ORD-00029 | NONE, 0 | test_forecast, test_rules_payment |
| E02 | Ân hạn qua cuối tuần, hoàn tiền chưa đảo sổ | ORD-00031 | REFUND_NOT_SYNCED, 0, 2 người | test_rules_fees_books |
| E03 | SLA 3 ngày làm việc TikTok | ORD-00032 | NONE, 0 | test_rules_payment |
| E04 | SLA 1 ngày làm việc VNPAY | ORD-00033 | NONE, 0 | test_rules_payment |
| E05 | Hoàn tất sau giờ chốt | ORD-00207 | SETTLEMENT_LATE, +237.360, 1 người | test_rules_payment |
| E06 | Đặt trước giờ chốt, hoàn tất sau giờ chốt | ORD-00782 | NONE, 0 | test_forecast, test_rules_payment |
| E07 | SLA 0, ngày chốt = ngày hết ân hạn | ORD-02304 | IN_TRANSIT, 0 | test_pipeline, test_rules_payment |
| E08 | Khoản lớn còn trong hạn | ORD-02306 | IN_TRANSIT, 0 | test_pipeline, test_rules_payment |
| E09 | Ngày cuối biểu phí MoMo cũ, phí chưa ghi sổ | ORD-01193 | FEE_NOT_ACCRUED, 0, 2 người | test_rules_fees_books |
| E10 | Tuyến thẻ quốc tế khớp phí | ORD-00049 | NONE, 0 | test_contracts, test_forecast |
| E11 | Không xác định được tuyến thẻ | ORD-00223 | FEE_OVERCHARGE, +20.000, 1 người, cần xem lại | test_rules_fees_books |
| E12 | Chênh phí nhạy với tuyến thẻ | ORD-01267 | FEE_OVERCHARGE, +33.128, 1 người, cần xem lại | test_rules_fees_books |
| E13 | COD payout đúng ngày chốt | ORD-02181 | IN_TRANSIT, 0 | test_pipeline |
| E14 | COD trên 1 triệu còn trong hạn | ORD-02190 | IN_TRANSIT, 0 | test_pipeline |
| E15 | COD ân hạn qua cuối tuần | ORD-02197 | IN_TRANSIT, 0 | test_pipeline |
| E16 | Đặt COD vào cuối tuần | ORD-02234 | IN_TRANSIT, 0 | test_pipeline |
| E17 | Payment MoMo gắn nhầm đơn, hoàn tất Chủ nhật (tentative) | ORD-01482 / ORD-01483 | ORDER_MAPPING_ERROR, +1.918.000 / 0, 2+2 người | test_rules_bank_cash_mkt |
| E18 | Thanh toán một phần | ORD-00060 | PARTIAL_PAYMENT, +41.000, 1 + 2 người | test_forecast, test_rules_payment |
| E19 | Provider hold quá hạn nội bộ | ORD-00380 | PROVIDER_HOLD, +60.329, 1 người | test_forecast, test_rules_payment |
| E20 | Hủy đơn đã thu chưa hoàn | ORD-00700 | CANCEL_NOT_REFUNDED, −797.240, 1 + 2 người | test_rules_payment |
| E21 | Payment VietQR gắn nhầm đơn giá trị lớn (tentative) | ORD-01236 / ORD-01237 | ORDER_MAPPING_ERROR, +4.884.000 / 0, 2+2 người | test_rules_bank_cash_mkt, test_linking |
| E22 | Payment VNPAY gắn nhầm đơn giá trị nhỏ (tentative) | ORD-00408 / ORD-00409 | ORDER_MAPPING_ERROR, +125.000 / 0, 2+2 người | test_rules_bank_cash_mkt, test_linking |
| E23 | OMS báo paid nhưng không có giao dịch thật | ORD-00010 | FALSE_PAYMENT_SUCCESS, +139.000, 1 + 2 người | test_rules_payment |
| E24 | Chargeback sau payout thành công (tentative) | ORD-01219 | CHARGEBACK, +339.000, 1 + 2 người | test_rules_bank_cash_mkt |
| E25 | Bỏ khoảng trắng mã đơn khi nối | ORD-00072 | NONE, 0 | test_rules_payment |
| E26 | Thiếu quỹ gán cho đơn tiền mặt lớn nhất ngày (quy ước báo cáo của BTC) | ORD-00104 | CASH_DRAWER_SHORT, +50.000, 1 + 2 người | test_rules_bank_cash_mkt |
| E27 | Payout bị trừ phạt dù giao đúng hẹn | ORD-00270 | PAYOUT_NETTING, +15.000, 1 người | test_rules_bank_cash_mkt |
| E28 | MoMo ghi sổ phí cũ sau ngày đổi biểu | ORD-01247 | STALE_FEE_SCHEDULE, 0, 2 người | test_rules_fees_books |

"1 + 2 người" nghĩa là ca có hai đề xuất: một cần 1 người duyệt, một cần 2 (thường là bút toán).

### 7.5 AI

**AI thêm được gì.** Engine quy tắc quyết định mã lỗi và mọi số tiền. Kiểm tra bằng code G1–G9 loại mọi câu trả lời AI làm đổi các số đó. Claude đọc bằng chứng đã che thông tin, giải thích ca bằng tiếng Việt dễ hiểu, viết câu hỏi cho người duyệt và soạn nội dung khiếu nại hoặc hoàn tiền. Trên 35 ca đã lưu, Claude chuyển 4 ca cho người xem. Engine đã gắn cờ sẵn 2 ca trong số đó (thẻ chưa rõ tuyến). Ở 2 ca còn lại (ORD-00408/00409 và ORD-02056/02057), Claude thấy tên người trả tiền (đã che) khớp với đơn mà hệ thống bán hàng của shop đã gắn, ghi rằng gói bằng chứng không có mã tham chiếu đơn của cổng thanh toán, và nhờ người duyệt kiểm tra. Engine đã dùng chính mã đó (`provider_order_ref`, nguồn được tin theo quy tắc của BTC), nhưng gói bằng chứng của đội bỏ sót trường này. Vì vậy đội coi 2 ca này là câu hỏi cẩn thận do gói bằng chứng thiếu dữ liệu, không phải lỗi tìm thấy ở engine. Bổ sung mã này, cùng mã đơn phía kênh của chính đơn đó (`channel_order_ref`, gói cũng đang thiếu), là việc sửa AI đầu tiên dự kiến cho Vòng 3. Claude cũng viết 24 câu hỏi cho người duyệt ở 14 ca. Mã lỗi và số tiền trùng engine 35/35 ca, 0 vi phạm guardrail. Mỗi ca chỉ có một mã ứng viên, nên đây là kiểm tra an toàn (AI không làm đổi kết quả engine), không phải thước đo độ chính xác.

Câu trả lời AI được lưu cho 35 trong 579 ca đang mở (30 trong 359 ngoại lệ, 5 trong 220 ca tiền đang về), phủ đủ 21 mã lỗi và 24 shop. Các ca còn lại hiển thị kết quả của engine.

**Kiểm không cần khóa:** `pytest tests/test_guardrails.py tests/test_ai_client.py tests/test_investigator.py
tests/test_evidence.py tests/test_masking.py -q` (mock từ chối, hết giờ, `max_tokens`, JSON hỏng, rò PII,
sai merchant, số tiền lệch, ngôn từ "đã thực hiện"). `tests/test_export_prompt_doc.py` kiểm SHA256 trong
`docs/PROMPT_ENGINEERING.md` bằng file prompt thật. Bộ eval 14 ca (4 ca demo, 4 ca biên,
2 ca cho mỗi mã TRANSFER_UNMATCHED, ORDER_MAPPING_ERROR, FALSE_PAYMENT_SUCCESS) chạy bằng
`python -m mra.cli ai --cases eval --mode live`, rồi `python scripts/ai_eval.py` sinh `docs/ai_eval.md`
(mã chính và số tiền có trùng engine không, vi phạm G4/G5/G9, chi phí). Kết quả với Claude Opus 5.5
ngày 19/12/2026: 14/14 ca qua guardrail, giữ nguyên mã chính và số tiền của engine, 0 vi phạm G4/G5/G9, 2 ca
chuyển người xem, ~1,21 USD. Lượt chạy đầu chỉ 7/14 qua: G3 gộp nhầm số tài khoản với số tiền
("Nợ 112 922.807 đ") và prompt chưa cấm "thất thoát" trong câu phủ định, "khách đã chuyển",
số tiền lấy từ `records`. Đã sửa regex G3 và prompt rồi chạy lại cùng 14 ca, nên 14/14 là trên
chính bộ dùng để sửa prompt.

**Bộ holdout:** code tự chọn mỗi mã lỗi một ca chưa từng dùng để sửa prompt (21 ca, 14 mã
không có trong bộ eval), chạy một lần với prompt đã khóa: `python -m mra.cli ai --cases holdout --mode live`
rồi `python scripts/ai_eval.py --cases holdout`. Kết quả: giữ nguyên mã chính và số tiền của engine ở cả 21 ca, 0 vi
phạm G1–G9, 2 ca chuyển người xem (thẻ chưa rõ tuyến, cặp đơn gắn nhầm), 1,84 USD. Chi tiết và giới
hạn: [`docs/ai_eval_holdout.md`](docs/ai_eval_holdout.md), [`docs/ai_eval.md`](docs/ai_eval.md).

**AI xin thêm bằng chứng:** AI được ghi tối đa 2 lớp bằng chứng còn thiếu
(`evidence_requests`). Nếu cửa hàng có bản ghi mới ở lớp đó, hệ thống dựng gói lượt 2 chỉ từ dữ liệu
của đúng cửa hàng và gọi thêm đúng một lần; không có bản ghi mới thì không gọi (không tốn thêm tiền).
Trang chi tiết ghi rõ kết luận đến từ lượt 2. Trên bộ dữ liệu được cấp, gói lượt 1 đã có đủ bản ghi liên quan
của mọi ca ngoại lệ. Trong 35 ca đã lưu có 3 ca Claude xin thêm bằng chứng, app không tìm thấy bản ghi mới nên không
gọi lần hai; lượt 2 mới chỉ được kiểm bằng test, chưa chạy trên ca thật.

**AI tóm tắt cho chủ shop:** prompt riêng `owner_summary_v3.md` (phiên bản `owner-v3`), đầu vào chỉ là số tổng hợp đã
tính của một cửa hàng. Trước khi lưu và trước khi hiện, `ai/owner_summary.py` kiểm S1 mọi số tiền và mọi số đơn viết
bằng chữ số ngay trước "đơn" phải có trong đầu vào (so riêng hai loại), tiền viết đầy đủ, S2 không nói như đã thực hiện, S3 không lộ thông tin cá nhân, S4 không gọi tiền đang
về là mất, S5 mã đơn và mã bản ghi phải có trong đầu vào, S6 không nêu số người duyệt (mỗi đề xuất có số
riêng, app hiện ở từng đề xuất). Không qua thì không lưu; UI dùng mẫu soạn sẵn
và ghi "Lộc soạn theo mẫu" (Lộc là chú mèo linh vật của app) chứ không gọi là AI.

## 8. Giả định và giới hạn

- **Đối tác là mô phỏng.** Cổng, sàn, hãng vận chuyển, ngân hàng chỉ là dữ liệu SQLite giả lập của BTC,
  đọc một lần ở chế độ chỉ đọc. Không có API thật, không gửi claim hay email nào.
- **Không thực thi.** Đủ người duyệt thì đề xuất chỉ ở trạng thái "sẵn sàng thực hiện thủ công ngoài
  hệ thống". Hoàn tiền, claim, bút toán do người làm ngoài hệ thống.
- **Ngày chốt cố định** hết ngày 02/12/2026; lịch sandbox T2–T6, nghỉ 02/09/2026.
- **Quy tắc tạm** (ghi trong `docs/DECISIONS.md`, `docs/HANDOVER.md` §6):
  - gắn nhầm cặp đơn (ORDER_MAPPING_ERROR): một ca cho cả cặp, exposure ở đơn A (E17, E21, E22);
  - hạn phản hồi chargeback 7 ngày là giả định; hạn riêng của VPBank chưa được xác nhận (E24);
  - thẻ không rõ tuyến: FEE_OVERCHARGE theo tuyến nội địa, net hợp đồng để trống như tập luyện tập, đánh dấu cần người
    xem (4 đơn);
  - FALSE_PAYMENT_SUCCESS gồm cả 5 đơn chỉ có payment `failed`;
  - VAT tách làm tròn xuống cho khớp sổ của bộ dữ liệu.
- **Doanh thu đã xác minh** chỉ gồm đơn khớp đầu-cuối (NONE), không gồm góp vốn, lãi tiền gửi, tiền
  đang về. Chỉ có một mục đích đồng ý (chia sẻ cho ngân hàng, mô phỏng); bản tóm tắt không gửi đi đâu.
- **Người duyệt mô phỏng** trong `config/users.yaml`; không có đăng nhập thật.
- **Theo dõi sau duyệt:** ca chỉ "Đã đóng" khi engine chạy lại không còn thấy lệch, duyệt
  xong chưa phải là làm xong. Ca đã duyệt hiện "Đã đóng" khi lần nhập dữ liệu sau đã khớp; đã kiểm bằng hai lần nhập với
  một ca quyết toán trễ. Ca thu trùng, tranh chấp thẻ (`CHARGEBACK`) và thiếu quỹ tiền mặt
  (`CASH_DRAWER_SHORT`) vẫn ở danh sách theo dõi dù đã hoàn tiền hay ghi sổ. Một số ca khác rời danh sách mà không hiện
  "Đã đóng". Cặp đơn gắn nhầm thanh toán (`ORDER_MAPPING_ERROR`) được xét như hai đơn riêng khi sổ đã sửa. Đơn có khoản hoàn bị trừ trên quyết toán thì chuyển cho người xem ở dạng
  UNCLASSIFIED. App không hiện ngày đóng.
  Ngày kiểm lại = ngày engine hẹn, không có thì ngày chốt + 7 ngày làm việc
  (đòi tiền, hoàn tiền) hoặc 1 ngày (sửa sổ, điều tra) — giả định `FOLLOW_UP_BUSINESS_DAYS`. Đề xuất bị từ
  chối thì không tính; mọi đề xuất đều bị từ chối thì ca không vào danh sách theo dõi. Cảnh báo
  "sắp hết hạn" khiếu nại tranh chấp thẻ khi còn ≤ 3 ngày (`CHARGEBACK_WARN_DAYS`, giả định).
- **Kiểm báo có:** việc so báo có với net settlement chỉ chạy cho đơn không có dấu hiệu lệch nào khác. Đơn đã có mã
  nguyên nhân thì số báo có sai không được báo riêng.
- **Đơn trả làm nhiều lần:** chưa hỗ trợ đầy đủ. Phí hợp đồng chỉ tính theo lần trả đầu, nên đơn được quyết toán làm
  hai phần trở lên có thể vẫn ở UNCLASSIFIED. Khi lần trả đầu ít hơn số phải trả mà tổng các lần vượt số
  phải trả thì ca được chuyển cho người kiểm tay, không có đề xuất hoàn tiền. Khi lần đầu đã đủ số phải trả thì mọi lần
  sau đều bị coi là thu thừa. Đơn đã hủy mà khách trả làm nhiều lần cũng được chuyển cho người kiểm tay, với toàn bộ số
  tiền khách đã trả. Gặp đơn như vậy cần kiểm tay.
  Bộ dữ liệu được cấp không có đơn nào trả thành công làm nhiều phần.
- **Tín hiệu cho ngân hàng:** tính từ sao kê đã phân loại và ca của engine. Thẻ này chỉ dành cho phía shop (chủ shop hoặc kế toán);
  màn hình của RM ngân hàng không hiện thẻ. Tiền chủ nạp là
  tín hiệu về nguồn tiền; đây không phải cảnh báo AML hay nghi ngờ. Tiền không rõ nguồn là việc cần chủ shop giải thích,
  không phải kết luận. Gói mà ngân hàng nhận khi chủ shop đồng ý chỉ có số đơn đã xác minh và số tiền ròng đã xác minh
  (tổng và theo tháng), kèm mã shop, ngày, mục đích, định nghĩa, mã đồng ý và mã audit. Gói không có tín hiệu nào ở thẻ này.
- **Số người duyệt trong câu chữ của AI:** trang Chi tiết ca (không phải API) ẩn câu của AI nêu số người duyệt không khớp với
  hệ thống, hoặc không nói rõ cho việc nào, và báo là đã ẩn. Việc này ảnh hưởng 5 trong 35 ca đã lưu, gồm ORD-00373. Không
  phải câu nào bị ẩn cũng sai. Số của hệ thống cho từng đề xuất hiện cạnh câu chữ của AI và là số áp dụng (ORD-00373: hoàn
  tiền 1, bút toán 2, đòi lại phí 1). API trả nguyên văn câu chữ đã lưu, không ẩn câu nào.
- **AI:** `ai_cache/` có kết quả đã qua guardrail cho 14 ca eval (gồm 4 ca demo), 21 ca holdout và
  tóm tắt cho 3 cửa hàng demo. Ca khác ở
  `AI_MODE=cache` hiện "Chưa có phân tích AI" cùng bằng chứng và đề xuất của rule. Ở
  `AI_MODE=live`, app chỉ hiện ca đã chạy live trên máy đó, nên demo dùng `cache`. Đổi prompt hoặc
  schema thì cache cũ không còn khớp: chạy lại `python -m mra.cli ai --cases eval --mode live`.
  Eval 35 ca vẫn là mẫu nhỏ (mỗi mã lỗi 1 đến 5 ca; 14 trong 21 mã chỉ có một ca), xem `docs/ai_eval.md` mục Kết luận và
  giới hạn.
- **Dữ liệu gửi cho nhà cung cấp AI:** ở chế độ live, AI nhận gói bằng chứng đã che thông tin của một shop, gửi tới nhà cung
  cấp ngoài Việt Nam; MVP chỉ có dữ liệu mô phỏng (BRD §6.4).
- **Gợi ý kênh:** luật minh bạch trong `src/mra/recommend/channels.py`; ngưỡng COD 20% là giả định
  của đội. Phí và thời gian tiền về của VPBank lấy từ nguồn công khai
  có ngày (`docs/business/vpbank_services.md`), không dùng phí của hợp đồng sandbox.
- **Tài nguyên bên thứ ba:** thư viện Python trong `pyproject.toml` (pandas, Streamlit, pydantic,
  anthropic, PyYAML, python-dotenv, FastAPI, uvicorn; pytest, ruff, httpx khi phát triển); trong `app/welcome/assets/`: biểu
  tượng Lucide (ISC), phông Be Vietnam Pro (OFL), giấy phép kèm theo từng thư mục. Mô hình
  AI: Claude (`claude-opus-5-5`) qua Anthropic API. Biểu phí VPBank: nguồn công khai ghi ngày trong
  `docs/business/vpbank_services.md`. Số tài chính: `docs/en/financial_model.xlsx`
  (số liệu ở sheet `Results`, cách tính ở sheet `Notes`; bản tiếng Việt: `docs/business/financial_model.xlsx`).
  Video: giọng đọc là giọng AI tiếng Anh (Kokoro 82M) tạo trên máy của đội; không dùng dịch vụ giọng đọc hay phụ đề trực tuyến. Hiệu ứng âm thanh lấy từ thư viện Creative Commons Zero (CC0). Nhạc: 'Fluxxwave' của Clovis Reyes, do trưởng nhóm chọn. Đội chưa mua bản quyền nên video chỉ dành cho ban giám khảo, không được công bố. Nhạc jazz nhỏ dưới phần demo do đội tự soạn và phát bằng nhạc cụ có sẵn của macOS. Phông chữ: Be Vietnam Pro (Open Font License).
- **Giới hạn kỹ thuật:** một máy, SQLite, Streamlit. API HTTP (FastAPI) dùng header `X-Merchant-Id`
  làm phạm vi mô phỏng, chưa có xác thực thật: chỉ chạy trên máy. Dữ liệu
  2.400 đơn chạy dưới 1 giây trên máy macOS của đội, 2,4 giây ở một lần chạy sau trên cùng máy, và 2,7–4,7 giây trên Windows. Thời gian tùy máy và mức tải; chưa thử với dữ liệu lớn.

## 9. Bản dự thi

Bản dự thi là tag `v1.0.0-round2`. In commit hash đầy đủ:

```bash
git rev-parse "v1.0.0-round2^{commit}"
```

Cùng hash này nằm trong `Vua Cỏ Lau_Source Code.txt` của bộ hồ sơ nộp.

Cách hiểu video: Claude Opus 5.5 viết các nội dung AI trước khi quay và app đọc lại từ `ai_cache/`; không màn hình nào gọi Claude. "Rules and AI agree" (quy tắc và AI đồng ý) nghĩa là AI giữ nguyên mã của quy tắc; AI chỉ có một mã ứng viên, nên đây không phải kiểm chứng độc lập. "Misses none" (không bỏ sót đơn nào) nghĩa là cả 2.400 đơn đều có kết quả; engine quy tắc gắn cờ 4 ca cần người xem lại (thẻ chưa rõ tuyến). Đây không phải đúng 4 ca Claude chuyển cho người xem ở mục 7.5; chỉ 2 ca nằm ở cả hai danh sách.

Video quay ở commit 1045c13. Sau đó trang Chi tiết ca và trang Phê duyệt có bố cục mới, trang Kênh thanh toán so sánh mọi kênh với VPBank, app có thêm menu trên điện thoại và các lỗi tìm thấy khi rà soát đã được sửa; bốn tình huống, số tiền và các bước duyệt của chúng không đổi. Xem các thay đổi bằng lệnh `git diff --stat 1045c13 v1.0.0-round2`. Ảnh chụp trong Wireframe là giao diện của bản nộp. Lời đọc nói "the exact build we submitted" (đúng bản đã nộp); câu này chỉ commit 1045c13, tag nộp mới hơn.

File `reports/run_summary.json` trong repo được tạo ở commit 410e2ae ngày 13/12/2026 và giữ làm bản đối chiếu. Chạy `make pipeline` trên commit nộp cho cùng số ca và số tiền; chỉ `generated_at`, `commit` và thời gian chạy thay đổi.
