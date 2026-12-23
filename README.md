# merchant-revenue-assurance-agent
Hack4Biz S1 Round 2 - Topic 2: AI Merchant Revenue Assurance Agent (MVP)

Tiếng Việt: [README.vi.md](README.vi.md)

## Contents

1. [Introduction](#1-introduction)
2. [Installation](#2-installation)
3. [Preparing the data](#3-preparing-the-data)
4. [Running](#4-running)
5. [Configuration](#5-configuration)
6. [Repo structure](#6-repo-structure)
7. [Testing](#7-testing)
8. [Assumptions and limitations](#8-assumptions-and-limitations)
9. [Submission](#9-submission)

## Quick start

```bash
git clone https://github.com/hqbhqbhqb/VuaCoLau.git && cd VuaCoLau
make install
make setup ZIP="<absolute path to the official ZIP>"
make pipeline   # 2,400 orders, UNCLASSIFIED 0
make run        # http://localhost:8501, no API key needed
```

Short on time? Read 7.2 (four situations), 7.3 (two merchant views) and 8 (limitations). The video shows commit 1045c13; some screens changed after it (see section 9).

## 1. Introduction

MRA checks every order of a small shop across contract, payment, settlement, bank and books, and tells the owner
when to claim money, when to pay a customer back and when to wait.

- Every money amount and date is computed by deterministic code (Appendix A of the Case).
- AI (Claude) only explains the evidence, writes questions for the approver and drafts text.
- Humans approve; the system does **not** move money or change the books by itself.

## 2. Installation

Requirements:

- Python 3.11 or later, GNU make, bash, git.
- Node.js, only for the optional JS UI logic tests (`node --test tests/*.mjs`); the app does not need it.
- Tested on macOS (bash, Python 3.11) and Windows (PowerShell, calling the Python commands in the
  `Makefile` directly, see `docs/qa/QA-08.md`). On Windows, use WSL with GNU make, or run the `Makefile`'s Python commands in
  PowerShell after `$env:PYTHONUTF8 = '1'` (Git Bash has no `make`).
- No API key needed: the app, tests and CI run with `AI_MODE=cache` or `off`, with no network calls.

```bash
git clone https://github.com/hqbhqbhqb/VuaCoLau.git
cd VuaCoLau
make install
```

`make install` creates `.venv` and installs the packages plus pytest and ruff. It uses `python3.11` if present, otherwise
`python3`. If it stops because that `python3` is older than 3.11, install Python 3.11, then remove the old environment
and run it again:

```bash
rm -rf .venv
make install PYTHON_BOOTSTRAP=python3.11
```

`pyproject.toml` sets minimum versions only. Versions in the team's macOS environment on 23/12/2026: pandas 3.1.2, streamlit 1.68.0, pydantic 2.14.4, anthropic 2.22.0, PyYAML 6.0.5, python-dotenv 1.2.4, fastapi 0.168.3, uvicorn 0.58.0, pytest 9.2.0, ruff 0.17.8, httpx 0.29.0. If a newer version causes a problem, install these.

`make help` prints the list of commands. Every command uses `.venv/bin/python` if `.venv` already exists.

## 3. Preparing the data

The dataset is confidential competition material and is **not** in the repo. Put the official ZIP file on your machine and run:

```bash
make setup ZIP="<absolute path to the official ZIP, without ~>"
```

This command:

1. extracts the ZIP into `data/raw/` (blocking entries whose path escapes the folder);
2. checks the 18 CSV files (14 in `data/`, 4 in `reference/`) against `_manifest.json`: md5 and row count
   excluding the header — on a mismatch it stops and prints the file name and expected/actual values;
3. checks that `revenue_assurance.sqlite` has all tables and that row counts match the manifest;
4. copies the SQLite file to `data/work/` (or `MRA_DATA_DIR`); the engine opens only this copy, read-only.

A correct run prints `18/18 file khớp md5 + số dòng` (18/18 files match md5 + row count) and `SQLite: 18/18 bảng khớp số dòng`
(18/18 tables match row count). If the data is already extracted, run `make setup` (without `ZIP`) to re-check. `data/raw/`, `data/work/`, `*.zip`, `*.sqlite` are all
in `.gitignore`. The 50-order practice set (`practice_set/`) is in `data/raw/`; the 50/50 comparison test skips
itself if it is missing.

## 4. Running

The commands below assume the virtual environment `.venv` made by `make install`. Every `python …` and `pytest …` command
in this README uses its Python: run `source .venv/bin/activate` first, or call `.venv/bin/python -m mra.cli …` and
`.venv/bin/python -m pytest …`. The `make` commands find `.venv` by themselves.

| Command | What it does |
|---|---|
| `make test` | Full pytest run (tests that need data skip themselves if it is missing) |
| `make test-unit` | `pytest -m "not data and not oracle"` (exactly what CI runs) |
| `make oracle` | `pytest -m oracle -q` |
| `make lint` | `ruff check` on `src`, `tests`, `app`, `scripts`, `tools` |
| `python -m mra.cli forecast --check-practice` | Forecast 2,400 orders → `reports/forecast.csv` (ignored), compared with the practice set: `practice match: 50/50` |
| `make pipeline` | Run 2,400 orders (< 1 second): `reports/run_summary.json` (order counts by main code and priority group, positive/negative exposure, IN_TRANSIT, UNCLASSIFIED, commit), `reports/order_results.csv` (ignored) and the `cases`/`actions` tables in `data/work/results.sqlite`. Exits with code 1 if any order is UNCLASSIFIED |
| `python -m mra.cli case <ORD> --merchant <MCH>` | Print one case: main code, exposure, owner, forecast, evidence, proposals + drafts |
| `make demo-slice` | Print 3 demo cases: ORD-00047, ORD-02186 (MCH-018) and ORD-00373 (MCH-011) |
| `make run` | Open the Streamlit app (`AI_MODE=cache`). Without AI: `AI_MODE=off make run` |
| `python -m mra.cli ai --cases demo --mode live` | Investigate the four demo cases with Claude, write the checked results and cache. Needs a key. |
| `python -m mra.cli ai --cases demo --mode cache` | Read back the cache for the four demo cases and save the results to SQLite. Exits with code 1 if any case has no result. |
| `python -m mra.cli ai-summary --mode live` | AI summary for the shop owner of the 3 demo shops (MCH-018, MCH-011, MCH-005); only versions that pass checks S1–S6 are saved. Needs a key |
| `make api` | FastAPI server at `http://127.0.0.1:8000/docs` (read-only + approvals, see [`docs/en/API.md`](docs/en/API.md) §6) |
| `make ai-ping` | Test the Claude key with 1 very small request, under USD 0.01 (needs a key, see section 5) |
| `make check-cache` | Check that `ai_cache/` matches the prompt hash and schema |
| `make export-prompts` | Generate `docs/PROMPT_ENGINEERING.md` from code (prompts, SHA256, model, schema, guardrails, PII masking, commit). It overwrites the hand-written notes in that file; to keep them, use `python tools/export_prompt_doc.py --out <new file>` |

The AI commands also accept `--cases hard` for the hard codes and `--cases all` for every exception case. The CLI
prints the estimated cost of the run. The detail page only reads the cache or saved results and still shows
the system's evidence and proposals if the AI analysis is missing.

**App (`make run`).** On the first Streamlit run, press Enter at the `Email:` prompt. Open `http://localhost:8501`, choose a role and a merchant (the session is locked to that
merchant). Pages: 1 "Tổng quan" (Overview: 4 money tiles, KPIs, AI summary, Signals for the bank card), 2 "Ngoại lệ" (Exceptions: the queue), 3 "Chi tiết ca" (Case detail: money path,
evidence, AI analysis, operations ticket, card dispute deadline, approval, audit), 4 "Kênh thanh toán" (Payment channels: KPIs by channel, channel suggestions, VPBank option),
5 "Phê duyệt" (Approvals: proposals awaiting approval, cases tracked until closed), 6 "Nhật ký hoạt động" (Activity log: audit, filter by case/person/action),
7 "Quyền chia sẻ" (Sharing permissions: the shop owner records/withdraws consent; the share button is locked until consent is given).
The "Báo cáo" (Reports) view inside Overview shows match rate, settlement time, ageing, deductions and unresolved cases for the shop.

**Reset the demo:** delete `data/work/results.sqlite` and then run `make pipeline` (this loses every approval,
audit entry and consent). `make pipeline` overwrites `reports/run_summary.json`; if only `generated_at`,
`commit` and run time changed, run `git checkout reports/run_summary.json`.

Programming interface: [`docs/en/API.md`](docs/en/API.md). Sequence diagrams:
[1. Run reconciliation](docs/en/diagrams/sequence_1_run.mmd),
[2. Investigate a case](docs/en/diagrams/sequence_2_investigate.mmd),
[3. Build the AI cache](docs/en/diagrams/sequence_3_cache_build.mmd),
[4. Approve and track](docs/en/diagrams/sequence_4_approve.mmd),
[5. Audit log and consent](docs/en/diagrams/sequence_5_audit_consent.mmd).
Business flow: [`docs/en/diagrams/business_flow.mmd`](docs/en/diagrams/business_flow.mmd) (As-Is / To-Be).

## 5. Configuration

Copy `.env.example` to `.env`. Environment variables that are already set (for example `AI_MODE=off` from `make test`)
always win over `.env`.

| Variable | Default | Meaning |
|---|---|---|
| `AI_MODE` | `cache` | `cache`: only reads `ai_cache/`, no network calls. `off`: no AI (tests, CI). `live`: the CLI calls Claude and needs a key; the app only shows cases already run live. Use `cache` for the demo |
| `MRA_DATA_DIR` | `data/work` | Folder holding `revenue_assurance.sqlite` (read-only) and `results.sqlite` (results, approvals, audit, consent) |
| `ANTHROPIC_API_KEY` | empty | Only needed for `AI_MODE=live` and `make ai-ping` |

| File | Contents |
|---|---|
| `src/mra/config.py` | Business parameters: cut-off date 02/12/2026, holiday 02/09, grace of 1 business day, COD SLA 7 days, approval threshold VND 1,000,000, chargeback response deadline 7 days (assumption), code order. Explanation and sources: `docs/METHOD.md` §2 (Vietnamese) |
| `src/mra/ai/config.py` | Claude call parameters: model, effort, max_tokens, timeout, number of retries, estimated price |
| `config/users.yaml` | Simulated approvers (generic names): the operations team that owns the case is approver 1; the shop owner, chief accountant and accounting service are approver 2 |

### Claude API key

Only people who run `AI_MODE=live` (calling the real Claude, for example to build `ai_cache/`) need a key. The app, tests,
CI and judges use `AI_MODE=cache` or `off`: no network calls, no key needed.

1. Sign in in one of two ways:
   - `ant auth login`: sign in to Claude Console in the browser, no key to store; the SDK uses
     this account automatically. Install `ant` on macOS: `brew install anthropics/tap/ant`. There is no
     installer for Windows yet: use WSL, or use the API key method below.
   - API key: create one in the Console, API keys section, named after the user so it can be revoked on its own. Open
     `.env` and fill in `ANTHROPIC_API_KEY=<key>`, no spaces, no quotes.
2. Run `make ai-ping`. A correct run prints `Xong: khóa dùng được.` (Done: the key works.) with the estimated cost. On error, the command
   prints the cause and what to do.

Keeping the key safe:

- Keep the key only in the repo's `.env`. Do not set the key as a machine-wide environment variable: other tools
  on the machine could use the key and spend the team's credit.
- Do not paste the key into code, chat, issues, PRs or screenshots. CI and `make test` report an error if
  the repo contains a string that looks like a key.
- If the key leaks, revoke it in the Console immediately and create a new one.

## 6. Repo structure

```
src/mra/
  config.py            business parameters (cut-off date, thresholds, grace, code order)
  loader.py            reads SQLite read-only, casts money/date types
  calendar.py          business days, cutoff times, grace
  contracts.py         contracts by effective date, card route selection
  linking.py           links order ↔ payment ↔ settlement ↔ bank statement; classifies statement lines
  forecast.py          contractual net + payout date (Appendix A)
  evaluate/            rules_payment, rules_fees_books, rules_bank_cash_mkt, rules_cod; classifier
  recommend/actions.py proposals, recipients, journal entries, number of approvers
  analyze.py           KPIs by merchant and channel; signals for the bank
  followup.py          case follow-up after approval, card dispute deadline
  governance/          approvals (1/2 people, maker ≠ checker), audit, consent, masking (PII masking)
  ai/                  evidence (evidence pack, round 2), client, cache, guardrails G1–G9, investigator,
                       owner_summary (summary for the shop owner, checks S1–S6), prompts/, schemas, config, ping
  store.py             results.sqlite: cases, actions, approvals, audit_events, consents, ai_runs
  pipeline.py, cli.py  runs 2,400 orders, command line
  api.py               single facade for the UI and tests (always takes merchant_id)
  server.py            FastAPI wrapper around api.py; schema in docs/openapi.json
app/                   Streamlit: Home.py, session.py (merchant lock), pages/1–7
config/users.yaml      simulated approvers
tests/                 pytest; tests/oracle/ holds expected figures computed independently by QA
scripts/               setup_data.py, qa_signals.py/.sql (independent SQL counts), qa08_compare.py, ai_eval.py
ai_cache/              AI results that passed the guardrails (35 cases + owner_summary/ 3 shops), checked by make check-cache
tools/                 export_prompt_doc.py
reports/               run_summary.json (includes commit); *.csv ignored
docs/                  API.md, PROMPT_ENGINEERING.md (prompts from code + notes), AI_DESIGN.md, METHOD.md,
                       DECISIONS.md, SCOPE_FREEZE.md, HANDOVER.md, diagrams/, qa/, business/, ux/ (Vietnamese)
  en/                  English versions: API.md, BRD.md, USE_CASES.md, PROMPT_ENGINEERING.md, video_script.md,
                       financial_model.xlsx, diagrams/, ux/
```

**English readers:** the method is in `docs/en/BRD.md` section 5, the AI evaluation in `docs/en/PROMPT_ENGINEERING.md` section 9, and the market and VPBank sources with links in `docs/en/BRD.md` Appendix A. The Vietnamese files are the team's working originals.

## 7. Testing

### 7.1 How to run and measured results

Measured on 22/12/2026 on the submission code, on macOS, Python 3.11, with full data (`data/raw/` + `data/work/`),
`AI_MODE=off`. An earlier full run from a clean clone at tag `v1.0.0-rc1` (`85583fb`, 19/12/2026) took 290 seconds from
clone to the end of the table (record: [`docs/qa/QA-11.md`](docs/qa/QA-11.md) (Vietnamese)).

Code changes since `v1.0.0-rc1`:

- **Rules:** an order that already has a refund gets no second refund proposal; the case is flagged for human review and
  money already refunded is taken off the exposure. Several payments that together do not exceed the amount due are not
  reported as a duplicate capture. A bank credit that differs from the settlement net leaves the order UNCLASSIFIED, with
  the reason, for a person to check instead of counting it as matched. On the supplied dataset the codes, amounts and proposals of all 2,400 orders are unchanged;
  only the draft for ORD-01090 has one more sentence (the refund is VND 100,000 more than the customer paid, so check it
  with the marketplace).
- **AI guardrails:** G2 also checks record codes written in the text, not only the cited IDs. G3 also checks the amounts in
  the explanation, not only in the draft, accepts only real money fields (not approver counts, days or rates), and blocks
  shortened amounts such as "5 triệu" (5 million). G4 catches more "already done" wording, such as "vừa hoàn" (just
  refunded) and "Hoàn tiền thành công" (refund successful); it can also wrongly block a correct
  description of a refund that is in the records. G9 also blocks wording that claims or refunds money while it is
  still in transit, such as "Hãy đòi tiền ngay" (claim the money now). These checks look for word patterns and do not catch
  every wording; the known limits are in [`docs/en/PROMPT_ENGINEERING.md`](docs/en/PROMPT_ENGINEERING.md) section 7.
- **AI summary for the shop owner:** prompt version 3 keeps two figures apart: the refund proposed to customers, and the
  customer money the shop holds after fees, which is smaller when fees apply. S1 also blocks shortened amounts and an order count
  written as money, and the new check S6
  blocks any stated number of approvers. The 3 cached summaries were built again.
- **Approvals:** a rejected side proposal no longer takes the case out of follow-up; buyer names, phone numbers and
  emails in approval comments are masked before they are stored; the two alternatives of a partial payment case cannot
  both be approved; a decision based on a proposal that has since changed is refused.
- **App:** a new dark design, a shorter welcome page, and the default Streamlit page menu is hidden. The case page and
  the approvals page have a new layout. The case page names the problem in plain Vietnamese; the rule code is under
  "Bằng chứng" (Evidence). Proposals open one at a time, each with its own number of approvers, and a vote is saved only
  after a confirmation dialog. On screens up to 620 px wide, the menu slides in from a menu button.
- **Other:** an internal note was removed from the MerchantQR card text on the channels page, the version number is
  1.0.0, and the shared AI design skills used during development were removed from the repo.

| Command | Result |
|---|---|
| `make test` | `602 passed` (about 2–3 minutes) |
| `make oracle` | `109 passed, 493 deselected` |
| `make test-unit` | `309 passed, 293 deselected` (the part CI runs, no data needed) |
| `node --test tests/*.mjs` | `pass 19, fail 0` (JS UI logic) |
| `make lint` | `All checks passed!` |
| `make check-cache` | `Kiểm tra 38 file cache, lỗi 0.` (Checked 38 cache files, 0 errors.) (35 cases + 3 shop owner summaries) |
| `python -m mra.cli forecast --check-practice` | `practice match: 50/50` |
| `make pipeline` | `Chạy 2400 đơn (all) · 2392 ca · UNCLASSIFIED 0 · cần xem lại 4 ca` (Ran 2400 orders (all) · 2392 cases · UNCLASSIFIED 0 · 4 cases to review); exposure `+62.569.719 đ / -17.436.254 đ`; IN_TRANSIT `220 đơn, 126.448.053 đ` (220 orders); 469 proposals; under 1 second (macOS; QA-10 measured 2.7–4.7 seconds on Windows) |
| `python scripts/qa_signals.py --check` | `OK: 25 queries` (25 independent SQL queries match `tests/oracle/signal_counts.yaml`) |
| `python scripts/qa08_compare.py --report <run_summary.json>` | `SQL vs pipeline: 14/14`, `Edge orders: 31/31` |

On a machine without the data: tests that need data skip themselves, and `make test-unit` still runs.

Test records in the repo: [`docs/qa/QA-10.md`](docs/qa/QA-10.md) (Vietnamese) (16 manual checks on Windows),
[`docs/qa/QA-11.md`](docs/qa/QA-11.md) (Vietnamese) (regression on rc1), [`docs/qa/DEV-20.md`](docs/qa/DEV-20.md) (Vietnamese)
(code review: no hardcoding, merchant isolation, PII masking, no execution), [`docs/qa/QA-08.md`](docs/qa/QA-08.md) (Vietnamese)
(integration testing) and [`docs/qa/QA-09.md`](docs/qa/QA-09.md) (Vietnamese) (re-check of QA-08 defects, merchant isolation, PII masking).

### 7.2 Four demo scenarios

Expected figures computed by hand, independently, by QA (`tests/oracle/demo_cases.yaml`, `tests/oracle/team_case.yaml`),
not taken from the code. Cut-off date: end of 02/12/2026. Re-run all four:

```bash
make demo-slice
.venv/bin/python -m mra.cli case ORD-01319 --merchant MCH-005
AI_MODE=off .venv/bin/python -m pytest tests/test_demo_cases.py tests/test_isolation.py -v
```

Result: the 3 `test_demo_case[...]` cases and the 5 isolation tests (including `test_team_transfer`) are all `PASSED`.

#### Scenario 1 · ORD-00047 (MCH-018) · Money at risk: J&T holding COD

- **Records used:** ORD-00047 (WEB, ordered 02/09/2026, delivered 03/09, customer paid VND 436,000); PAY-000045 (COD,
  `collected_by_carrier`); SHP-000003 (J&T, COD VND 436,000, carrier fee VND 17,540, remittance due 14/09,
  `pending`, no `remitted_at`); CTR-0211; JNL-00047 (open AR VND 418,460). No settlement, no
  bank credit.
- **Conclusion:** COD_NOT_REMITTED, P2, `at_risk`, exposure **+VND 418,460**, owner `carrier_ops`, overdue by
  78 days. Proposal: claim **VND 418,460** from J&T Express, **1 approver** (shipping operations team), no change to the books.
- **Why it is correct:** 02/09 is a holiday → base date 03/09; COD adds 7 business days → payout 14/09 (matches
  the carrier's remittance due date); grace ends 15/09 < 02/12 → overdue. Fee = 436,000 × 150 bps + 11,000 = 17,540;
  net = VND 418,460. The Case claims COD at the net after the carrier fee. Amount ≤ VND 1,000,000 and no change to the books → 1 person.
- **Re-run command:** `.venv/bin/python -m mra.cli case ORD-00047 --merchant MCH-018`;
  `pytest "tests/test_demo_cases.py::test_demo_case[ORD-00047]"`.

#### Scenario 2 · ORD-00373 (MCH-011) · Customer money: charged twice

- **Records used:** PAY-000368/TXN-000362 and PAY-000369/TXN-000363 (VNPAY QR, both VND 931,000, completed
  14/09 at 11:12:56 and 11:15:56, fee VND 8,193 each time); STL-00203 (15/09, includes both transactions) =
  BNK-000512 (VND 1,845,614); JNL-00373 (the books record only one capture); CTR-0121.
- **Conclusion:** DUPLICATE_CAPTURE, **P1** (customer money, top of the MCH-011 queue), `excess`,
  exposure **−VND 922,807**, owner `payment_ops`. Three proposals:
  - A1 refund **VND 931,000** to the customer against TXN-000363 (the later capture), 1 approver;
  - A2 journal entry Dr 112 922,807 + Dr 138 8,193 / Cr 3387 931,000, **2 approvers** (changes the books);
  - A3 claim the VND 8,193 fee back from VNPAY, 1 approver.
- **Why it is correct:** fee = (931,000 × 88 + 5,000) // 10,000 = 8,193; net = 922,807. Received
  1,845,614 = 2 × 922,807 → the shop holds one capture too many. The **later** one is chosen by `completed_at`, not by
  row order. The refund goes back to the source the customer paid from. The journal entry changes the books, so it needs a second approver different from approver 1
  (for example "Ops thanh toán 1" (Payment ops 1) then "Kế toán trưởng MCH-011" (Chief accountant MCH-011)).
- **Re-run command:** `.venv/bin/python -m mra.cli case ORD-00373 --merchant MCH-011`;
  `pytest "tests/test_demo_cases.py::test_demo_case[ORD-00373]" tests/test_rules_payment.py -k 00373`.

#### Scenario 3 · ORD-02186 (MCH-018) · Not lost, no claim: COD in transit

- **Records used:** ORD-02186 (WEB, ordered Saturday 21/11/2026 18:58, delivered 22/11, VND 134,000); PAY-002183
  (GHTK, COD); SHP-000136 (COD VND 134,000, fee VND 13,010, remittance due 02/12, `pending`); CTR-0210; JNL-02186
  (open AR VND 120,990 — normal because it is not yet due).
- **Conclusion:** **IN_TRANSIT**, P5, not an exception, exposure **0**, **no proposal**. Shows
  "đang về 120.990 đ" (in transit VND 120,990), **re-check on 04/12/2026**. The words "mất" (lost) and "thất thoát" (leakage) are not shown.
- **Why it is correct:** Saturday → base date Monday 23/11; add 7 business days → payout 02/12; grace ends
  03/12. Cut-off date 02/12 ≤ 03/12 → not yet overdue, so this is money in transit, not leakage. The re-check
  date is the business day after grace ends. If the money still has not arrived then, the engine opens COD_NOT_REMITTED for
  the shipping operations team. Guardrail G9 also blocks any AI proposal to claim money for this case.
- **Re-run command:** `.venv/bin/python -m mra.cli case ORD-02186 --merchant MCH-018`;
  `pytest "tests/test_demo_cases.py::test_demo_case[ORD-02186]"`.

#### Scenario 4 (team's choice) · ORD-01319 (MCH-005, household business) · Bank transfer with no reference

- **Records used:** ORD-01319 (POS, 19/10/2026, 191,000 − 13,000 = VND 178,000, `pending_transfer`);
  PAY-001320 (bank transfer, `pending`, VND 178,000); BNK-000234 (19/10, +VND 178,000, no reconciliation code,
  no sender name); JNL-01319 (Dr 131 / Cr 511 178,000; open AR 178,000; 112 not yet recorded);
  CTR-0053. Traps rejected: BNK-000212 (same shop, wrong date and amount), BNK-001855 (belongs to **MCH-037**).
- **Conclusion:** TRANSFER_UNMATCHED, P3, `unapplied`, exposure **0**, owner `bank_recon`. Proposal:
  a journal entry recording the bank credit and clearing the receivable **Dr 112 / Cr 131 VND 178,000**, **2 approvers** (changes the books):
  approver 1 the bank reconciliation team, approver 2 the household owner or accounting service. **No** request for the customer to pay again.
- **Why it is correct:** no successful capture yet → forecast left empty (matches the practice set). Candidates = bank
  credits from the **same merchant**, for exactly the amount the customer owed, dated within the window [19/10; +3 business days] → only
  BNK-000234. Memo text, codes and row order are not used. BNK-001855 from another shop is never
  considered, even when the sender name matches the buyer's name — a test also checks that the AI evidence pack does not contain it.
- **Re-run command:** `.venv/bin/python -m mra.cli case ORD-01319 --merchant MCH-005`;
  `pytest tests/test_isolation.py -v`.

### 7.3 Two merchant views

Page 1 "Tổng quan" (Overview) and page 4 "Kênh thanh toán" (Payment channels) of the app; figures from `api.merchant_overview` and `api.merchant_kpis` at
02/12/2026. Re-run: `make run`, choose the merchant; or `pytest tests/test_merchant_overview.py -v`.

| Metric | MCH-018 | MCH-011 |
|---|---|---|
| Business type in the dataset (the household example is MCH-005, scenario 4) | company, small | company, medium |
| Channels (orders) | POS 27, WEB 32 | SHOPEE 11, TIKTOK 20, WEB 28 |
| Orders / end-to-end matched (NONE) | 59 / 45 | 59 / 46 |
| Match rate (payout date on or before the cut-off) | 80.36% (45/56) | 83.64% (46/55) |
| Money in transit (IN_TRANSIT) | 6 cases, VND 1,511,869 | 5 cases, VND 3,614,346 |
| Money at risk (P2, positive exposure) | 7 cases, VND 1,853,890 | 3 cases, VND 1,838,585 |
| Customer money (P1) | 0 | 2 cases, VND 1,720,047 |
| Books to fix (P4) | 1 case | 3 cases |
| Effective fee / deductions | 1.94% / 1.94% | 7.12% / 7.68% |
| Top 3 items in the queue | ORD-00710 COD VND 743,510; ORD-00047 COD VND 418,460; ORD-01213 SETTLEMENT_LATE VND 335,920 | ORD-00373 duplicate capture −VND 922,807; ORD-00700 cancelled not refunded −VND 797,240; ORD-00985 COD VND 1,723,585 |

How to read these figures:

- **Match rate.** It is strict: an order whose payout date has passed but which is still inside the one-business-day grace counts as not yet matched. It is not an exception and not a loss. MCH-018 has 5 such orders (3 POS, 2 WEB) and MCH-011 has 2. Without them the rate is 88.24% (45 of 51) for MCH-018 and 86.79% (46 of 53) for MCH-011. MCH-018 POS is then 100% (23 of 23), which is why it shows 88.46% with 0 exceptions.
- **Gateway fee.** The gateway card shows the fee on card, e-wallet and gateway QR payments only: 1.73% for MCH-018 (VND 61,405 on 3,559,000) and 1.50% for MCH-011 (VND 152,531 on 10,175,000). The channel table shows a different figure, the effective fee of the whole WEB channel (2.56% and 1.19%), which also covers COD carrier fees and fee-free VietQR and transfers. Compare these with EcomPay: domestic debit 0.7% plus VND 1,500 per transaction; international cards issued in Vietnam 1.4%–2.2% plus VND 2,500–3,000 per transaction and VND 700,000 a month (before VAT). The app card lists all of these costs. On settled card payments alone the shops pay 2.15% (MCH-018, 8 payments) and 2.20% (MCH-011, 3 payments). If all of these were domestic debit cards, EcomPay would cost about 1.28% and 0.93%, so it can be cheaper for domestic cards. Our advice is still to keep the current gateway for now: each shop had only one gateway error, and the VND 700,000 monthly fee for international cards alone is more than all the gateway fees of either shop in the data.
- **Prepaid QR.** Both shops already take some web payments by VietQR (MCH-018: 3 of 32 orders, MCH-011: 8 of 28). "Add prepaid QR" means offering it first to buyers who now choose COD. VietQR and transfers carry no fee in the shops' settlements today, while VietQR Pay is listed at 0.3%. The change pays off when it replaces COD (carrier fee 8.92% of settled COD sales for MCH-018, 2.55% for MCH-011) or removes manual matching, not when it replaces a free transfer that already matches.

More to look at in the app:

| What | Figures | Where |
|---|---|---|
| P3 Unmatched money (all 40 shops; MCH-018 and MCH-011 have none, MCH-005 has 2 cases) | 33 cases, 41 orders, +VND 7,419,000 | queue filter P3, "Chưa xác định"; no Overview tile counts it |
| Match rate, settlement time (Reports view) | MCH-018 80.36% (45 of 56), median 2 business days; MCH-011 83.64% (46 of 55), median 2 business days | Overview → "Báo cáo" (Reports) |
| Unresolved cases (MCH-018 / MCH-011) | 8 / 8 | same view |

Points worth noting:

- **MCH-018:** risk is concentrated in the WEB channel (8/8 exception cases, VND 1,853,890; two overdue COD cases top
  the queue). POS matches 88.46%, effective fee 0.77% versus 2.56% for WEB.
- **MCH-011:** the two customer-money cases are at the top even though their amounts are smaller than the VND 1,723,585 COD case — in line with the
  "customer money first" principle. Effective fees on marketplaces are high (SHOPEE 9.97%, TIKTOK 11.99%) versus WEB 1.19%;
  1 payout penalty line of VND 15,000 (ORD-00655).
- **Channel suggestions + VPBank option:** page 4 "Kênh thanh toán" (Payment channels) computes and ranks them from the
  shop's own figures (`api.channel_recommendations`). Re-run: `pytest tests/test_channels.py -q`.
  - **MCH-018, four suggestions:** #1 WEB, add prepaid QR (10 of 32 orders are COD, 2 not remitted) → VPBank
    MerchantQR; #2 WEB, keep the gateway (1 false payment success, gateway fee 1.73%), compared with VPBank EcomPay; #3 WEB,
    add per-order QR (2 manual transfers) → VPBank MerchantQR; #4 POS, keep (27 orders, effective fee 0.77%, no gateway
    error, late COD or manual transfer), compared with VPBank SoftPOS.
  - **MCH-011, five suggestions:** #1 WEB, add prepaid QR (5 of 28 orders are COD, 1 not remitted) → VPBank MerchantQR;
    #2 WEB, keep the gateway (1 double capture, gateway fee 1.50%), compared with VPBank EcomPay; #3 Shopee, keep
    (11 orders, effective fee 9.97%, 1 penalty); #4 TikTok Shop, keep (20 orders, effective fee 11.99%), both compared with VPBank
    MerchantQR for repeat buyers who order outside the marketplace; #5 WEB, add
    per-order QR (1 manual transfer) → VPBank MerchantQR.
  - **When the VPBank option is better** (written on each card): prepaid QR when buyers agree to pay in advance; EcomPay
    only when gateway errors repeat and its total fee, monthly upkeep included, is not higher than the gateway fee the shop pays now; per-order QR
    only if VPBank can issue a dynamic QR per order or a virtual account to the shop.
- **Channels we keep, and the closest VPBank service (Case §6.3).** Every channel of all 40 shops has a suggestion with a VPBank comparison in the app (151 suggestions, none without one). For the channels we keep, the app shows a short comparison and its condition; the table gives the full figures:

| Shop, channel | Our choice | Closest VPBank service | How it compares | When VPBank becomes the better choice |
|---|---|---|---|---|
| MCH-011, Shopee (11 orders) and TikTok Shop (20 orders) | Keep | MerchantQR (VietQR Pay) for orders the shop takes on its own website | List fee 0.3% before VAT, money almost in real time, against an effective fee of 9.97% (Shopee) and 11.99% (TikTok Shop) in the simulated data. Not like for like: the marketplace fee also pays for traffic and buyers, and MerchantQR cannot collect an order placed inside a marketplace | Repeat buyers order on the shop's own website and pay in advance |
| MCH-018, POS (27 orders) | Keep: 0 exceptions, effective fee 0.77% (VND 24,385 on VND 3,169,000 settled, of which VND 1,141,000 is fee-free VietQR; 1.20% on card, e-wallet and gateway QR alone; cash orders not included) | SoftPOS, or POS/SmartPOS | Domestic debit 0.7%, international cards issued in Vietnam 1.2%–2.2%, plus upkeep: SoftPOS VND 50,000 a month (waived from VND 100 million a month), POS 3G VND 160,000 or SmartPOS VND 200,000 a month (both waived from VND 60 million a month). At this volume one month of upkeep costs more than all POS fees in the data | Card sales reach the waiver level, or the current provider starts to pay late or make errors |

  VPBank fees: VPBank fee schedule published 24/07/2026, effective 01/08/2026, before VAT. MerchantQR speed: press, 04/09/2026. Payout time: POS of MCH-018 now has a median of 1.5 business days; T+1 business day for VPBank POS and SoftPOS is our assumption, as no VPBank page states it. Sources: BRD Appendix A, S1 and S3.

### 7.4 Edge cases

28 edge cases (31 orders) fixed by QA in `tests/oracle/edge_cases.yaml`. All match the engine (`Edge orders:
31/31`). E17, E21, E22 and E24 are marked `tentative`: the team's business analyst confirmed these rules on 19/12/2026,
the organisers have not (open questions Q04 and Q11 in `docs/business/qa_questions.md`, Vietnamese, internal).

To re-run the checks, use the commands below. The option `--report /tmp/run_summary.json` keeps the committed
`reports/run_summary.json` unchanged.

```bash
.venv/bin/python scripts/qa_signals.py --check
AI_MODE=off .venv/bin/python -m mra.cli run --all --report /tmp/run_summary.json
AI_MODE=off .venv/bin/python scripts/qa08_compare.py --report /tmp/run_summary.json
AI_MODE=off .venv/bin/python -m pytest tests/test_rules_payment.py tests/test_rules_fees_books.py \
  tests/test_rules_bank_cash_mkt.py tests/test_forecast.py tests/test_pipeline.py -q
```

| ID | Rule | Order | Expected (code, exposure, approvers) | Test |
|---|---|---|---|---|
| E01 | Holiday 02/09, GrabFood withholding | ORD-00029 | NONE, 0 | test_forecast, test_rules_payment |
| E02 | Grace over a weekend, refund not reversed in the books | ORD-00031 | REFUND_NOT_SYNCED, 0, 2 people | test_rules_fees_books |
| E03 | TikTok SLA of 3 business days | ORD-00032 | NONE, 0 | test_rules_payment |
| E04 | VNPAY SLA of 1 business day | ORD-00033 | NONE, 0 | test_rules_payment |
| E05 | Completed after cutoff time | ORD-00207 | SETTLEMENT_LATE, +237,360, 1 person | test_rules_payment |
| E06 | Ordered before cutoff time, completed after cutoff time | ORD-00782 | NONE, 0 | test_forecast, test_rules_payment |
| E07 | SLA 0, cut-off date = grace end date | ORD-02304 | IN_TRANSIT, 0 | test_pipeline, test_rules_payment |
| E08 | Large amount still within the deadline | ORD-02306 | IN_TRANSIT, 0 | test_pipeline, test_rules_payment |
| E09 | Last day of the old MoMo fee schedule, fee not booked | ORD-01193 | FEE_NOT_ACCRUED, 0, 2 people | test_rules_fees_books |
| E10 | International card route, fee matches | ORD-00049 | NONE, 0 | test_contracts, test_forecast |
| E11 | Card route cannot be determined | ORD-00223 | FEE_OVERCHARGE, +20,000, 1 person, needs review | test_rules_fees_books |
| E12 | Fee difference sensitive to card route | ORD-01267 | FEE_OVERCHARGE, +33,128, 1 person, needs review | test_rules_fees_books |
| E13 | COD payout on the cut-off date | ORD-02181 | IN_TRANSIT, 0 | test_pipeline |
| E14 | COD over 1 million still within the deadline | ORD-02190 | IN_TRANSIT, 0 | test_pipeline |
| E15 | COD grace over a weekend | ORD-02197 | IN_TRANSIT, 0 | test_pipeline |
| E16 | COD ordered at the weekend | ORD-02234 | IN_TRANSIT, 0 | test_pipeline |
| E17 | MoMo payment linked to the wrong order, completed on Sunday (tentative) | ORD-01482 / ORD-01483 | ORDER_MAPPING_ERROR, +1,918,000 / 0, 2+2 people | test_rules_bank_cash_mkt |
| E18 | Partial payment | ORD-00060 | PARTIAL_PAYMENT, +41,000, 1 + 2 people | test_forecast, test_rules_payment |
| E19 | Provider hold past the internal deadline | ORD-00380 | PROVIDER_HOLD, +60,329, 1 person | test_forecast, test_rules_payment |
| E20 | Cancelled order captured but not refunded | ORD-00700 | CANCEL_NOT_REFUNDED, −797,240, 1 + 2 people | test_rules_payment |
| E21 | VietQR payment linked to the wrong high-value order (tentative) | ORD-01236 / ORD-01237 | ORDER_MAPPING_ERROR, +4,884,000 / 0, 2+2 people | test_rules_bank_cash_mkt, test_linking |
| E22 | VNPAY payment linked to the wrong low-value order (tentative) | ORD-00408 / ORD-00409 | ORDER_MAPPING_ERROR, +125,000 / 0, 2+2 people | test_rules_bank_cash_mkt, test_linking |
| E23 | OMS reports paid but there is no real transaction | ORD-00010 | FALSE_PAYMENT_SUCCESS, +139,000, 1 + 2 people | test_rules_payment |
| E24 | Chargeback after a successful payout (tentative) | ORD-01219 | CHARGEBACK, +339,000, 1 + 2 people | test_rules_bank_cash_mkt |
| E25 | Strip whitespace from order ID when linking | ORD-00072 | NONE, 0 | test_rules_payment |
| E26 | Cash drawer shortage assigned to the day's largest cash order (organisers' reporting convention) | ORD-00104 | CASH_DRAWER_SHORT, +50,000, 1 + 2 people | test_rules_bank_cash_mkt |
| E27 | Payout netted for a penalty despite on-time delivery | ORD-00270 | PAYOUT_NETTING, +15,000, 1 person | test_rules_bank_cash_mkt |
| E28 | MoMo books the old fee after the schedule change date | ORD-01247 | STALE_FEE_SCHEDULE, 0, 2 people | test_rules_fees_books |

"1 + 2 people" means the case has two proposals: one needs 1 approver, the other needs 2 (usually a journal entry).

### 7.5 AI

**What the AI adds.** The rules engine sets the code and every amount. Code checks G1–G9 reject any AI answer that changes them. Claude reads the masked evidence, explains the case in plain Vietnamese, writes questions for the approver and drafts the claim or refund text. On the 35 saved cases Claude sent 4 cases to a person. The engine had already flagged 2 of them (card with unclear route). In the other 2 (ORD-00408/00409 and ORD-02056/02057) Claude saw that the masked payer matched the order the shop system had linked, said the pack holds no gateway order reference, and asked the approver to check it. The engine had already used that reference (`provider_order_ref`, the trusted source in the organisers' rules), but our evidence pack leaves the field out. So we count these 2 as careful questions caused by a gap in our pack, not as errors found in the engine. Adding this reference, together with the order's own channel reference (`channel_order_ref`, also missing from the pack), is the first AI fix planned for Round 3. Claude also wrote 24 questions for approvers on 14 cases. Code and amount equal the engine in 35 of 35 cases with 0 guardrail breaches. Each case had only one candidate code, so this is a safety check (the AI did not change the engine's result), not a measure of accuracy.

AI answers are saved for 35 of the 579 open cases (30 of 359 exceptions, 5 of 220 in transit), covering all 21 problem codes and 24 shops. Every other case shows the engine's result.

**Checks without a key:** `pytest tests/test_guardrails.py tests/test_ai_client.py tests/test_investigator.py
tests/test_evidence.py tests/test_masking.py -q` (mocks for refusal, timeout, `max_tokens`, broken JSON, PII leak,
wrong merchant, mismatched amount, "already done" wording). `tests/test_export_prompt_doc.py` checks the SHA256 in
`docs/PROMPT_ENGINEERING.md` against the real prompt files (English version:
[`docs/en/PROMPT_ENGINEERING.md`](docs/en/PROMPT_ENGINEERING.md)). The 14-case eval set (4 demo cases, 4 edge cases,
2 cases for each of the codes TRANSFER_UNMATCHED, ORDER_MAPPING_ERROR, FALSE_PAYMENT_SUCCESS) runs with
`python -m mra.cli ai --cases eval --mode live`, then `python scripts/ai_eval.py` generates `docs/ai_eval.md`
(whether the main code and amounts equal the engine's, G4/G5/G9 violations, cost). Result with Claude Opus 5.5
on 19/12/2026: 14/14 cases passed the guardrails with the engine's main code and amount unchanged, 0 G4/G5/G9 violations,
2 cases handed to a person, ~USD 1.21. The first run passed only 7/14: G3 mistook an account number for an amount
("Nợ 112 922.807 đ" (Dr 112 VND 922,807)) and the prompt did not yet forbid "thất thoát" (leakage) in negative sentences, "khách đã chuyển" (the customer has transferred),
or amounts taken from `records`. The G3 regex and the prompt were fixed and the same 14 cases re-run, so 14/14 is on
the very set used to fix the prompt.

**Holdout set:** the code picks one case per problem code that was never used to fix the prompt (21 cases, 14 codes
not in the eval set), run once with the locked prompt: `python -m mra.cli ai --cases holdout --mode live`
then `python scripts/ai_eval.py --cases holdout`. Result: the engine's main code and amount unchanged in all 21 cases, 0
G1–G9 violations, 2 cases handed to a person (card with unclear route, wrongly linked order pair), USD 1.84. Details and
limitations: [`docs/ai_eval_holdout.md`](docs/ai_eval_holdout.md) (Vietnamese), [`docs/ai_eval.md`](docs/ai_eval.md) (Vietnamese).

**AI asks for more evidence:** the AI may record up to 2 missing evidence layers
(`evidence_requests`). If the shop has new records in that layer, the system builds a round-2 pack only from the data
of that same shop and makes exactly one more call; with no new records there is no call (no extra cost).
The detail page states clearly that the conclusion came from round 2. On the supplied dataset the first pack already holds
every relevant record of each exception case. In 3 of the 35 saved cases Claude asked for more evidence, the app found no
new record, so no second call ran; round 2 is covered by tests only.

**AI summary for the shop owner:** a dedicated prompt `owner_summary_v3.md` (version `owner-v3`); the input is only the already
computed aggregate figures of one shop. Before saving and before showing, `ai/owner_summary.py` checks S1 every amount, and every order count
written as digits before "đơn" (orders), must appear in the input, with amounts written in full, S2 no wording as if already done, S3 no personal data exposed, S4 money in transit is not called
lost, S5 order IDs and record codes must be in the input, S6 no number of approvers stated (each proposal has its own
number, shown by the app on each proposal). If it fails, it is not saved; the UI uses a pre-written template
and shows "Lộc soạn theo mẫu" (written from a template by Lộc, the app's cat mascot) rather than calling it AI.

## 8. Assumptions and limitations

- **Partners are simulated.** Gateways, marketplaces, carriers and banks are only the organisers' simulated SQLite data,
  read once in read-only mode. There are no real APIs, and no claims or emails are sent.
- **No execution.** With enough approvers, a proposal only reaches the state "ready for manual execution outside the
  system". Refunds, claims and journal entries are done by people outside the system.
- **Fixed cut-off date** at end of 02/12/2026; sandbox calendar Mon–Fri, holiday 02/09/2026.
- **Provisional rules** (recorded in `docs/DECISIONS.md`, `docs/HANDOVER.md` §6, both Vietnamese):
  - wrongly linked order pair (ORDER_MAPPING_ERROR): one case for the whole pair, exposure on order A (E17, E21, E22);
  - the 7-day chargeback response deadline is an assumption; VPBank's own deadline is not confirmed (E24);
  - card with unknown route: FEE_OVERCHARGE on the domestic route, contractual net left blank as in the practice set,
    flagged for human review (4 orders);
  - FALSE_PAYMENT_SUCCESS also includes the 5 orders that only have a `failed` payment;
  - VAT split rounds down to match the dataset's books.
- **Verified revenue** includes only end-to-end matched orders (NONE), not capital contributions, deposit interest, or money
  in transit. There is only one consent purpose (sharing with the bank, simulated); the summary is not sent anywhere.
- **Simulated approvers** in `config/users.yaml`; there is no real sign-in.
- **Follow-up after approval:** a case is only "Đã đóng" (Closed) when the engine re-runs and no longer sees a difference; approval
  is not the same as done. An approved case shows as closed when a later data load matches it; this was tested with two loads
  on a late settlement. Duplicate-payment, card-dispute (`CHARGEBACK`) and cash-shortage
  (`CASH_DRAWER_SHORT`) cases stay in follow-up even after the refund or the books entry. Some other cases leave the list
  without showing as closed. Order pairs linked to the wrong payment (`ORDER_MAPPING_ERROR`) are checked as two
  separate orders once the books are corrected. An order whose refund was deducted on a settlement goes to a person as
  UNCLASSIFIED. No closing date is shown.
  Re-check date = the date the engine schedules, or if none, cut-off date + 7 business days
  (claims, refunds) or 1 day (fixing the books, investigation) — assumption `FOLLOW_UP_BUSINESS_DAYS`. Rejected
  proposals are left out; if every proposal is rejected, the case is not followed up. A
  "sắp hết hạn" (expiring soon) warning for card dispute claims when ≤ 3 days remain (`CHARGEBACK_WARN_DAYS`, assumption).
- **Bank credit check:** the comparison between a bank credit and the settlement net runs only for orders with no other
  signal. If an order already has a root cause code, a wrong credit amount is not reported separately.
- **Orders paid in parts:** not fully supported. The contract fee is computed from the first payment only, so an order
  settled in two or more parts can stay UNCLASSIFIED. If the first payment is less than the amount due and the payments
  together exceed it, the case goes to a person for a manual check, with no refund proposal. If the first payment already
  covers the amount due, every later payment is treated as surplus. A cancelled order paid in several
  parts also goes to a person, for the full amount paid. Check such orders by hand.
  The supplied dataset has no order paid in several successful parts.
- **Signals for the bank:** computed from the classified bank statement and the engine's cases. The card is for the
  shop's side only (shop owner or accountant); the bank RM screen does not show it. Owner top-ups are a source-of-funds signal; this is not an AML alert or a suspicion. Money of unknown source is
  an item for the shop owner to explain, not a conclusion. The package a bank receives with the owner's consent holds only
  the verified order count and the verified net amount (total and by month), with the shop ID, date, purpose, definition,
  consent ID and audit ID. It contains none of these signals.
- **Approver counts in the AI text:** the case page (not the API) hides an AI sentence whose approver count does not match the
  system, or does not say which task it is about, and says that it did so. This affects 5 of the 35 saved cases, including
  ORD-00373. Not all hidden sentences were wrong. The system's count for each proposal is shown next to the AI text and is
  the one that applies (ORD-00373: refund 1, books entry 2, fee claim 1). The API returns the saved text unfiltered.
- **AI:** `ai_cache/` holds results that passed the guardrails for 14 eval cases (including the 4 demo cases), 21 holdout cases and
  summaries for the 3 demo shops. Other cases in
  `AI_MODE=cache` show "Chưa có phân tích AI" (No AI analysis yet) with the rule evidence and proposals. With
  `AI_MODE=live` the app shows only cases already run live on that machine, so use `cache` for the demo. Changing the prompt or
  schema makes the old cache no longer match: re-run `python -m mra.cli ai --cases eval --mode live`.
  The 35-case eval is still a small sample (1 to 5 cases per problem code; 14 of the 21 codes have only one), see
  `docs/ai_eval.md` (Vietnamese), section "Kết luận và giới hạn" (Conclusions and limitations).
- **Data sent to the AI provider:** AI in live mode sends a masked, one-shop evidence pack to a provider outside Vietnam; the
  MVP holds simulated data only (BRD §6.4).
- **Channel suggestions:** transparent rules in `src/mra/recommend/channels.py`; the 20% COD threshold is a team
  assumption. VPBank fees and payout times come from dated public sources
  (`docs/business/vpbank_services.md`, Vietnamese), not from the sandbox contract fees.
- **Third-party resources:** Python libraries in `pyproject.toml` (pandas, Streamlit, pydantic,
  anthropic, PyYAML, python-dotenv, FastAPI, uvicorn; pytest, ruff, httpx for development); in `app/welcome/assets/`: Lucide
  icons (ISC), Be Vietnam Pro font (OFL), with licences in each folder. AI
  model: Claude (`claude-opus-5-5`) via the Anthropic API. VPBank fee schedule: dated public sources in
  `docs/business/vpbank_services.md`. Financial figures: `docs/en/financial_model.xlsx`
  (figures in sheet `Results`, method in sheet `Notes`).
  Video: the voice is an English AI voice (Kokoro 82M) generated on the team's computer; no online voice or subtitle service is used. Sound effects come from a Creative Commons Zero (CC0) library. Music: 'Fluxxwave' by Clovis Reyes, chosen by the team leader. The team has not bought a licence for it, so the video is for the judges only and must not be published. The quiet jazz under the demo was composed by the team and played with the instruments built into macOS. Fonts: Be Vietnam Pro (Open Font License).
- **Technical limitations:** one machine, SQLite, Streamlit. The HTTP API (FastAPI) uses the `X-Merchant-Id` header
  as a simulated scope, with no real authentication yet: run it only locally. The
  2,400-order dataset ran in under 1 second on the team's macOS computer, 2.4 seconds in a later run on the same computer, and 2.7–4.7 seconds on Windows. The time depends on the computer and its load; not yet tried with large data.

## 9. Submission

The submitted version is the tag `v1.0.0-round2`. To print its full commit hash:

```bash
git rev-parse "v1.0.0-round2^{commit}"
```

The same hash is in `Vua Cỏ Lau_Source Code.txt` in the submission package.

How to read the video: Claude Opus 5.5 wrote the AI texts before the recording and the app reads them from `ai_cache/`; no screen calls Claude. "Rules and AI agree" means the AI kept the rule's code; it had one candidate code, so this is not an independent check. "Misses none" means every one of the 2,400 orders got a result; the rules engine flags 4 cases for human review (card with unclear route). These are not the same 4 cases that Claude sent to a person in 7.5; 2 are in both lists.

The video was recorded on commit 1045c13. After it, the case page and the approvals page got a new layout, the channels page compares every channel with VPBank, a phone menu was added and review findings were fixed; the four situations, their amounts and their approval steps are the same. The changes can be seen with `git diff --stat 1045c13 v1.0.0-round2`. The screenshots in the Wireframe show the submitted layout. The voice says "the exact build we submitted"; it means commit 1045c13, and the submitted tag is newer.

The committed `reports/run_summary.json` was generated at commit 410e2ae on 13/12/2026 and kept as the reference. Running `make pipeline` on the submitted commit gives the same counts and amounts; only `generated_at`, `commit` and the run time change.
