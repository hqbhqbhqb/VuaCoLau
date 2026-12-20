# Demo video script · Round 2 (English voiceover)

Team Vua Cỏ Lau · Topic 2 AI Merchant Revenue Assurance Agent. Target length **4:45** (the brief allows
3–5 minutes including the opening and the ending). English translation of `docs/video_script.md`, re-timed
for a 25-second motion trailer at the start. Every figure comes from README §7.2 (QA oracle),
`reports/run_summary.json` and the app screens at commit `114bb93`. Do not add new figures.

## How the video is made

- **0:00–0:25 and 4:30–4:45** are motion graphics built locally (HyperFrames). Everything in between is a
  **real screen recording of the app** run from the submission tag. Waiting for pages to load may be sped up
  (shown with a "×N" badge); nothing that changes a result is cut [BTC notice 12/12].
- **Voiceover:** an English AI voice generated on our own machine (Voicebox). No competition data is sent
  to any outside service. **Subtitles:** English, burned in, timed from the voiceover.
- The app UI stays in Vietnamese; on-screen labels add the English meaning where useful.

## Recording notes (VID-02, Hiếu)

- Record from the **submission tag** (`v1.0.0-round2`). If the tag is not `114bb93`, re-check the screens
  below. Amounts and dates must not change, because the oracle locks them.
- `make install && make setup && make pipeline`, then `AI_MODE=cache make run`. Turn off system
  notifications, do not open `.env`, never record a terminal that shows an API key.
- **No sound needed.** Record at 1920×1080, 30 fps. Move the mouse slowly, pause 1–2 seconds on every
  screen that shows an amount. **One file per row** of the table below, named by its start time
  (e.g. `0115_ORD-00047.mov`). Extra seconds are fine; the editor trims.
- **PII:** the app shows only order IDs, shop IDs and amounts. Do not open raw CSV files, do not zoom into
  name or phone columns.
- **AI:** since #69 `ai_cache/` holds guardrail-checked results for the 4 demo cases, so the case screen shows
  "Phân tích AI" (AI analysis) next to "Kết luận hệ thống" (System conclusion). If a screen says
  "Chưa có phân tích AI", call the draft a "rule-based draft" and **never call it an AI result**.
- Approvers are simulated users in `config/users.yaml`; switch with **Đổi phiên** (Switch session).

## Script

| Time | Screen / action | Voiceover |
|---|---|---|
| 0:00–0:25 | **Motion trailer** (no recording): two identical lines "VNPAY · 931,000 đ" at 11:12:56 and 11:15:56; one bank credit of 1,845,614 đ; MRA logo; the message line. | "A customer was charged twice. Nine hundred thirty-one thousand dong, three minutes apart. The bank received both payments, and nobody noticed. Until now. Merchant Revenue Assurance Agent: know when to claim money, when to pay the customer back, and when to simply wait." |
| 0:25–0:37 | Terminal: `git describe --tags --always` and `git rev-parse --short HEAD`. Cut to the app welcome page, zoom into the footer `MRA v1.0.0 · <hash> · AI_MODE=cache`. | "This is the exact build we submitted. The commit hash in the app matches the one in the repository." |
| 0:37–0:57 | Welcome page: four roles, Shop owner, Accountant, Bank RM, Approver. Choose **Chủ shop** (Shop owner), type `MCH-018`, click **Vào làm việc** (Start). | "Household businesses sell through the web, POS and cash on delivery. Money arrives from many places, each with its own schedule and fees. The system checks all 2,400 orders in the dataset, misses none, and sorts every mismatch into one of four kinds." |
| 0:57–1:15 | MCH-018 Overview: the Lộc panel opens **AI tóm tắt** (AI summary). Four tiles: **Customer money 0 đ**, **Money at risk 1,853,890 đ (7 cases)**, **Books to fix 1 case**, **Money in transit 1,511,869 đ (6 cases)**. Point at the line about 80,000,000 đ capital and 235,000 đ deposit interest set aside. | "This shop holds no customer money. 1.85 million is at risk and 1.5 million is on its way, while capital and bank interest are kept apart from sales. Claude writes the summary, but every amount and order ID is checked against the system before it shows." |
| 1:15–2:00 | Exceptions → open **ORD-00047** (P2, 78 days overdue, +418,460 đ). Case detail: the path of the money (J&T collected 436,000, fee 17,540, delivered 03/09, no settlement, no bank credit), "payout 14/09/2026 · grace ends 15/09/2026", the evidence list, and the AI analysis next to the system conclusion. | "Case one: claim. J&T delivered on the third of September and collected 436,000 dong. Under the contract it was due on the fourteenth, with grace until the fifteenth. By the cut-off date nothing had arrived: 78 days overdue. After the carrier's fee of 17,540, the amount to claim is 418,460 dong. Every figure points back to a source record, and the AI explanation cites the same evidence." |
| 2:00–2:20 | Scroll to the proposal **Claim → J&T Express · 418,460 đ · 1 approver · no books change**, open the claim draft. **Đổi phiên** → **Người duyệt** (Approver), shipping team → pick a name (e.g. **Ops vận chuyển 1**) → **Duyệt** (Approve). Status becomes ready for manual action; the case shows **Đang theo dõi … Kiểm lại ngày 11/12/2026** (Tracking, re-check 11/12/2026). | "The system drafts the claim with the waybill number. It is under one million and changes no books, so one named approver is enough. After approval the app sends nothing. A person files the claim outside the system, and the case stays open until the money arrives." |
| 2:20–2:42 | Back to MCH-018 **Ngoại lệ** (Exceptions), turn on **Hiện tiền đang về** (Show money in transit), open **ORD-02186**: IN_TRANSIT 120,990 đ, P5, 0 days overdue, "Kiểm lại 04/12/2026", "Không cần hành động" (No action needed). | "Case two: wait. A GHTK order placed on Saturday night, the twenty-first of November. The money is due on the second of December, with grace until the third. Today is the cut-off date, so it is not late. 120,990 dong is in transit, not lost. Nobody gets chased; the system simply re-checks on the fourth." |
| 2:42–3:20 | **Đổi phiên** → **Kế toán** (Accountant), `MCH-011`. Overview: **Customer money 1,720,047 đ (2 cases)**, first P1 in the queue **ORD-00373 −922,807**. Open the case: two VNPAY payments of 931,000 đ three minutes apart, both in STL-00203, bank credit 1,845,614 đ. Three proposals: **Refund 931,000 (1 approver)**, **Books fix 931,000 (2 approvers, books change)**, **Claim VNPAY fee 8,193 (1 approver)**. | "Case three: pay the customer back, and it always comes first. A customer was charged 931,000 dong twice through VNPAY, three minutes apart. The bank received both, so the shop is holding 922,807 dong of customer money. The system proposes refunding the later charge to the original source, a suspense journal entry, and claiming the 8,193 fee back from VNPAY." |
| 3:20–3:58 | **Đổi phiên** → **Chủ shop**, `MCH-005`. Exceptions → **ORD-01319** "P3 · bank credit not linked to an order". Detail: PAY-001320 pending 178,000 đ, BNK-000234 178,000 đ on 19/10, one candidate (same shop, exact amount, 19/10–22/10/2026). Proposal **Books fix → shop accountant · 178,000 đ · 2 approvers · books change** (Debit 112 / Credit 131). Step 1: **Người duyệt**, bank reconciliation team → **Đối soát ngân hàng 1** approves. Step 2: **Chủ shop MCH-005** approves. Show that the step-2 name list no longer contains the step-1 approver. | "Case four: match. A customer transferred 178,000 dong without a memo, so the money arrived but the order stayed open. Same shop, exact amount, within three business days: only one candidate. The system proposes linking the payment to the order instead of asking the customer to pay again. Because the books change, two different people must approve. One person cannot approve twice." |
| 3:58–4:18 | Still MCH-005 → **Chia sẻ** (Sharing permissions): label **Chưa cấp quyền** (Not granted). Pick **Chủ shop MCH-005** as the consenting person, tick consent → **Ghi nhận đồng ý** (Record consent) → label **Đã cấp quyền** (Granted), **Thu hồi quyền** (Withdraw) appears. Click **Chuẩn bị gói chia sẻ (mô phỏng)** (Prepare sharing pack, simulated) → verified revenue and matched order count. Click **Nhật ký** (Log) → the two consent and sharing rows. | "Verified revenue can help a shop borrow, but only with the owner's consent. Without it, sharing stays locked. Consent has a clear purpose, is logged, and can be withdrawn at any time. The bank sees totals only, never single orders or customer details." |
| 4:18–4:30 | **Đổi phiên** → **Chủ shop** `MCH-018` → **Kênh thanh toán** (Payment channels): Website 32 orders, effective fee 2.56%, error rate 25%; POS 27 orders, 0.77%. Open **Ưu tiên 1 · Bổ sung · WEB** → **VPBank · MerchantQR (VietQR Pay)**, point at the fee-source label dated 24/07/2026. | "Finally, which channels fit the shop. Ten of 32 web orders are cash on delivery, so the suggestion is a prepaid QR, with a dated fee source." |
| 4:30–4:45 | **Motion ending** (no recording): four money tiles, the message line, team name, repository link, commit hash. | "AI reads and proposes. Rules compute the money. People approve and act. We are Vua Cỏ Lau. Thank you." |

## Editor notes

- Compared with the Vietnamese script, the optional rejection scene (3:05–3:20) is dropped to make room for
  the trailer. If the cut runs long, shorten the MCH-018 overview and the channels scene first.
- The Lộc panel on MCH-018, MCH-011 and MCH-005 opens an **AI summary** read from `ai_cache/owner_summary/`.
  Other shops show a template summary marked "Lộc soạn theo mẫu": never call that AI.
- To check figures before recording: `.venv/bin/python -m mra.cli case ORD-00047 --merchant MCH-018` (and the
  same for ORD-00373/MCH-011, ORD-02186/MCH-018, ORD-01319/MCH-005); `make oracle` must pass.
