# BRD · Merchant Revenue Assurance Agent · Vua Cỏ Lau

Hack4Biz Season 1 · Round 2 · Topic 2 (Case by VPBank)

| Item | Content |
|---|---|
| Version | v1.0, matches tag `v1.0.0-round2` |
| Authors / reviewers | Minh (BA), Duy (PO) / Bảo, Hiếu (test column in §9) |
| Data cut-off date | end of 02/12/2026, Vietnam time |

**Source labels.** Every number carries exactly one label:

- **[Market Lxx]**: dated external source; Lxx is the row code in `docs/business/research_log.xlsx` (Appendix A).
- **[Dataset]**: figure aggregated from `reports/run_summary.json`. Describes only the competition dataset, **not** market evidence.
- **[Case]**: the Round 2 Case brief, Appendix A or B.
- **[VPBank expert 14/12]**: point made by the VPBank speaker at Workshop #2 (`docs/business/workshop2_notes.md`); not yet in the clarifications log.
- **[Assumption]**: set by the team, with a reason.

---

**Short on time?** Read the Summary, §1.2 (segment), §5 (rules and parameters), §7 (metrics and benefits) and §9 (traceability).

## Summary

Household business owners sell across many channels but do not know **how much money each order should bring in, and on what date**. Mismatches are found late. Money in transit is mistaken for lost money.

The product does three things:

1. Computes the net amount and payout date of **every order** according to the contract.
2. Compares this with the money actually received; shows which orders have a problem, the cause, the amount, and who handles it.
3. Proposes the action to take, with evidence. A named approver decides.

**Message:** know when to claim money, when to pay money back to the customer, and when to simply wait.

The rules engine computes amounts and dates. AI only explains and drafts. The system never moves money and never edits the books on its own. This is **phase 1: read-only and proposals** [VPBank expert 14/12].

---

## 1. Market, segment, problem

### 1.1 Market context

| Topic | Figures | Source · confidence |
|---|---|---|
| Household businesses | About 2.56 million household and individual businesses have revenue under VND 1 billion a year, the 2026 tax-free line (Ministry of Finance calculation, Government News, 28/11/2026). In tax data for the first half of 2026, about 80% were at or below the line and about 20% above it (Ministry of Finance, cited by Tiền Phong, 29/07/2026). The figure "more than 5 million households" (VCCI, 12/04/2025) names no publishing authority and is only an upper bound | [Market L24, L26] medium · [L02] low |
| Enterprises | In 2025 the number of operating enterprises exceeded 1 million (National Statistics Office, 12/01/2026); nearly 98% are small and medium enterprises (VCCI, 28/02/2025, end-2024 figure) | [Market L04] high · [L03] medium |
| Online sales | E-commerce reached USD 25 billion GMV in 2025, up 17% (e-Conomy SEA, cited by VIR, 26/11/2025). The Ministry of Industry and Trade estimates USD 31 billion, about 10% of total retail sales (VnEconomy, 18/12/2025). The two figures differ in scope and must not be added | [Market L05, L06] medium |
| Fast QR growth | 2021–2025 QR transactions grew on average 106.24%/year in volume and 128.15%/year in value (Banking Review, 02/02/2026). In 2025 QR volume grew nearly 51% versus 2024 (SGGP, 02/02/2026) | [Market L13] high · [L14] medium |
| VietQR | First 10 months of 2025: VietQR grew more than 52% in volume and 85% in value; nearly 90 million accounts have scanned VietQR (NAPAS, 21/11/2025) | [Market L16] high |
| Many wallets, many gateways | 53 payment intermediaries, of which 49 are e-wallets (29/10/2025) | [Market L15] medium |
| COD | 35% of buyers preferred COD most in 2025 (TGM Research, 23/06/2025; a "preference" rate). The COD share is used only as a range: about 67% (PCMI 2024) to over 80% (Allied 2022); returns 15–20% | [Market L17] medium · [L18, L19] low–medium |
| Tax 2026 | Presumptive (lump-sum) tax abolished from 01/01/2026. Decree 141/2026/NĐ-CP of 29/04/2026 raised the tax-free revenue line from VND 500 million to VND 1 billion a year, applied from 01/01/2026. Households above the line declare and pay tax and must use e-invoices. Households at or below it pay no VAT or personal income tax, but must notify the tax office of their 2026 revenue by 31/01/2027, with all sales channels added together | [Market L23] high · [L07, L24, L25] medium |
| Personal data | Personal Data Protection Law 91/2025/QH15 and Decree 356/2025/NĐ-CP effective 01/01/2026. Fines: up to 5% of the previous year's revenue for breaking cross-border transfer rules, up to VND 3 billion for other violations (Law 91/2025, Article 8). Decree 330/2026, in force since 19/08/2026, sets the detailed fines. Financial transaction history is sensitive data; consent must be explicit and verifiable; withdrawal of consent: respond within 2 working days | [Market L10, L11, L12, L28] medium |

**Key point.** Money arriving via QR and bank transfer is growing very fast. COD is still large. From 2026 every household business must know its real revenue across all channels: to declare tax above VND 1 billion a year, or to notify revenue at or below it. All three raise the need for order-level reconciliation.

### 1.2 Target segment and channels

**Segment:** household businesses and micro and small merchants selling across multiple channels, **without a dedicated accountant** (ADR-002). The Case states this group needs "simple, trustworthy checks without accounting staff" [Case p.2 §3].

**Core user:** a household business or small shop that sells on several channels and has no accountant; the owner does the reconciliation. The 2.56 million tax-exempt businesses are market context, not this user: the financial model assumes 600 orders a month in Base, about VND 3.8 billion of sales a year at the dataset's average household order of VND 525,000, which is above the tax-free line. No public count of such shops exists. Team estimate: about 0.6 to 0.7 million household businesses above VND 1 billion [Assumption, from L24–L26]. We interviewed no shop owner; a pilot must confirm the profile.

**Target channels:** COD and bank transfer/QR. Reasons:

- QR/bank transfer is growing fastest, so more and more money arrives without an order ID [Market L13, L16].
- COD money sits with the carrier and is protected only by contract [Market L17, L19]; [Case p.10].
- From 2026 households must declare or notify one revenue total for all channels. The tax authority tells multi-channel sellers to check cancelled orders, returned goods and tax already withheld by marketplaces [Market L25].
- Household businesses care about two things: earning more and getting tax right [VPBank expert 14/12].
- Owners worry most about transparency and operations; many do not know where to start tracking cash flow [Market L22, low confidence].

**The segment does not narrow the engine.** The engine still runs 22 codes on 2,400 orders from 40 merchants (ADR-001).

**Observations from the dataset** [Dataset], for illustration only: 25 unremitted COD waybills were overdue at 02/12; 25 bank transfers were not linked to any order. The Case notes that exceptions in the dataset are intentionally denser than in reality [Case p.2 §4].

### 1.3 Problems

This table is the root of the traceability in §9.

| Code | Problem | Basis |
|---|---|---|
| P1 | Not knowing how much each order should bring in, or on what date. Fees change by effective date; each channel has its own payout schedule | [Case p.9 stage 3]; [Market L21] |
| P2 | Mismatches found late; money in transit mistaken for lost money | [Case p.9 stage 4] |
| P3 | Shop holds customer money (double capture, cancellation not refunded); may become a complaint | [Case p.11] |
| P4 | Money arrives without an order ID; COD held or paid late by the carrier; manual matching takes time | [Case p.9–10]; [Market L20, L21] |
| P5 | Unclear who handles it; evidence gathered by hand; cases closed before the money is recovered | [Case p.9–10 stages 5–7] |
| P6 | Buyer data and cash flow are sensitive data; sharing with the bank requires consent | [Market L11, L12]; [Case p.4 §6.4] |
| P7 | Choice of collection channel not based on actual fees, payout speed, or error rate | [Case p.4 §6.2–6.3] |

**Strength of the evidence.** P2, P3 and P5 rest on the Case only. P1 (L21) and P4 (L20, L21) also have vendor and press sources of low confidence. We found no public figure for how often, or how much, such shops lose. The pilot in §7.1 is meant to measure it.

**Problem statement.** Multi-channel household businesses lose money without knowing it, because no one pre-computes the correct contractual amount and date for each order. When they see a mismatch, they do not know whether it is a delay, a loss, customer money or a books error, and they do not know who must handle it.

### 1.4 Alternatives today

| Alternative | What it says it does (dated source) | What the pages we read do not mention |
|---|---|---|
| Excel, weekly or monthly | Free and familiar [Case p.9] | n/a (not a vendor page) |
| Sapo | Reconciliation slips for Shopee, TikTok Shop and Lazada; shipping reconciliation; warnings of COD and shipping-fee differences per order (Sapo, 31/03/2025, 25/06/2025, 03/12/2025; Sapo Express, undated) [Market L29] | Recalculating the fee from the shop's signed contract; matching to the bank statement line. The COD guide tells the shop to check the bank statement itself (14/08/2026) [L21] |
| Sapo with VietQR Pro | A dedicated QR code for each order; the order is marked paid automatically after the customer scans it and pays. The shop must first connect a bank that supports it (page last updated 31/03/2025) [Market L33] | COD, marketplace payouts, books. Our reading: it helps new QR payments, not money that already arrived without an order ID |
| SePay, virtual account per order | One virtual account per order; SePay says it accepts only the exact amount and matches the order automatically, but the bank table on the same page lists partial payment for BIDV and VietinBank. VPBank is not in that table (undated page) [Market L34] | COD, marketplace payouts, books. Our reading: it helps new transfers only |
| MISA eShop | Reconciles COD, marketplace payouts and fees; for Lazada and Sendo orders the shop presses "Collect COD" after it receives the money (17/03/2025; 29/04/2026) [Market L30] | Matching to the bank statement line; when to wait |
| GHTK statement | E-mails a COD statement; payout 3 times a week by default; "Tra soát đối soát" request in the app (06/10/2025) [Market L31] | Covers its own deliveries; the shop is told to compare it with the bank account itself |
| VPBank Shop Thịnh Vượng Pro | Real-time reconciliation with the VPBank account, income by channel, tax filing (02/07/2026) [Market L32] | COD, carriers, marketplaces, gateway settlement, refunds |

Our difference: one check per order across contract, payment, settlement, bank and books, which also says when to wait and when to pay the customer back. Vendor pages are marketing material; we read them on 23/12/2026 and did not test the products.

Proposed position [Assumption]: MRA is a possible add-on to Shop Thịnh Vượng Pro, not a competitor. No agreement with VPBank exists.

---

## 2. Stakeholders and needs

| Stakeholder | Role in the app | Needs | How the app meets them |
|---|---|---|---|
| **Household owner / shop owner** | `owner` · sees every screen of their own shop · step-2 approval · records consent | Know the money sold and the money received; which actions are needed; simple checks | "Tổng quan" (Overview) with 4 money tiles; priority queue; plain-language explanations; only the shop owner records or withdraws consent |
| **Accountant / outsourced accountant** | `accountant` · sees every screen · step-2 approval | Reconcile many channels; fix the books; prepare claims | "Đường đi của tiền" (Money path) strip (Order → Payment → Settlement → Statement → Books); balanced Debit/Credit journal entry drafts; claim drafts with evidence |
| **Operations teams** (payment operations, shipping, marketplaces; bank reconciliation; store finance; store management) | `approver` · picks 1 team · step-1 approval, only for their own team's proposals | Know which cases are theirs, whom to claim from, how much, with what evidence | Each case has an owning team, recipient, amount, re-check date; the "Phê duyệt" (Approvals) screen filters by team |
| **VPBank relationship manager (RM)** | `bank_rm` · view only, no approval | Understand collection problems; suggest services; trustworthy revenue figures for credit limit assessment | Sees verified revenue **only while** the shop owner's consent is active; cannot open order details. The package holds only the verified order count and the verified net amount (total and by month), with the shop ID, date, purpose, definition, consent ID and audit ID. The MVP covers only the revenue need: collection problems, channel suggestions and the "Tín hiệu cho ngân hàng" (Signals for the bank) card stay on the shop's own screens |
| **Payment gateways, carriers, marketplaces** | **Recipients** of proposals; do not use the app | Accurate claims with evidence and masked buyer data | Claim drafts state the contractual amount, due date, transaction ID; buyer names masked |
| **VPBank (institution)** | Product owner | CASA, lending basis, cross-selling; lower processing time and cost to serve [Case p.10] | See §7.3 |

**Who approves in a shop with no staff?** In the MVP the operations teams are simulated roles taken from the `default_owner` column of `root_causes.csv`, and the same simulated users serve every shop (`config/users.yaml`). The shop owner can be approver 2 but not approver 1. For a shop without staff we assume an outsourced accountant or a VPBank merchant-services desk takes step 1, and the owner takes step 2 when two approvers are needed. A VPBank desk is not in the cost model: if it reviewed every Base case it would need about 82 FTE in year 3 (1,077 cases × 5 minutes × 1,600 shops ÷ 1,760 hours). A lighter option to agree for the pilot: the owner gives the single approval for proposals up to VND 1,000,000 that do not change the books, which still meets Case §6.4; this needs a small code change. This is a known limit for household businesses: VPBank asked for a light approval process for small customers [VPBank expert 14/12]. Who staffs step 1 must be agreed with VPBank before a pilot [Assumption].

---

## 3. Solution and flow

### 3.1 Principles

1. **The rules engine computes amounts and dates:** contractual net, payout date, root cause code, exposure, number of approvers. Money is integer VND.
2. **AI only explains and proposes.** Claude (`claude-opus-5-5`) reads the masked evidence pack, explains, and drafts. AI does not change amounts, dates or the number of approvers.
3. **The approver decides.** Every proposal needs one named person. A second person, different from the first, is needed when the amount is **greater than** VND 1,000,000 or the books are edited [Case p.4 §6.4].
4. **No execution.** Once enough approvers have signed off, the status is `ready_manual`: "Sẵn sàng thực hiện thủ công ngoài hệ thống" (Ready for manual execution outside the system).
5. **Customer money first** (P1). **Money in transit is not lost money**: IN_TRANSIT only has a re-check date.
6. **Consent before sharing** verified revenue with the bank; stop immediately on withdrawal.
7. **Fee schedules are data with effective dates**, not part of the prompt [VPBank expert 14/12].

### 3.2 As-Is and To-Be

The MVP covers stages 3–7; stages 1–2 feed simulated data; stage 8 is on the roadmap [Case p.9]. The detailed diagram is in the Business Flow deliverable.

| Stage | As-Is | To-Be | AI | People |
|---|---|---|---|---|
| 1–2. Sell, collect, close the day | Each channel has its own books, order ID, payout schedule | Data loaded read-only (simulated integration) | — | Unchanged |
| 3. Reconciliation | Excel weekly/monthly; aggregated payouts without order detail | Engine computes net and date for **every order**; links order ↔ payment ↔ settlement ↔ statement ↔ books | — | — |
| 4. Detect mismatches | Late; money in transit mistaken for lost money | 1 primary code per order; IN_TRANSIT separated from exceptions | — | View the queue |
| 5. Find the cause | Phone calls, messages; done from memory | Evidence chain, code, exposure, owning team | **Reads**, explains, raises questions | Review evidence |
| 6. Resolve | Email, Zalo; unclear who does it | Proposal: claim / refund / journal entry / wait, with recipient and draft | **Proposes**, drafts; guardrails check | **Approves by name**, then acts manually |
| 7. Follow up, close | Closed before the money is recovered | Re-check date; audit links evidence and approvers | — | Re-check by date |
| 8. Reporting, tax | Books mismatched with money → wrong revenue, wrong VAT | Roadmap: verified revenue with consent | — | Records consent |

The AI lane has only "read" and "propose" arrows. "Execute" arrows start only from the people lane; in the MVP "execute" means the approved action is recorded and tracked, no money moves.

### 3.3 Flow of one case

```
Read-only data → forecast → evaluate (22 codes, 1 primary code/order) → recommend
 → evidence.build_pack (only records of the session's merchant, PII masked)
 → AI (AI_MODE live | cache | off) → guardrails G1–G9
 → UI: engine conclusion and AI explanation on the same page
 → step-1 approval (owning team) → [> VND 1,000,000 or books edited] step-2 approval
 → ready_manual + audit row → a person executes outside the system
```

AI error or blocked → the engine's result is shown with the note "Chưa có phân tích AI" (No AI analysis yet). AI disagrees with the engine → both are shown, the engine's result stays the default and a warning is shown (`docs/en/PROMPT_ENGINEERING.md` §7).

---

## 4. Requirements

### 4.1 Functional requirements

"Done" = code and tests in tag `v1.0.0-round2`; #n is a pull request in the repository.

| ID | Requirement | Priority | Problem | Status |
|---|---|---|---|---|
| BR-01 | Contractual net and payout date for **every** order per Appendix A | Must | P1 | Done |
| BR-02 | Detect mismatches between order, payment, settlement, statement, books | Must | P2, P4 | Done |
| BR-03 | Separate money in transit from lost money; IN_TRANSIT has no action | Must | P2 | Done |
| BR-04 | Each order has exactly 1 primary code, positive/negative exposure, owning team | Must | P2, P5 | Done |
| BR-05 | Customer money at the top of the queue | Must | P3 | Done |
| BR-06 | Each exception has a proportionate action, recipient, evidence, re-check date | Must | P4, P5 | Done |
| BR-07 | Named approval; second person when > VND 1,000,000 or books edited; the person who edited the draft cannot approve | Must | P5 | Done |
| BR-08 | Audit links findings and actions to source records and approvers | Must | P5 | Done: "Chi tiết ca" (Case detail) screen + "Nhật ký hoạt động" (Activity log) screen `6_Audit.py` (#54) |
| BR-09 | Record the shop owner's consent before verified revenue is used | Must | P6 | Done: API, RM screen, "Quyền chia sẻ" (Sharing permissions) screen `7_Dong_y.py` for the shop owner (#54) |
| BR-10 | Mask PII in prompts, logs, cache, video; isolate by merchant | Must | P6 | Done |
| BR-11 | Channel suggestions: add, keep or switch, with the reason from the shop's own orders and a VPBank comparison on every card; on marketplace cards it is for repeat buyers who order outside the marketplace. The app never proposes to drop a channel | Must | P7 | Done: proposals computed from the shop's own figures (#55) |
| BR-12 | AI explains and drafts under guardrails; fallback templates when AI fails | Must | P5 | Done |
| BR-13 | KPIs by merchant × channel: match rate, deductions, effective fee, payout speed, unresolved difference, exposure, aging; separate non-revenue money | Must | P1, P7 | Done |
| BR-14 | Classify non-revenue statement lines; mark owner top-ups as a source-of-funds signal; this is not an AML alert or a suspicion [Case p.11] | Should | P6 | Done |
| BR-15 | Track chargeback response deadlines | Should | P5 | Done (the number of days is [Assumption]) |
| BR-16 | Reason required on rejection | Should | P5 | Done (#54) |
| BR-17 | Show related operations tickets on Case detail, warn against creating a duplicate claim | Could | P5 | Done (#73) |
| BR-18 | AI requests up to 2 more evidence layers from the same store and runs one more pass | Could | P5 | Done (#74), proven by tests only: on the supplied dataset the first pack already holds every relevant record, so the second pass is never triggered |
| BR-19 | "Tín hiệu cho ngân hàng" (Signals for the bank) card on Overview, for the shop owner and accountant; not part of the consent package yet | Could | P6 | Done (#75) |
| BR-20 | Track cases after approval until the engine no longer sees a mismatch; card dispute deadline on the case | Could | P5 | Done (#76) |
| BR-21 | AI summary for the shop owner, checking amounts, order IDs and wording before display | Could | P1 | Done (#78) |
| BR-22 | HTTP layer (FastAPI) wrapping `mra.api` for future integration | Could | — | Done (#77, #79) |

### 4.2 Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 · Merchant isolation | Every business function in `api` takes `merchant_id` (helpers such as `merchant_ids()`, which lists shop IDs only, do not); wrong merchant → `ScopeError`. Records of other merchants never reach screens, evidence packs or proposals. Session scope cannot be changed via URL |
| NFR-02 · PII masking | Buyer names become stable per-merchant tokens (`KH-XXXX`); phone numbers, e-mails and account numbers are partly hidden (for example `097***866`, `****1234`) before being sent to the model, logged or cached. Masking covers buyer name, phone, e-mail and account numbers; order and payment IDs stay because the evidence chain needs them. Approval comments are masked before they are stored (emails and runs of 9 or more digits become `[đã ẩn]`, hidden). Screens show the masked values too |
| NFR-03 · AI_MODE | `live` / `cache` / `off`, default `cache`. Only `live` calls the network. Amounts and dates do not depend on AI |
| NFR-04 · Audit | Approve, reject, draft edit, record/withdraw consent, revenue sharing each write one row: person, timestamp, case ID, source record ID |
| NFR-05 · No execution | No function moves money, sends claims or posts to the books. Wording such as "refunded", "sent"… in AI drafts is replaced (G4) |
| NFR-06 · Integer money | Every amount is `int` VND; fees rounded half up; floats rejected |
| NFR-07 · Reproducibility | Reordering rows does not change the result. Rules do not rely on description text, identifiers or row order [Case p.7] |
| NFR-08 · Performance | 2,400 orders in under 60 seconds (measured: 0.85 seconds on macOS at `v1.0.0-rc1`, `docs/qa/QA-11.md`; 2.7–4.7 seconds on Windows in an earlier run, `docs/qa/QA-10.md`) |
| NFR-09 · Versioning | `run_summary.json` records the commit hash. The video was recorded on commit 1045c13. After it, the case page and the approvals page got a new layout, the channels page compares every channel with VPBank, a phone menu was added and review findings were fixed; the four situations, their amounts and their approval steps are the same. The changes can be seen with `git diff --stat 1045c13 v1.0.0-round2`. The screenshots in the Wireframe show the submitted layout. The committed `reports/run_summary.json` was generated at commit 410e2ae on 13/12/2026 and kept as the reference. Running `make pipeline` on the submitted commit gives the same counts and amounts; only `generated_at`, `commit` and the run time change. |
| NFR-10 · Confidential data | Never commit `data/`, `*.sqlite`, `*.zip`, `.env`, `reports/*.csv` |

---

## 5. Rules and parameters

Values are taken exactly from `src/mra/config.py`, `src/mra/recommend/channels.py` and `docs/METHOD.md` §2 in tag `v1.0.0-round2`. The [Dataset] label here applies only to the engine, not to market figures.

### 5.1 Contract and payout date rules (METHOD §1)

| # | Rule |
|---|---|
| R1 | Applicable contract: same merchant, provider, method, and `effective_from ≤ transaction date ≤ effective_to` (blank = still in force). Transaction date in Vietnam time |
| R2 | Fee = `(amount × bps + 5000) // 10000`. Processing fee = gateway fee + fixed fee + platform payment fee. Commission and withholding are calculated on `seller_basis_vnd` |
| R3 | Net = seller_basis + platform-funded discount + customer-paid shipping − processing fee − commission − withholding − shop-paid shipping |
| R4 | Cards with CARD_DOM / CARD_INT rails: pick the rail whose fee equals the fee actually charged. No match → domestic rail as the reference figure, contractual net left blank (§5.4), date still calculated, sent to a reviewer |
| R5 | Business days: Monday–Friday, excluding 02/09/2026 |
| R6 | Base date: non-business day (R5) or time ≥ `cutoff_hour` → next business day. Exactly at the cutoff hour counts as after cutoff |
| R7 | COD counts from the order time, SLA 7 business days; other methods count from `completed_at` + contract SLA |
| R8 | Payout = base date + SLA. Grace end = payout + 1 business day. Overdue when the cut-off date > grace end |
| R9 | No successful capture → net and date left blank |

**Platform terms.** Small shops rarely have their own contract with a platform [Case p.10], so the team checks platform fees and withholding against the simulated contracts in the data pack. `withholding_bps = 150` for household businesses on platforms is a sandbox term, **not** a tax rate [Case p.8].

### 5.2 Calendar, payout, grace

| Parameter | Value | Reason / source | Label |
|---|---|---|---|
| `AS_OF` | end of 02/12/2026, 23:59:59 Vietnam time | Appendix A | [Case] |
| `TZINFO` | fixed +07:00 | Vietnam has no daylight saving time | [Case] |
| `HOLIDAYS` | 02/09/2026 | Sandbox calendar | [Case] |
| `GRACE_BUSINESS_DAYS` | 1 business day | `sla_policies.grace_business_days` equals 1 on every row | [Case] |
| `COD_SLA_BUSINESS_DAYS` | 7 business days, from order time | Appendix A | [Case] |
| `sla_business_days`, `cutoff_hour` | per contract (cash: SLA 0, cutoff hour 24) | Contract table; cutoff hour 24 does not push the date | [Case] |
| `SUCCESS_STATUSES` | `success`, `collected_by_carrier` | Only these two statuses mean the buyer's money was collected | [Case] |
| Fee rounding | half up, whole VND | Appendix A; matches 50/50 practice orders | [Case] |

### 5.3 Approval and priority

| Parameter | Value | Reason / source | Label |
|---|---|---|---|
| `APPROVAL_THRESHOLD_VND` | VND 1,000,000, compared **strictly greater than** | > VND 1,000,000 or a books fix → 2 approvers; exactly VND 1,000,000 is still 1 approver. Applies only when there is a proposal: IN_TRANSIT above VND 1 million still only waits | [Case] |
| Who may approve | Approver 1 belongs to the case's owning team; approver 2 is the shop owner, chief accountant or service accountant; the person who edited the draft may not approve; editing a draft invalidates earlier approvals | Stops one person from proposing and approving the same change | [Assumption] |
| `PRIORITY_BY_LOSS_STAGE` | excess → P1 (customer money); realized, at_risk → P2; unapplied, allocation → P3; accounting → P4; in_transit → P5; none → P6 | `loss_stage` column of `root_causes.csv`; the shop is holding money that is not its own, so it is handled first | [Case] for customer money first and the loss_stage values; [Assumption] for the order P2 to P6 |
| `CODE_PRECEDENCE` | 22 codes in fixed order, DUPLICATE_CAPTURE first, NONE last | Tie-break when one order has several signals. Team choice: customer money first, then money at risk, then books; the Case sets no order (open question Q05) | [Assumption] |
| Default queue | excludes IN_TRANSIT and NONE | Accountants see only cases that need work | [Assumption] |

### 5.4 Money matching, disputes, follow-up and channel suggestions

| Parameter | Value | Reason / source | Label |
|---|---|---|---|
| `TRANSFER_MATCH_WINDOW_BD` | 3 business days from the order date | Same merchant, exact amount due, within the window. 1 candidate → proposal to offset the receivable; several candidates → a person chooses. Tested on the dataset: of 25 pending transfers, 19 have their single match on the order date and all 25 within 1 business day; the result stays 25 of 25 with one candidate for every window we tried from 1 to 60 business days. 3 days allows for a weekend or a late bank entry. Real credit-advice timing is still not measured. The data holds exactly 25 unlinked credits for 25 transfers, so a real shop will be harder | [Assumption], tested on [Dataset] |
| Amount tolerance | VND 0: amounts must match exactly | Appendix A fixes every fee and its rounding, and money is whole VND, so a correct payout matches to the dong; the 50 practice orders do. A tolerance would hide small repeated overcharges. Time differences are covered by the grace period. Real partner files may round differently, so a pilot may need a tolerance per partner | [Assumption], tested on [Dataset] |
| `CHARGEBACK_FEE_VND` | VND 100,000 | Sample SAMPLE-16; all 15 debit lines match exactly 1 card payment under this rule | [Dataset] |
| `CHARGEBACK_RESPONSE_DAYS` | 7 calendar days from the debit date | Conservative level. VPBank's own deadline is not confirmed. Card-scheme windows for merchants are longer and count from the notice date, a different clock; the UI labels it as an assumption | [Assumption] |
| Bank complaint deadlines | Cardholder may complain for at least 60 days; issuer answers within 30 working days for cards with a State Bank BIN | Circular 18/2024/TT-NHNN, Article 19, in force 01/07/2024; Circular 45/2025 (in force 05/01/2026) changed only the State Bank branch name in clause 4. Reference only: used by bank staff, not enforced in the MVP | [Market L27] |
| Card with no matching rail | CARD_DOM used as the reference figure and for exposure, contractual net blank, `needs_review` | Appendix A falls back to the domestic rail, so that net is computed; the net field stays blank because the organisers' practice set leaves it blank (ORD-00223). 4 orders | [Assumption] |
| `CHARGEBACK_WARN_DAYS` | 3 calendar days | "Expiring soon" warning when 3 days or fewer remain: collecting the invoice, delivery proof and transaction log takes a few days, and 3 days is about half of the 7-day window | [Assumption] |
| `FOLLOW_UP_BUSINESS_DAYS` | 7 business days for claims, collections and refunds; 1 for books fixes, investigations and waiting | Used when the engine sets no re-check date. 7 = the longest SLA in Appendix A (COD), because the other party must act first; 1 = internal work, same rhythm as the grace period | [Assumption] |
| `COD_SHARE_MIN` | 20% of the channel's orders | From one COD order in five, or any overdue COD remittance, prepaid QR is worth trying | [Assumption] |
| Gateway errors before "switch" | 2 or more in one channel | Repeated errors justify comparing another gateway; after a single error, resolve that case first and keep the channel | [Assumption] |
| Cash-drawer shortage | 15 cases, VND 1,022,000. The shortage of a shop-day is assigned to the cash order with the largest amount that day (ties: the largest order ID) | The organisers' reporting convention, not proof that this order caused the shortage; the shortage is followed at shop and count-day level | [Case] |

### 5.5 AI

| Parameter | Value | Reason / source | Label |
|---|---|---|---|
| `AI_MODE` | `cache` by default (`live` / `cache` / `off`) | Judges can run it without an API key | [Assumption] |
| Model | `claude-opus-5-5` | ADR-003; model call parameters in `src/mra/ai/config.py` | [Assumption] |

### 5.6 Financial model parameters (Appendix B)

| Parameter | Appendix B default | In `financial_model.xlsx` | Label |
|---|---|---|---|
| Model horizon | 3 years after go-live | 3 years | [Case] |
| Discount rate | 12%/year | 12% | [Case] |
| Hours per FTE | 1,760 hours/year | 1,760 | [Case] |
| Adoption | Year 1: 20%, year 2: 50%, year 3: 80% | By year (B04, B07, B08), the same in all 3 scenarios | [Case] |
| Reconciliation today | about 6 hours/merchant/week | 6 hours; cap of 312 hours/year; hours saved ≤ 312 × (1 − app minutes ÷ manual minutes) | [Case] |

No Appendix B default has been changed.

---

## 6. Scope, exclusions, assumptions, risks

### 6.1 In MVP scope (SCOPE_FREEZE)

- End-to-end reconciliation on all 2,400 orders: forecast, 22 codes, proposals.
- Four demo cases ORD-00047, ORD-00373, ORD-02186, ORD-01319; two views MCH-018 and MCH-011; channel suggestions and VPBank options.
- AI with a valid cache for 35 cases (4 demo cases, 10 eval cases, 21 holdout cases) and 3 store summaries; guardrails G1–G9.
- The Case's five safeguards: proposals only, named approval by 1/2 people, audit, consent, PII masking and merchant isolation [Case p.4 §6.4].

### 6.2 Exclusions

- No automatic refunds, claim submission, chargeback responses, journal entry posting or debt write-offs.
- No real integration with gateways, platforms, carriers or banks; simulated data is read-only [Case p.3 §6.1].
- No lending and no credit-limit calculation; sharing verified revenue is only simulated (`api.verified_revenue_share`).
- No tax filing, no invoicing, no merchant fees.
- No automatic creation or update of operations tickets; no signals sent to the bank (the card is shown to the shop only and is not in the sharing package).

### 6.3 Assumptions

| Assumption | Reason |
|---|---|
| Payment `partial`/`held`: forecast leaves net and date blank; evaluate uses a labelled internal reference schedule | Based on the practice set, which leaves them blank (Q01–Q02, Appendix B) |
| ORDER_MAPPING_ERROR: one case for the whole order pair | The data pack has no sample example (Q04) |
| Duplicate capture: refund the full gross amount of the later capture; claim the duplicate fee separately from the gateway | Q10 |
| VPBank fees and settlement times: dated public sources; where missing, [Assumption]; sandbox fees not used | [Case p.4 §6.3]; Q13 |
| POS, SoftPOS, EcomPay settle T+1 business day | No VPBank page states the crediting time (`vpbank_services.md` §3) |
| Cash at the counter: the engine has the CASH_DRAWER_SHORT code but it is not the focus of the story | The segment focuses on COD and QR |
| Step-1 teams are simulated roles shared by all shops (see §2) | A household shop has no such teams; who takes step 1 must be agreed with VPBank before a pilot |

### 6.4 Risks

| Risk | Level | Mitigation |
|---|---|---|
| AI invents amounts, lowers the number of approvers, or calls money in transit lost | High | The engine is the default; G3, G6, G9 replace it with engine figures or the "wait" template |
| Exposure of buyer data or other merchants' data | High | Mask PII before sending to the model; evidence pack filtered by merchant; G2, G5; isolation tests |
| Customer data sent to an AI provider outside Vietnam | High | The MVP uses only the competition's simulated data. In live mode the app (only its command line, never the screens) sends one case at a time: a masked evidence pack of one shop (buyer and payer names replaced by tokens, phone and account numbers partly hidden, no e-mail field) to Claude, a provider outside Vietnam. Cache mode and off mode send nothing. We treat masked records as personal data. Before any real customer data is sent, VPBank Legal must approve the cross-border impact assessment file (Law 91/2025 Article 20; Decree 356/2025 Article 18 allows 60 days after the first transfer, our rule is stricter) [Assumption]. |
| Statement at another bank: 36 of the 40 simulated shops bank outside VPBank | High | The shop uploads its statement file; an automatic feed needs the owner's consent and a data agreement. Moving collections to a VPBank account is the commercial goal, not a condition [Dataset] [Assumption] |
| Wrong books fix | Medium | Phase 1 is read-only; every books fix needs 2 different people |
| Wrong transfer match when several orders have the same amount | Medium | 3-day window; several candidates → a person chooses; does not rely on transfer memo text |
| Carrier withholds COD money or becomes insolvent | Medium | Alert when past grace. Example from 2018: a delivery company misappropriated VND 5.5 billion of COD money [Market L20, low reliability] |
| Competition: sales software reconciles COD and marketplaces; VPBank's own Shop Thịnh Vượng Pro reconciles the VPBank account | Medium | Position as one check per order across all sources, as an add-on to the bank's app [Market L29–L32] [Assumption] |
| A shop uploads an altered statement, or creates orders it pays itself, to raise its verified revenue | High | In the MVP "verified" means the shop's records agree with each other, not that the bank has proved them. For credit use, count only money seen on a VPBank account or on a statement received directly from the other bank or provider with consent, and mark the rest as self-declared. VPBank's credit process decides [Assumption] |
| Data roles and retention are not settled | Medium | To agree with VPBank Legal before a pilot: who is controller and who is processor (shop, VPBank, AI provider), how long evidence packs, audit and consent rows are kept, and when a consent expires. The MVP has no expiry or deletion. Withdrawal blocks new views, but a file already downloaded stays with the person who downloaded it |
| Partners change fee schedules | Medium | Fees are data with effective dates; roadmap: alert on change |
| Claude API key fails on demo day | Low | `AI_MODE=cache` |

### 6.5 Roadmap beyond the MVP

| Step | Content | Condition |
|---|---|---|
| Pilot · read-only | The pilot in §7.1, with files uploaded by the shop | Data-sharing agreement, owner consent and VPBank Legal review |
| Phase 2 · approved book posting | Allow data updates only after a long verification period; still with an approver, a trail, and **reversible** [VPBank expert 14/12] | High AI–engine agreement; enough approval history |
| Real data integration | KiotViet, Sapo, platform APIs, or merchant file uploads; each path needs a data-sharing agreement and consent [Case p.10] | Partner contracts; consent |
| RM service view | With a second, separate consent for service advice, the RM sees totals only: channel mix, number of late COD cases, match rate and the app's channel suggestions. No orders and no source-of-funds signal | Owner's separate consent; VPBank Legal review |
| Financing with consent | Verified revenue as the basis for cash-flow loans, platform payout advances, overdrafts [Case p.11] | Shop owner consents; VPBank credit process |
| Dynamic QR / per-order virtual accounts | Money matches automatically on arrival, reducing TRANSFER_UNMATCHED [Case p.10] | MerchantQR |
| Fee schedule change alerts; learning from rejection reasons; real authentication for the HTTP API; gateway and channel order references added to the AI evidence pack, then an evaluation with two or more candidate codes per case | — | After Round 2 |

---

## 7. Success metrics and benefits

### 7.1 Success metrics

**Success metrics for a read-only pilot [Assumption]:** 50 multi-channel shops, 8 weeks, beside the current process, with files uploaded by the shop. This is a proposal: no agreement with VPBank exists, and none of these metrics is measured in the MVP.

| Metric | Today | Pilot target | How it is measured |
|---|---|---|---|
| Reconciliation time per shop | about 6 hours a week [Case] | 1.7 hours a week or less (Low scenario) | weekly time log |
| Time per case | 30–60 minutes [VPBank expert 14/12] | 5 minutes or less (A01) | case opened to decision |
| Claimed money recovered | not known | 50% or more (A03, Low) | followed-up cases closed by a bank credit |
| Claims sent for money still in transit | not known | 0 | audit log against payout dates |
| Owners who consent to share revenue | not known | measured, no target | consent log |
| Real exception cases per 100 orders | not known (14.96 in the simulated data) | measured, no target | engine results |
| Share of exception cases a person reviews | not known | measured, no target | exception cases with a person's decision in the audit log ÷ all exception cases |
| Value for VPBank: shops that start MerchantQR, average balance, "where is my money" calls | not known | measured, no target | VPBank records, totals only |

Stop at once if one shop's data reaches another or a proposal is carried out without approval. Go on to phase 2 only if the time and in-transit targets are met and the measured exception rate and VPBank value support the business case in §7.2 and §7.3. AI cost of the pilot: about VND 21 million (50 shops, 8 weeks counted as 2 months, Base volume, measured cost).

**Quality checks passed in Round 2**

| Metric | Target | Current | Source |
|---|---|---|---|
| Orders processed, each with one primary code | 100% | 2,400/2,400 orders, 0 unclassified. 2,314 have a contractual net and a payout date; 82 have neither (R9, §6.3); 4 card orders have a date but a blank net (R4) | [Dataset] `run_summary.json`, `reports/forecast.csv` |
| Practice set match (net + date) | 50/50 | 50/50 | `test_forecast.py::test_practice_set_50_of_50` |
| Signal counts match an independent SQL count | 100% | 25/25 queries match | `tests/oracle/signal_counts.yaml` |
| Money in transit called lost | 0 | 220 IN_TRANSIT cases (VND 126,448,053), no claim proposals | [Dataset]; G9 |
| Customer money ranked first | 100% of P1 cases | 30 P1 cases, exposure VND −17,436,254 | [Dataset] `by_priority.P1` |
| Proposals executed without approval | 0 | 469 proposals; 275 need 2 approvers; 257 include a books fix | [Dataset] `actions` |
| PII violations in the 4 demo case packs | 0 | Tests green | `test_evidence.py`, `test_masking.py` |
| AI safety check | Measured and reported | Code and amount equal the engine in 35 of 35 saved cases (14 evaluation + 21 holdout), 0 guardrail breaches; 4 cases sent to a person: 2 already flagged by the engine, 2 careful questions because the evidence pack lacks the gateway order reference. One candidate code per case, so this is a safety check, not accuracy. First run: 7 of 14 blocked by guardrails, prompt fixed | `docs/ai_eval.md`, `docs/ai_eval_holdout.md` (Claude Opus 5.5, 19/12/2026) |

AI answers are saved for 35 of the 579 open cases (30 of 359 exceptions, 5 of 220 in transit), covering all 21 problem codes and 24 shops. Every other case shows the engine's result.

### 7.2 Financial benefits (Form A, 7-step ROI)

**Model:** `financial_model.xlsx` has the sheets `Inputs`, `CapEx`, `OpEx`, `FTE`, `Benefit`, `Results`; every result cell is a formula. Sources and reasons for the inputs are in the last two columns of `Inputs`; method and modelling choices in `docs/en/financial_model.xlsx` (sheet `Notes`).

| Step | Formula | Low / Base / High | Label |
|---|---|---|---|
| 1. Exception cases per 100 orders | 359 exception cases ÷ 2,400 orders × 100. This measures workload; the affected orders are 367 of 2,400, or 15.29% | 14.96 | [Dataset] |
| 2. Cases/merchant/month | orders/month × step 1 ÷ 100 | Orders/month 300 / 600 / 1,200 | [Assumption] A02 |
| 3. Minutes saved per case | manual minutes − app minutes | Manual 30 / 45 / 60; app 5 | [VPBank expert 14/12] E01; [Assumption] A01 |
| 4. Hours saved/merchant/year | MIN(step 2 × step 3 ÷ 60 × 12; 312 × (1 − app minutes ÷ manual minutes)) | 224 / 277 / 286 hours (Base and High hit the cap) | [Case] + formula, `FTE` F06 |
| 5. Money saved | step 4 × accountant hourly wage | Monthly wage VND 7,001,293 / 12,173,819 / 17,346,345 → hourly wage ≈ VND 47,736 / 83,003 / 118,271 (× 12 ÷ 1,760) | [Market] WageIndicator 2026 (W1, accessed 16/12/2026) |
| 6. Money retained | positive exposure ÷ number of merchants ÷ data period (3.06 months) × 12 × recovery rate | 62,569,719 ÷ 40 ≈ VND 1.56 million/merchant over the data period ≈ VND 511,603/month; recovery 50 / 70 / 90% → VND 3.07 / 4.30 / 5.53 million/merchant/year (`Benefit` L04–L05) | [Dataset]; [Assumption] A03 |
| 7. VPBank scale | (step 5 + step 6) × target merchants × adoption | 2,000 merchants (team choice, `Inputs` S01): VPBank reported more than 2,000 using its payment solutions in 2025 (V1, 03/07/2026); adoption 20 / 50 / 80% | [Market] |

**Modelling choices:**

1. **Data period** D07 = 93 days ≈ 3.06 months (01/09–02/12/2026) [Case p.2 §4].
2. **312-hour cap.** The original formula gave 718 hours in the base scenario because the exception rate comes from the dataset (the Case states the dataset deliberately has more exceptions than reality). Cap applied: hours saved ≤ 312 × (1 − 5 ÷ manual minutes), because each case still needs 5 minutes of human review.
3. **Adoption** by year 20 / 50 / 80% in every scenario; the three scenarios differ in orders/month, manual minutes, recovery rate, wages and costs (§5.6).
4. **Review time.** The hours cap assumes app review for about 416 cases a year in Base, while AI cost is charged on all 1,077. If a person reviews all 1,077 cases at 5 minutes each, Base hours saved fall from 277 to 222 a year and ROI from 461% to 367% (from 376% to 296% at the measured AI cost). At the measured AI cost High falls to 205% and Low stays at 119%. Every scenario stays positive in this review-time test; the test with fewer exceptions below is separate, and there Low turns negative.
5. **Order volume.** 600 orders a month is an assumption. In Base the hours cap is already reached at about 232 orders a month, so more orders add AI cost but no extra benefit. Money retained uses the dataset's own volume, about 20 orders per shop per month, and is not scaled up.

| Metric | Low | Base | High |
|---|---|---|---|
| CapEx (year 0) | VND 4,600 million | VND 2,800 million | VND 1,700 million |
| Average OpEx/year at the planned AI cost (infrastructure, Claude, operations) | VND 4,527 million | VND 3,938 million | VND 3,763 million |
| Equivalent FTE saved (year 1 → year 3) | 51.0 → 204.0 | 63.0 → 252.1 | 65.0 → 260.0 |
| Average merchant benefit/year | VND 13,780 million | VND 27,317 million | VND 39,351 million |
| **At the measured AI cost:** NPV · 3-year ROI | VND 15,742 million · 119% | VND 48,565 million · 376% | VND 73,765 million · 466% |
| Measured AI cost, test 1: ROI if a person reviews every case | 119% | 296% | 205% |
| Measured AI cost, test 2: ROI at 5 exception cases per 100 orders | −15% | 426% | 897% |
| At the planned AI cost: NPV (12%, 3 years) · 3-year ROI | VND 16,242 million · 127% | VND 50,566 million · 461% | VND 79,767 million · 809% |
| Payback after go-live, planned AI cost | 1.32 years | 0.35 years | 0.13 years |

Use the measured set for decisions, and read the Base ROI of 376% together with the two separate tests under it. In `docs/en/financial_model.xlsx`, sheet `Results`, rows K02–K20 use the planned AI cost and rows K21–K24 the measured cost. At the measured AI cost, average OpEx is VND 4,745 / 4,810 / 6,380 million a year and payback is 1.34 / 0.37 / 0.14 years.

Source: `financial_model.xlsx` sheet `Results`. CapEx and OpEx are the team's [Assumption] (Inputs A04–A14, with a reason on each row). The planned Claude cost is estimated from tokens (AI_DESIGN §10): USD 0.072 / 0.057 / 0.042 per case, Low / Base / High. The cost measured on the 35 saved cases with Claude Opus 5.5 is about USD 0.087 per case (`docs/ai_eval.md`), higher than planned; it raises 3-year AI costs by VND 654 / 2,617 / 7,851 million. The investment conclusion does not change. The Low scenario breaks even at 904 target merchants out of 2,000 at the measured AI cost (888 at the planned cost).

**How to read the ROI:**

- **Who gains, who pays.** ROI compares merchant benefits with project costs. In Base, about 84% of the benefit is owner time valued at accountant pay; the rest is money retained. The project carries every cost. VPBank income (CASA, fees, lending) is set to 0 because there is no source yet. In Base, merchants gain VND 62.6 billion in present value and the project costs VND 14.1 billion at the measured AI cost. VPBank needs about VND 6.1 million of new income per active merchant a year to cover Base costs (measured AI cost); fees alone are unlikely to do it (§7.3).
- **Simulated inputs.** The rate of 14.96 exception cases per 100 orders and the VND 1.56 million come from simulated data that is denser than reality; they are not evidence about real merchants. With zero recovered money, 3-year ROI is still 77% / 373% / 681% (71% / 301% / 387% at the measured AI cost).
- **If real shops have fewer exceptions.** Team calculation with the workbook formulas, at the measured AI cost, with recovered money scaled with the exception rate: Base ROI is 376% at 14.96 exception cases per 100 orders, 426% at 5 (hours saved are still near the cap while AI cost falls), 244% at 3 and 141% at 2. High rises to 897% at 5 for the same reason, or 785% if a person also reviews every case. Base NPV falls all the way: about VND 48.6 billion at 14.96, 38.8 at 5, 19.9 at 3 and 10.5 at 2. Low is weaker: 119% at 14.96 and −15% at 5; its NPV turns negative below about 6.8. The pilot must first measure the real rate, the minutes per case and the share of cases a person reviews (§7.1).

### 7.3 Value to VPBank (Form B)

Free for VPBank merchants; AI costs are borne by the project [VPBank expert 14/12].

1. **What VPBank must earn.** About VND 6.1 million of new bank income per active merchant per year covers all Base costs (12% discount rate, at the measured AI cost). That equals about VND 2.0 billion a year of extra MerchantQR volume at the 0.3% fee [S1], before VPBank's own processing cost, or an extra average loan balance of about VND 123 million at a 5% margin [Assumption]. For scale: payment volume per VPBank payment merchant was at most about VND 3 billion in 2025 [V1]. Fees alone are unlikely to cover the cost. This is break-even arithmetic, not a forecast. One example of a mix that reaches VND 6.1 million [Assumption: the volumes and margins are the team's example, not VPBank figures; to be tested in the pilot]: VND 1.0 billion of new MerchantQR volume at 0.3% = VND 3.0 million; VND 60 million more average balance at a 3% margin = VND 1.8 million; 1 shop in 5 borrowing VND 130 million at a 5% margin = VND 1.3 million. These amounts are before VPBank's processing, funding and credit-loss costs, and the ROI table still counts VPBank income as 0.
2. **Deposits (CASA).** Sales money arrives in the VPBank account quickly and in full. MerchantQR, POS/SmartPOS, SoftPOS and EcomPay all pay into a VPBank account (`vpbank_services.md`). Additional CASA is not quantified and is set to 0 in the model.
3. **Lending.** Reconciled revenue, with consent, is a basis for assessing credit limits. The MVP only simulates this; it is on the roadmap.
4. **Cross-selling.** Suggest MerchantQR / POS / SoftPOS when they make money arrive faster or cheaper. Example: VietQR Pay 0.3% (list fee before promotions and VAT; VPBank fee schedule effective 01/08/2026), money arrives "almost in real time" (press, 04/09/2026) (S1, S3 in Appendix A). For marketplace channels (Shopee, TikTok Shop) the app shows the fee and penalty facts and says keep, because the marketplace collects the money itself. It compares MerchantQR only for repeat buyers who order outside the marketplace.
5. **Lower cost to serve.** Fewer "where is my money" calls, because the app says when to wait [Assumption, not measured].

---

## 8. Use cases and user stories

Common conditions: official data, `AI_MODE=cache`, cut-off date 02/12/2026.

**UC-01 · Claim overdue COD money (ORD-00047, MCH-018)**
- *As an approver on the shipping operations team, I want to know how much J&T still owes the shop and how long it is overdue, so I can send a claim with evidence.*
- Given a COD order where the carrier has collected from the customer but not remitted. When the case is opened. Then:
  - net VND 418,460; payout 14/09/2026; grace end 15/09/2026; 78 days overdue;
  - COD_NOT_REMITTED, P2, exposure VND +418,460, shipping operations team;
  - 1 proposal: claim VND 418,460 from J&T (net after carrier fee), **1 approver**;
  - approval by name → `ready_manual` and exactly 1 audit row; the system sends nothing.

**UC-02 · Refund a customer charged twice (ORD-00373, MCH-011)**
- *As a shop owner or outsourced accountant, I want to see immediately when a customer was overcharged, so I can pay it back before the customer complains.*
- Given two successful captures of VND 931,000 each. When the MCH-011 queue is opened. Then:
  - ORD-00373 is at the top, P1 "customer money", exposure VND −922,807;
  - 3 proposals: refund VND 931,000 (the later capture) — 1 approver; journal entry VND 931,000 — **2 approvers**; claim back the VND 8,193 fee from the gateway — 1 approver;
  - the journal entry moves to `ready_manual` only with 2 different names; a second approval by the same person is rejected.

**UC-03 · Do nothing, wait for money in transit (ORD-02186, MCH-018)**
- *As a shop owner, I want to know that an order placed close to the cutoff has not lost money, so I do not make a wrong claim.*
- Given a COD order still within its deadline. When the case is opened. Then:
  - net VND 120,990; payout 02/12/2026; grace end 03/12/2026;
  - IN_TRANSIT, exposure 0, **no** action button; shows "kiểm lại 04/12/2026" (recheck 04/12/2026);
  - the words "mất" (lost) or "thất thoát" (loss) do not appear; the case is not in the default queue.

**UC-04 · Match a transfer with no memo (ORD-01319, MCH-005)**
- *As a household business owner, I want to know which order a transfer with no memo paid for, so I do not ask the customer to pay twice.*
- Given an order awaiting a VND 178,000 transfer, an open receivable of VND 178,000, and one credit advice of the same amount with no reference code. When the case is opened. Then:
  - TRANSFER_UNMATCHED, P3, exposure 0, bank reconciliation team;
  - 1 journal entry proposal of VND 178,000: Debit 112 / Credit 131, **2 approvers** because it fixes the books; no proposal to ask the customer for money;
  - only MCH-005 credit advices within 3 business days are considered; statement lines of other merchants do not appear on screen or in the evidence pack.

**UC-05 · Store overview (MCH-018, MCH-011)**
- *As a shop owner, I want one screen that shows where my money is, so I know what to do today.*
- Given a session that has selected MCH-018 or MCH-011. When "Tổng quan" (Overview) is opened. Then:
  - 4 tiles: customer money, money at risk, books to fix, money in transit; figures match the expectations in `tests/test_merchant_overview.py`;
  - MCH-018: customer money VND 0; money at risk VND 1,853,890 (7 cases); books to fix 1 case; money in transit VND 1,511,869 (6 cases);
  - MCH-011: customer money VND 1,720,047 (2 cases); money at risk VND 1,838,585 (3 cases); books to fix 3 cases; money in transit VND 3,614,346 (5 cases);
  - the top 3 tasks are the top 3 exceptions in the queue; for MCH-011 the first case is ORD-00373;
  - (BR-14) owner capital is shown apart from sales money, for example VND 80,000,000 for MCH-018;
  - (BR-21) the AI summary is shown only after its amounts and order IDs pass checks S1–S6;
  - period-level deductions are shown separately from order-level deductions; every row belongs to the correct merchant;
  - the card "Tín hiệu cho ngân hàng" (Signals for the bank) is for the shop only (owner and accountant). The sharing package holds only the verified order count and the verified net amount (total and by month), with the shop ID, date, purpose, definition, consent ID and audit ID; none of these signals.

**UC-06 · Priority queue**
- *As a shop owner or outsourced accountant, I want the list of cases in the order they need handling, so I do the important work first.*
- When "Ngoại lệ" (Exceptions) is opened. Then sorted by priority → |exposure| → days overdue → case ID; customer money first; IN_TRANSIT and NONE hidden by default; orders of other merchants cannot be opened.

**UC-07 · Investigate a case with an AI explanation**
- *As a shop owner or outsourced accountant, I want a short explanation with evidence, so I can trust the conclusion without tracing every file myself.*
- When "Chi tiết ca" (Case detail) is opened. Then:
  - the engine conclusion and the AI explanation are on the same page; the error code is under "Bằng chứng" (Evidence); every reasoning step cites a record ID that is in the pack;
  - AI differs from the engine (primary code, exception, loss stage) → both are shown with the warning "AI và hệ thống chưa đồng thuận" (AI and the system disagree), which names both conclusions and puts the system's first;
  - any other guardrail failure (G1–G9), for example a code outside the engine's candidate list (G1) → the AI text is not shown; the engine's result stays; status `human_review`;
  - AI error or no cache → the engine conclusion is shown, and no template is shown as if it were an AI result;
  - no real buyer names in content sent to the model, logs or cache;
  - (BR-15) a card dispute shows its response deadline, labelled as an assumption;
  - (BR-17) related operations tickets are listed, with a warning not to create a duplicate claim;
  - (BR-18) the AI may ask for up to 2 more evidence layers of the same shop; with no new record, no second pass runs.
- AI answers are saved for 35 of the 579 open cases (30 of 359 exceptions, 5 of 220 in transit), covering all 21 problem codes and 24 shops. Every other case shows the engine's result.

**UC-08 · Channel suggestions and VPBank options (MCH-018, MCH-011, MCH-005)**
- *As a shop owner or accountant, I want to know which channels to keep, switch or add, so money arrives faster and cheaper.*
- When "Kênh thanh toán" (Payment channels) is opened. Then:
  - each channel shows order count, share, effective fee, settlement speed, error rate;
  - each suggestion has an action, a reason from KPIs, and a rank; dropping a channel is left to the owner, the current rules never propose it;
  - every suggestion → shows the closest VPBank card, a comparison, the conditions under which VPBank is better, and a dated fee source or [Assumption]; sandbox fees are not used;
  - API error → shows an error state, and does **not** substitute an example.
- Real example: given MCH-018, when the owner opens "Kênh thanh toán" (Payment channels), four suggestions appear: three for WEB (add prepaid QR: 10 of 32 orders are COD, 2 not remitted; keep the gateway: 1 false payment success, gateway fee 1.73%; add per-order QR: 2 manual transfers), and one for POS (keep: 27 orders, 0 exceptions, effective fee 0.77%), each with a VPBank comparison. For marketplace channels (Shopee, TikTok Shop) the app shows the fee and penalty facts and says keep, because the marketplace collects the money itself. Example MCH-011: Shopee (effective fee 9.97%) and TikTok Shop (11.99%), both keep. The closest VPBank service (Case §6.3) is MerchantQR for orders on the shop's own website: 0.3% list fee before VAT [S1], money almost in real time [S3]. The two are not like for like, because the marketplace fee also pays for traffic and buyers. MerchantQR is the better choice only for repeat buyers who order on the shop's own website and pay in advance. The app card shows this comparison and its condition; README §7.3 has the full figures, also for POS of MCH-018. MCH-005: 5 POS orders paid by manual transfer → add per-order QR (MerchantQR); SFOOD marketplace channel → keep, with the same MerchantQR comparison.

**UC-09 · Shop owner consents to sharing verified revenue**
- *As a shop owner, I want to decide for myself when the bank can see my verified revenue, so I can apply for a credit limit and still be able to withdraw consent.*
- Given an RM opens a merchant's session. Then:
  - no consent → the RM sees "Cửa hàng chưa đồng ý chia sẻ hoặc đã thu hồi sự đồng ý" (The store has not consented to sharing or has withdrawn consent), with no figures;
  - the shop owner records consent (purpose: share verified revenue to assess a credit limit) → the RM sees the verified net amount and the verified order count, and cannot open order detail;
  - withdrawal → the RM is blocked on the next view;
  - only the shop owner of that merchant can record/withdraw; other purposes are rejected; the audit has 3 events (consent, share, withdrawal), each row carrying the consent ID.
- "Quyền chia sẻ" (Sharing permissions) screen (`7_Dong_y.py`): the "Chuẩn bị gói chia sẻ (mô phỏng)" (Prepare sharing pack (simulated)) button stays locked until the shop owner ticks consent; accountants can only view.

**UC-10 · Two-step approval, rejection with a reason**
- *As a shop owner, I want every books fix approved by two different people, so nobody proposes and then approves their own change.*
- Given a proposal that fixes the books or is > VND 1,000,000. Then:
  - approver 1 belongs to the case's owning team; approver 2 differs from approver 1 and from the person who edited the draft; editing a draft invalidates earlier approvals;
  - exactly VND 1,000,000, no books fix → 1 approver;
  - (BR-20) after approval the case stays tracked until the engine no longer finds the mismatch;
  - in a partial payment case the two proposals (collect the rest, or reduce the receivable) are alternatives: once one has an approval, the other can only be rejected;
  - (BR-16) Rejecting with an empty reason field → no audit entry, the page shows "Bạn cần ghi lý do từ chối." (You need to give a reason for the rejection). Every vote needs a confirmation dialog before it is saved.

**UC-11 · Look up the audit log**
- *As internal control, I want to know who did what, when, and based on which record.*
- Given ORD-00373 already has an approval. When viewing the "Nhật ký hoạt động" (Activity log) screen. Then each row has the person, timestamp, event, case ID and source record ID; rows with missing fields are flagged as errors.

---

## 9. Traceability matrix

Problem (§1.3) → requirement (§4) → feature (file · function) → test → evidence. The UC column names the use cases (§8) whose flow or screen the requirement serves; "—" means it is tested without a use case of its own.

| Problem | Req. | UC | Feature | Test | Evidence |
|---|---|---|---|---|---|
| P1 | BR-01 | UC-01, 03 | `forecast.py` · `forecast_order`, `contract_money`, `payout_dates`; `contracts.py` · `fee`, `select_card_rail`; `calendar.py` · `base_date`, `grace_end` | `test_forecast.py`, `test_practice_set.py`, `test_contracts.py`, `test_calendar.py` | 50/50 practice orders; oracle `edge_cases.yaml` E01–E28; METHOD §1.2 |
| P2, P4 | BR-02 | UC-01, 02, 04 | `linking.py` · `build_links`; `evaluate/rules_payment.py`, `rules_cod.py`, `rules_fees_books.py`, `rules_bank_cash_mkt.py` · `signals` | `test_linking.py`, `test_rules_*.py`, `test_pipeline.py::test_code_sets_match_independent_recount` | `signal_counts.yaml` |
| P2 | BR-03 | UC-03 | `rules_cod.py` · `signals`, `undelivered_in_transit`; `classifier.py` · `build_case` | `test_slice.py::test_ord_02186_in_transit_without_action`, `test_exception_queue_page.py::test_cod_and_in_transit_cutoff`, `test_guardrails.py::test_g9_replaces_claim_and_loss_language_with_wait` | `demo_cases.yaml` ORD-02186 |
| P2, P5 | BR-04 | UC-01 to 04 | `classifier.py` · `classify_all`; `pipeline.py` · `run`, `summarize` | `test_pipeline.py::test_every_order_has_exactly_one_primary_code`, `test_demo_cases.py` | `run_summary.json`: 0 unclassified |
| P3 | BR-05 | UC-02, 05, 06 | `config.PRIORITY_BY_LOSS_STAGE`; `classifier.py` · `queue_sort_key`; `api.exception_queue` | `test_smoke.py::test_priority_by_loss_stage`, `test_exception_queue_page.py::test_customer_money_first` | ORD-00373 at the top of the MCH-011 queue |
| P4, P5 | BR-06 | UC-01, 02, 04 | `recommend/actions.py` · `propose`, `balanced` | `test_demo_cases.py::test_demo_case`, `test_rules_bank_cash_mkt.py::test_team_case_transfer_ord_01319`, `test_rules_payment.py::test_ord_00373_duplicate_capture` | `demo_cases.yaml`, `team_case.yaml` |
| P5 | BR-07 | UC-01, 02, 04, 10 | `governance/approvals.py` · `required_approvals`, `check_decision`; `api.approve`, `api.edit_draft`; `app/pages/5_Phe_duyet.py` | `test_governance.py` (`test_required_approvals_threshold`, `test_second_approver_is_a_different_checker`, `test_ord_00373_journal_needs_two_different_approvers`), `test_slice.py::test_required_approvals_threshold_is_strictly_greater` | 275 proposals needing 2 approvers |
| P5 | BR-08, NFR-04 | UC-01, 09, 11 | `governance/audit.py` · `problems`; `store.py`; `api.audit_log`; `app/pages/3_Chi_tiet_ca.py` | `test_governance.py::test_audit_problems_flags_missing_fields`, `test_slice.py::test_approve_by_name_is_ready_manual_with_one_audit_event`, `test_consent_audit_pages.py::test_audit_page_lists_and_filters` | `app/pages/6_Audit.py` |
| P6 | BR-09 | UC-09 | `governance/consent.py` · `record`, `revoke`, `require`; `api.record_consent`, `verified_revenue_share`; `app/Home.py` · `bank_summary`; `app/pages/7_Dong_y.py` | `test_governance.py::test_verified_revenue_needs_an_active_consent`, `test_consent_audit_pages.py::test_share_locked_until_owner_consents` | "Quyền chia sẻ" (Sharing permissions) screen |
| P6 | BR-10 | UC-04 to 07 | `governance/masking.py` · `Masker`, `find_leaks`; `ai/evidence.py` · `build_pack`; `api.require_merchant`; `app/session.py` · `require_scope` | `test_masking.py`, `test_isolation.py`, `test_evidence.py`, `test_session_scope.py`, `test_ai_client.py::test_live_blocks_pii_before_client` | `team_case.yaml` (`must_not_cite`) |
| P7 | BR-11 | UC-08 | `analyze.py` · `merchant_kpis`; `app/pages/4_Kenh.py`; `app/channel_advice.py` · `recommendations`; `recommend/channels.py` · `recommend`; `api.channel_recommendations` | `test_channels.py`, `test_channel_page.py`, `tests/channels.test.mjs` | `vpbank_services.md`; `recommend/vpbank_catalog.yaml` |
| P5 | BR-12 | UC-07 | `ai/client.py` · `investigate`; `ai/guardrails.py` · `check`; `ai/cache.py`; `ai/investigator.py` · `run_case` | `test_guardrails.py` (G1–G9), `test_ai_client.py`, `test_investigator.py` | `PROMPT_ENGINEERING.md` §7; cache of 35 cases + 3 summaries, `make check-cache` |
| P1, P7 | BR-13 | UC-05, 08 | `analyze.py` · `merchant_kpis`; `api.merchant_overview`; `app/pages/1_Tong_quan.py` | `test_analyze.py`, `test_merchant_overview.py`, `tests/overview.test.mjs` | "Tổng quan" (Overview) for MCH-018, MCH-011 |
| P6 | BR-14 | UC-05 | `linking.py` · `classify_bank_lines` | `test_rules_bank_cash_mkt.py::test_owner_capital_lines_are_flagged_for_aml`, `test_bank_classification_ignores_description_and_bank_ref` | Test |
| P5 | BR-15 | UC-07 | `rules_bank_cash_mkt.py` · `chargeback`; `config.CHARGEBACK_RESPONSE_DAYS` | `test_rules_bank_cash_mkt.py::test_chargeback_ord_01219` | Oracle E24 |
| P5 | BR-16 | UC-10 | `api.approve`; `app/pages/3_Chi_tiet_ca.py` | `test_governance.py::test_reject_closes_the_action` | Audit includes the rejection reason |
| P5 | BR-17 | UC-07 | `api.case_tickets`; `app/pages/3_Chi_tiet_ca.py` | `test_case_page.py` (tickets per case, PII masked, other shops blocked) | ORD-01219 MCH-001 |
| P5 | BR-18 | UC-07 | `ai/evidence.py` · `build_pack(extra_layers)`; `ai/investigator.py` · `_round_two` | `test_investigator.py::test_second_round_fetches_requested_records_once`, `test_evidence.py::test_second_round_pack_stays_in_merchant` | ORD-00408: the AI asked for one layer, no new record, so no second pass |
| P6 | BR-19 | UC-05 | `analyze.py` · `bank_signals`; `api.bank_signals`; `app/welcome/guide.js` · `bankCard` | `test_analyze.py`, `test_merchant_overview.py`, `tests/overview.test.mjs` | "Tổng quan" (Overview) for MCH-018 |
| P5 | BR-20 | UC-10 | `followup.py` · `follow_up`, `chargeback_deadline`; `api.follow_up_cases`; `app/pages/5_Phe_duyet.py` | `test_followup.py` | "Phê duyệt" (Approvals) |
| P1 | BR-21 | UC-05 | `ai/owner_summary.py` · `check` (S1–S6), `summary`; `api.owner_summary` | `test_owner_summary.py` | `ai_cache/owner_summary/` 3 demo shops |
| — | BR-22 | — | `server.py` | `test_server.py` | `docs/openapi.json` |
| P6 | NFR-03 | UC-07 | `config.ai_mode`; `ai/config.py` · `make_client` | `test_ai_client.py::test_off_does_not_load_prompt_or_create_sdk`, `test_smoke.py::test_ai_mode_is_off_in_tests` | `AI_MODE=cache` by default |
| P5 | NFR-05 | UC-01, 10 | No executing function; G4 | `test_governance.py::test_no_function_executes_anything`, `test_guardrails.py::test_g4_replaces_execution_language` | Final status `ready_manual` |
| P1 | NFR-07 | — | Rules do not read description columns | `test_forecast.py::test_shuffled_rows_give_identical_forecasts`, `test_qa08_sqlite_shuffle.py`, `test_rules_*.py::test_rules_never_read_free_text_columns` | [Case p.7] |
| P6 | NFR-01, 02 | UC-04 to 07 | Same as BR-10 | Same as BR-10 | — |
| — | NFR-08 | — | `pipeline.py` · `run` | `test_pipeline.py::test_full_run_is_fast` | 0.85 seconds at `v1.0.0-rc1` (`docs/qa/QA-11.md`) |

---

## Appendix A · Market sources (`research_log.xlsx`, accessed 13/12/2026; L23–L34 accessed 23/12/2026)

Titles of Vietnamese-language sources are translated; URLs are unchanged.

| ID | Organisation | Title | URL | Publication date |
|---|---|---|---|---|
| L01 | VOH | From 1/1/2026, lump-sum tax officially abolished, moving to tax declaration (old VND 500 million line, replaced by L23) | https://voh.com.vn/kinh-te/tu-112026-chinh-thuc-bo-thue-khoan-chuyen-sang-ke-khai-thue-642709.html | 01/01/2026 |
| L02 | VCCI (Government News article) | One million more enterprises: Great potential from 5 million household businesses | https://www.vcci.com.vn/tin-tuc/them-mot-trieu-doanh-nghiep-tiem-nang-lon-tu-5-trieu-ho-kinh-doanh | 12/04/2025 |
| L03 | VCCI (Investment Newspaper article) | Accounting for nearly 98% of all enterprises, where do SMEs stand in the economy | https://www.vcci.com.vn/tin-tuc/chiem-gan-98-tong-so-doanh-nghiep-doanh-nghiep-nho-va-vua-dang-o-dau-trong-nen-kinh-te | 28/02/2025 |
| L04 | National Statistics Office | Picture of Vietnamese enterprise development in 2025 | https://www.nso.gov.vn/du-lieu-va-so-lieu-thong-ke/2026/01/buc-tranh-phat-trien-doanh-nghiep-viet-nam-nam-2025/ | 12/01/2026 |
| L05 | Vietnam Investment Review | Vietnam's digital economy to touch $39 billion in 2025 | https://vir.com.vn/vietnams-digital-economy-to-touch-39-billion-in-2025-141430.html | 26/11/2025 |
| L06 | VnEconomy | Vietnam e-commerce 2025: Reaching USD 31 billion… | https://vneconomy.vn/techconnect/thuong-mai-dien-tu-viet-nam-2025-can-moc-31-ty-usd-san-sang-cat-canh-xuat-khau-truc-tuyen.htm | 18/12/2025 |
| L07 | VCCI (Vietnam Financial Times article) | Lump-sum tax for household businesses abolished from 1/1/2026 | https://www.vcci.com.vn/tin-tuc/bo-thue-khoan-voi-ho-kinh-doanh-tu-1-1-2026 | 19/05/2025 |
| L08 | VOH | (same as L01; old VND 500 million line, replaced by L23) | (same as L01) | 01/01/2026 |
| L09 | National Statistics Office (reposted from Government News) | Abolishing lump-sum tax: Household businesses enter a new stage of development | https://www.nso.gov.vn/tin-tuc-khac/2025/06/xoa-thue-khoan-ho-kinh-doanh-buoc-vao-giai-doan-phat-trien-moi/ | 02/06/2025 |
| L10 | PwC Vietnam | New rules on personal data protection | https://www.pwc.com/vn/vn/publications/legal-news-brief/20260128-new-rules-personal-data-protection.html | 28/01/2026 |
| L11 | VCCI (Asia Legal / Investment Newspaper article) | Personal Data Protection Law: Notes on the new legal framework for businesses | https://vcci.com.vn/tin-tuc/luat-bao-ve-du-lieu-ca-nhan-luu-y-ve-hanh-lang-phap-ly-moi-cho-doanh-nghiep | 15/01/2026 |
| L12 | EY Vietnam | Legal flash news March 2026 · Decree 356/2025/NĐ-CP | https://www.ey.com/vi_vn/technical/tax/tax-and-law-updates/nghi-dinh-so-356-2025-nd-cp-quy-dinh-chi-tiet-mot-so-dieu-va-bien-phap-thi-hanh-luat-bao-ve-du-lieu-ca-nhan | 03/03/2026 |
| L13 | Banking Review (State Bank of Vietnam) | Non-cash payment activity exceeds many targets | https://tapchinganhang.gov.vn/hoat-dong-thanh-toan-khong-dung-tien-mat-vuot-nhieu-muc-tieu-de-ra-16975.html | 02/02/2026 |
| L14 | Sai Gon Giai Phong newspaper | Value of non-cash payments in 2025 reaches 28 times GDP | https://www.sggp.org.vn/gia-tri-thanh-toan-khong-dung-tien-mat-nam-2025-tang-gap-28-lan-gdp-post836575.html | 02/02/2026 |
| L15 | Financial and Monetary Market Review | Non-cash payments boom, QR code transactions up 150.67% in value | https://thitruongtaichinhtiente.vn/thanh-toan-khong-dung-tien-mat-bung-no-giao-dich-qua-qr-code-tang-150-67-ve-gia-tri-73486.html | 29/10/2025 |
| L16 | NAPAS | NAPAS 2025 Member Organization Conference | https://en.napas.com.vn/napas-2025-member-organization-conference-184260317124736875.htm | 21/11/2025 |
| L17 | TGM Research | Vietnam's E-commerce Payment Shift in 2025: From CoD to BNPL | https://tgmresearch.com/vietnam-ecommerce-payment-shift-2025.html | 23/06/2025 |
| L18 | Economics and Finance Review | Payments in e-commerce in Vietnam… for the 2026-2030 period | https://nghiencuu.tapchikinhtetaichinh.vn/thanh-toan-trong-thuong-mai-dien-tu-tai-viet-nam-xu-huong-chuyen-dich-thuan-loi-rui-ro-va-ham-y-chinh-sach-huong-toi-giai-doan-2026-2030-131998.html | 17/12/2025 |
| L19 | Ministry of Industry and Trade (E-commerce and Digital Economy Agency) | Securing e-commerce transactions towards sustainable e-commerce development | https://moit.gov.vn/tin-tuc/chuyen-doi-so/dam-bao-giao-dich-trong-thuong-mai-dien-tu-huong-den-phat-trien-thuong-mai-dien-tu-ben-vung.html | 15/03/2024 |
| L20 | Doanh nhan Phap luat (Zing article) | Experts warn of risks when authorising delivery companies to collect payment on your behalf | https://doanhnhan.baophapluat.vn/chuyen-gia-canh-bao-rui-ro-khi-uy-quyen-cho-hang-giao-nhan-thu-tien-ho-7617.html | 10/09/2018 |
| L21 | Sapo (blog) | What is COD reconciliation? Standard process, formulas and how to manage it when selling multi-channel | https://www.sapo.vn/blog/doi-soat-cod | 14/08/2026 |
| L22 | Sapo (reposted from Tien Phong newspaper) | What worries many household businesses most today is not necessarily tax | https://www.sapo.vn/bao-chi-noi-ve-sapo/Dieu-khien-nhieu-ho-kinh-doanh-lo-nhat-hien-nay-khong-han-la-thue-a2822.html | 28/07/2026 |
| L23 | Government policy portal (xaydungchinhsach.chinhphu.vn) | Full text of Decree 141/2026/NĐ-CP on tax policy for household and individual businesses; corporate income tax | https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-dinh-so-141-2026-nd-cp-nang-nguong-doanh-thu-khong-phai-chiu-thue-len-1-ty-dong-119260504154326455.htm | 25/05/2026 |
| L24 | Government News (baochinhphu.vn) | Raising the tax-free revenue line, a boost for household and individual businesses | https://baochinhphu.vn/nang-nguong-doanh-thu-mien-thue-cu-hich-cho-ho-va-ca-nhan-kinh-doanh-102261126111704031.htm | 28/11/2026 |
| L25 | Banking Times (Thời báo Ngân hàng) | Banks help household businesses review their revenue | https://thoibaonganhang.vn/ngan-hang-ho-tro-ho-kinh-doanh-ra-soat-doanh-thu-191794.html | 10/12/2026 |
| L26 | Tiền Phong newspaper | Household businesses stop trading over tax procedures: the Ministry of Finance responds | https://tienphong.vn/ho-kinh-doanh-con-vuong-thu-tuc-thue-phai-ngung-hoat-dong-bo-tai-chinh-len-tieng-post1863479.tpo | 29/07/2026 |
| L27 | State Bank of Vietnam (text read on LuatVietnam) | Circular 18/2024/TT-NHNN on bank card operations, Article 19 | https://luatvietnam.vn/tai-chinh/thong-tu-18-2024-tt-nhnn-cua-ngan-hang-nha-nuoc-viet-nam-quy-dinh-ve-hoat-dong-the-ngan-hang-358546-d1.html | in force 01/07/2024 |
| L28 | EY Vietnam | Decree 330/2026/NĐ-CP on sanctions for personal data protection (legal alert) | https://www.ey.com/content/dam/ey-unified-site/ey-com/vi-vn/technical/tax/documents/ey-vn-decree-330-providing-sanctions-for-personal-data-protection.pdf | 10/2026 |
| L29 | Sapo | Feature update pages: reconciliation slip; marketplace reconciliation file import; shipping reconciliation on the waybill list. Sapo Express product page (undated) | https://www.sapo.vn/cap-nhat-tinh-nang/dieu-chinh-nghiep-vu-tinh-nang-phieu-doi-soat · https://www.sapo.vn/cap-nhat-tinh-nang/nhap-file-doi-soat-kenh-san-tmdt · https://www.sapo.vn/cap-nhat-tinh-nang/Doi-soat-van-chuyen-tren-danh-sach-van-don · https://sapo.vn/sapo-express.html | 31/03/2025 · 25/06/2025 · 03/12/2025 |
| L30 | MISA eShop | Sales management software for marketplaces; online sales management software | https://www.misaeshop.vn/7216/phan-mem-quan-ly-ban-hang-san-thuong-mai-dien-tu · https://www.misaeshop.vn/25507/phan-mem-quan-ly-ban-hang-online/ | 17/03/2025 · 29/04/2026 |
| L31 | GHTK (blog) | What is reconciliation? | https://ghtk.vn/blog/doi-soat-la-gi/ | 06/10/2025 |
| L32 | VPBank | Shop Thịnh Vượng Pro: an upgraded version for running a household business on one platform | https://www.vpbank.com.vn/tin-tuc/tin-vpbank/2026/shop-thinh-vuong-pro-phien-ban-nang-cap-toan-dien-giup-toi-uu-moi-nhu-cau-quan-ly-van-hanh-cua-ho-kinh-doanh-tren-mot-nen-tang | 02/07/2026 |
| L33 | Sapo | Feature update page: VietQR Pro transfer code per order | https://www.sapo.vn/cap-nhat-tinh-nang/lay-ma-chuyen-khoan-VietQR-Pro | 31/03/2025 (last updated) |
| L34 | SePay | Virtual accounts per order | https://sepay.vn/en/tai-khoan-ao-theo-don-hang.html | undated |
| S1 | VPBank | Fee schedule for VPBank payment acceptance services (PDF, effective 01/08/2026) | https://www.vpbank.com.vn/-/media/tin-tuc/2026/BIEU-PHI-CAC-DICH-VU-THANH-TOAN-CHAP-NHAN-THE.pdf | 24/07/2026 |
| S3 | Doanh nhan Phap luat Viet Nam | VPBank SME: One MerchantQR code, accepting payments from accounts, cards and e-wallets | https://doanhnhan.baophapluat.vn/vpbank-sme-mot-ma-merchantqr-nhan-thanh-toan-tu-tai-khoan-the-den-vi-dien-tu.html | 04/09/2026 |

S1 and S3 were accessed 14/12/2026; the other VPBank pages (S2, S4–S6) are in section 5 of `docs/business/vpbank_services.md`. Sources of the financial model (W1, N1, V1, T1) are in the `Sources` sheet of `financial_model.xlsx`.

## Appendix B · Open Q&A

Details in `docs/business/qa_questions.md`. Questions affecting the BRD: Q01–Q03 (partial/held, card with unclear rail), Q04 (order mis-mapping), Q05 (several problems on one order), Q08–Q10 (books fixes, threshold, duplicate capture), Q11 (chargeback deadline), Q13 (VPBank fees, SLA). The defaults currently used are in §5 and §6.3.

## Appendix C · Glossary

| Term | Meaning |
|---|---|
| Contractual net | The amount the shop should receive for an order, after all contractual fees and withholding |
| Payout / settlement | The payment a gateway, platform or carrier makes back to the shop |
| Grace | 1 extra business day of allowed delay; only past grace does it count as late |
| IN_TRANSIT | Money in transit, not yet overdue; no action needed |
| Exposure | Money currently affected. Positive: the shop is short. Negative: the shop holds a surplus, usually customer money |
| `ready_manual` | Enough approvers; a person carries it out outside the system |
| Maker-checker | One person prepares, another approves |
| PII | Buyer personal information (name, phone number, address) |
| RM | VPBank relationship manager: the bank officer who looks after the shop |
| CASA | Current and savings account deposits (non-term deposits) |
