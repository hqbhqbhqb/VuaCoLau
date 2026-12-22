# Use Cases & User Stories · Merchant Revenue Assurance Agent · Vua Cỏ Lau

Hack4Biz Season 1 · Round 2 · Topic 2 (Case by VPBank). This document is the same content as BRD §2
(stakeholders) and §8 (use cases), issued separately as the organisers list it as its own deliverable. Each
use case maps to requirements and tests in BRD §9 (traceability matrix, UC column). Source labels such as [Case],
[Dataset] and [Assumption] are defined at the top of the BRD.

## 1. Actors

| Stakeholder | Role in the app | Needs | How the app meets them |
|---|---|---|---|
| **Household owner / shop owner** | `owner` · sees every screen of their own shop · step-2 approval · records consent | Know the money sold and the money received; which actions are needed; simple checks | "Tổng quan" (Overview) with 4 money tiles; priority queue; plain-language explanations; only the shop owner records or withdraws consent |
| **Accountant / outsourced accountant** | `accountant` · sees every screen · step-2 approval | Reconcile many channels; fix the books; prepare claims | "Path of the money" strip (Order → Payment → Settlement → Statement → Books); balanced Debit/Credit journal entry drafts; claim drafts with evidence |
| **Operations teams** (payment operations, shipping, marketplaces; bank reconciliation; store finance; store management) | `approver` · picks 1 team · step-1 approval, only for their own team's proposals | Know which cases are theirs, whom to claim from, how much, with what evidence | Each case has an owning team, recipient, amount, re-check date; the "Phê duyệt" (Approvals) screen filters by team |
| **VPBank bank RM** | `bank_rm` · view only, no approval | Understand collection problems; suggest services; trustworthy revenue figures for credit limit assessment | Sees verified revenue **only while** the shop owner's consent is active; cannot open order details |
| **Payment gateways, carriers, marketplaces** | **Recipients** of proposals; do not use the app | Accurate claims with evidence and masked buyer data | Claim drafts state the contractual amount, due date, transaction ID; buyer names masked |
| **VPBank (institution)** | Product owner | CASA, lending basis, cross-selling; lower processing time and cost to serve [Case p.10] | See BRD §7.3 |

---

## 2. Use cases and user stories

Common conditions: official data, `AI_MODE=cache`, cut-off date 02/12/2026.

**UC-01 · Claim overdue COD money (ORD-00047, MCH-018)**
- *As an approver on the shipping operations team, I want to know how much J&T still owes the shop and how long it is overdue, so I can send a claim with evidence.*
- Given a COD order where the carrier has collected from the customer but not remitted. When the case is opened. Then:
  - net VND 418,460; payout 14/09/2026; grace end 15/09/2026; 78 days overdue;
  - COD_NOT_REMITTED, P2, exposure VND +418,460, shipping operations team;
  - 1 proposal: claim VND 418,460 from J&T (net after carrier fee), **1 approver**;
  - approval by name → `ready_manual` and exactly 1 audit row; the system sends nothing.

**UC-02 · Refund a customer charged twice (ORD-00373, MCH-011)**
- *As an accountant, I want to see immediately when a customer was overcharged, so I can pay it back before the customer complains.*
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
  - the top 3 tasks are the top 3 exceptions in the queue; for MCH-011 the first case is ORD-00373;
  - period-level withholding is shown separately from order-level withholding; every row belongs to the correct merchant.

**UC-06 · Priority queue**
- *As an accountant, I want the list of cases in the order they need handling, so I do the important work first.*
- When "Ngoại lệ" (Exceptions) is opened. Then sorted by priority → |exposure| → days overdue → case ID; customer money first; IN_TRANSIT and NONE hidden by default; orders of other merchants cannot be opened.

**UC-07 · Investigate a case with an AI explanation**
- *As an accountant, I want a short explanation with evidence, so I can trust the conclusion without tracing every file myself.*
- When "Chi tiết ca" (Case detail) is opened. Then:
  - the engine conclusion and the AI explanation are shown side by side; every reasoning step cites a record ID that is in the pack;
  - AI differs from the engine (primary code, exception, loss stage) → both are shown, tagged "cần người xem" (needs review);
  - AI error or no cache → the engine conclusion is shown, and no template is shown as if it were an AI result;
  - no real buyer names in content sent to the model, logs or cache.

**UC-08 · Channel suggestions and VPBank options (MCH-018, MCH-011, MCH-005)**
- *As a shop owner or accountant, I want to know which channels to keep, switch or add, so money arrives faster and cheaper.*
- When "Kênh thanh toán" (Payment channels) is opened. Then:
  - each channel shows order count, share, effective fee, settlement speed, error rate;
  - each suggestion has an action, a reason from KPIs, and a rank; dropping a channel is left to the owner, the current rules never propose it;
  - a suggestion that names a non-VPBank service → shows the closest VPBank card, a comparison, the conditions under which VPBank is better, and a dated fee source or [Assumption]; sandbox fees are not used;
  - API error → shows an error state, and does **not** substitute an example.
- Real example: MCH-005 #1 — 5 POS orders paid by manual transfer, 2 payments already received but not yet linked to an order → add per-order QR (VPBank MerchantQR card); SFOOD platform channel → keep, no VPBank card.

**UC-09 · Shop owner consents to sharing verified revenue**
- *As a shop owner, I want to decide for myself when the bank can see my verified revenue, so I can apply for a credit limit and still be able to withdraw consent.*
- Given an RM opens a merchant's session. Then:
  - no consent → the RM sees "Cửa hàng chưa đồng ý chia sẻ hoặc đã thu hồi sự đồng ý" (The store has not consented to sharing or has withdrawn consent), with no figures;
  - the shop owner records consent (purpose: share verified revenue to assess a credit limit) → the RM sees revenue and order count;
  - withdrawal → the RM is blocked on the next view;
  - only the shop owner of that merchant can record/withdraw; other purposes are rejected; the audit has 3 events (consent, share, withdrawal), each row carrying the consent ID.
- "Quyền chia sẻ" (Sharing permissions) screen (`7_Dong_y.py`): the "Chuẩn bị gói chia sẻ (mô phỏng)" (Prepare sharing pack (simulated)) button stays locked until the shop owner ticks consent; accountants can only view.

**UC-10 · Two-step approval, rejection with a reason**
- *As a chief accountant, I want every books fix approved by two different people, so nobody proposes and then approves their own change.*
- Given a proposal that fixes the books or is > VND 1,000,000. Then:
  - the step 1 approver belongs to the owner team; the step 2 approver differs from the step 1 approver and from the person who edited the draft; editing a draft invalidates earlier approvals;
  - exactly VND 1,000,000, no books fix → 1 approver;
  - in a partial payment case the two proposals (collect the rest, or reduce the receivable) are alternatives: once one has an approval, the other can only be rejected;
  - (BR-16) Rejecting with an empty reason field → no audit entry, shows "Từ chối phải ghi lý do để người làm đề xuất biết cần sửa gì" (A rejection must include a reason so the proposer knows what to fix).

**UC-11 · Look up the audit log**
- *As internal control, I want to know who did what, when, and based on which record.*
- Given ORD-00373 already has an approval. When viewing the log in "Chi tiết ca" (Case detail). Then each row has the person, timestamp, event, case ID and source record ID; rows with missing fields are flagged as errors.
