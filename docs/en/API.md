# API Specification · `mra.api`

**Internal interface (Python).** A thin HTTP layer (FastAPI, §6) wraps exactly these functions and adds no logic. The Streamlit app (`app/`) and the HTTP layer get
all merchant data through `src/mra/api.py` and never read SQLite directly; the CLI (`mra.cli`) and the tests also call the engine modules. Partners (payment gateways, marketplaces, carriers,
banks) are all **simulated** with the organisers' read-only SQLite data. Claude is only called in `AI_MODE=live` when
building the cache, never from the app. Call flow: five sequence diagrams, `sequence_1` to `sequence_5`, in [`docs/en/diagrams/`](diagrams/).

Simulated login: the HTTP layer trusts the shop header (`X-Merchant-Id`). Real login and permissions are planned for Round 3.

General conventions:

- Every function listed below except `merchant_ids()` takes `merchant_id`. A record that does not belong to that merchant, or does not exist → `ScopeError`
  (the same error in both cases, so it does not reveal which shop a record belongs to).
- Returns plain `dict`/`list`; dates as `YYYY-MM-DD`; money is an integer in VND, positive exposure = the shop needs to
  claim, negative = the shop is holding customer money.
- There is no execution function. A proposal moves `proposed → ready_manual` when it needs one approver, and
  `proposed → approved_1 → ready_manual` when it needs two. While it still waits for approval it can be `rejected`; editing the draft returns it to `proposed`.

## 1. Run reconciliation

| Function | Input | Main output | Errors |
|---|---|---|---|
| `merchant_ids()` | — | List of merchant IDs (no names) | Data error (see §5) |
| `merchant_overview(merchant_id)` | merchant | 4 money tiles: Money in transit, Money at risk, Customer money, Books to fix; `matched_count`, `unclassified_count`, `top_actions` (first 3 cases in the queue) | `ScopeError` |
| `merchant_kpis(merchant_id)` | merchant | `overall`, `by_channel`, `bank`: match rate (fully matched orders ÷ orders with a payout date on or before the cut-off; orders still inside grace count as not yet matched), effective fee, deductions, settlement speed, open exposure, debt aging | `ScopeError` |
| `exception_queue(merchant_id, include_in_transit=False, **filters)` | filters `code`, `owner_team`, `priority`, `aging_bucket` (1 value or a list) | Exception cases ordered P1 first, largest \|exposure\| first; IN_TRANSIT hidden by default, NONE never included | `ScopeError`; unknown filter → `ValueError` |
| `channel_recommendations(merchant_id)` | merchant | Channel proposals `keep`/`switch`/`add` (dropping a channel is left to the owner; no current rule proposes it), `reason_vi` citing the shop's counts, `option_rank`, `vpbank_option` (service, comparison, conditions, dated fee source); for marketplace channels it is MerchantQR for repeat buyers who order outside the marketplace | `ScopeError` |
| `bank_signals(merchant_id)` | merchant | 5 signals the bank cares about: refund rate, money deducted for card disputes, payments not matching an order, money the shop owner tops up themselves (`owner_topups`: a source-of-funds signal; not an AML alert), money of unknown origin; each signal has `source`, `records`, `amount_vnd`; `consent_active`. None of the five signals is in the consent package (§4) | `ScopeError` |
| `owner_summary(merchant_id)` | merchant | AI summary for the shop owner `{title_vi, summary_vi, first_step_vi}` from a cache that passed checks S1–S6, or `None` (the UI uses a pre-written template and labels it clearly as a template) | `ScopeError` |
| `bank_lines(merchant_id, kinds=None)` | statement line type | Classified statement lines (`payout`, `owner_capital`, `interest`…), `revenue` flag, `aml_flag` (owner top-up marked as a source-of-funds signal; not an AML alert); no memo text, no account numbers | `ScopeError` |

Running all 2,400 orders outside the app: `make pipeline` (`mra.pipeline.run`) writes `reports/run_summary.json` and
the `cases`/`actions` tables in `data/work/results.sqlite`.

## 2. Investigate a case

| Function | Input | Main output | Errors |
|---|---|---|---|
| `forecast(order_id, merchant_id)` | order | `contractual_net_vnd`, `expected_payout_date`, `grace_end_date`, `rail`, `rail_unresolved`, `reference_net_vnd`, `reference_payout_date`; without a successful capture the contractual net and payout date are null, but held or partial payments may still have the two reference fields | `ScopeError` |
| `case(order_id, merchant_id)` | order | `case_id`, `primary_code`/`primary_name`, `secondary_codes`, `is_exception`, `loss_stage`, `exposure_vnd` (+ `case_exposure_vnd`), `owner_team`, `priority`, `days_overdue`, `next_check_date`, `evidence_ids`, `needs_review`, `missing_evidence`, `actions[]` (type, recipient, amount, journal entry, number of approvers, draft, status, approval slips), `follow_up` (`dang_theo_doi` = being tracked, with `recheck_date`; `da_dong` = closed; or `None` while a proposal still awaits approval, when every proposal was rejected, or when the case has no proposal; the exception is a case that now matches (NONE) and had at least one fully approved proposal earlier, which returns `da_dong`; some cases do not, see "When a case shows as closed" below), `chargeback_deadline` (`deadline`, `days_left`, `level`; only cases with CHARGEBACK) | `ScopeError` |
| `money_path(order_id, merchant_id)` | order | Order → payment → COD waybill → settlement line → bank statement → books; `bank_candidates` for unattached transfers (`shared` flag when one credit is a candidate for several orders) | `ScopeError` |
| `ai_analysis(order_id, merchant_id)` | order | `source` (`off`, `cache`, `live`, `fallback`), `result` (`InvestigationResult` after guardrails, or `None`), `violations` (G1–G9), `round` (1; 2 only when the AI asked for more evidence, the app found new records and a second answer is saved), `requested` (evidence layers the AI asked for), `added` (record IDs added in round 2) | `ScopeError` |
| `case_tickets(order_id, merchant_id)` | order | Operations tickets for every order in the case, PII masked, sorted by open date; read-only, does not create tickets | `ScopeError` |

**Missing evidence:** `case` still returns the rule's conclusion, with `needs_review = True` and `missing_evidence`;
transfers with several candidates are left for a person to choose. **AI timeout or error** (refusal, broken JSON, `max_tokens`,
cache miss, unsafe pack, guardrail violation other than G7): `ai_analysis` returns `result = None`; the UI still
shows the evidence, the calculation, the rule's proposal and the label **"Chưa có phân tích AI"** (No AI analysis yet). Only a G7 disagreement is
shown next to the rule's conclusion, and the rule is the default. `ai_analysis` returns the saved AI text verbatim, without
filtering sentences that state a wrong number of approvers (only the case detail page filters them for display); always take
the number of approvers from `actions[].required_approvals` of `case`.

**Refund completed but revenue not fully reversed in the books:** an order with a `completed` refund is never NONE until its
debits to accounts 511 and 3331 together reach the refunded amount (at most the invoice receivable). When no other rule
catches it, the order is UNCLASSIFIED with the reason and is not shown as closed.

**When a case shows as closed:** an approved case returns `da_dong` when a later data load matches it. This was tested with two
loads on a late settlement. Some cases do not return `da_dong` after the books are corrected. An
`ORDER_MAPPING_ERROR` pair is then checked as two separate orders with new `case_id`s and leaves `follow_up_cases`. An order
whose refund was deducted on a settlement goes to a person as UNCLASSIFIED. Duplicate-payment, `CHARGEBACK` and
`CASH_DRAWER_SHORT` cases stay `dang_theo_doi` after a refund or a books entry.

## 3. Approve proposals

| Function | Input | Main output | Errors |
|---|---|---|---|
| `pending_actions(merchant_id)` | merchant | Proposals in `proposed`/`approved_1` in queue order, `approvals_done`/`required_approvals` | `ScopeError` |
| `follow_up_cases(merchant_id)` | merchant | Cases where every proposal that was not rejected has all its approvals (at least one approved): `follow_up` being tracked (recheck date) or closed (the engine re-ran and no longer finds a mismatch). Also includes cases that now match (NONE), where the engine has no proposal left, and that had at least one fully approved proposal earlier: closed (exceptions: "When a case shows as closed", §2). With `chargeback_deadline` | `ScopeError` |
| `eligible_approvers(action_id, merchant_id, *, teams=None)` | proposal | Names allowed to approve the next step (empty if already finalised) | `ScopeError` |
| `approve(action_id, approver, merchant_id, decision="approve", comment="")` | `decision`: `approve` or `reject` | `action`, `status`, `step` (1 or 2), `audit_event_id` | `ScopeError`; `ApprovalError` (reject without a reason, missing name, person not in `config/users.yaml`, approver 1 not in `owner_team`, approver 2 not the shop owner/chief accountant/service accountant, same person twice, is the maker, proposal already finalised, the other alternative of a PARTIAL_PAYMENT case already approved); `RuntimeError` (proposal just changed) |
| `edit_draft(action_id, editor, merchant_id, draft_text)` | new draft | `action`, `status` (back to `proposed`), `audit_event_id`; the editor becomes the maker. No screen in the MVP uses it yet | `ScopeError`; `ApprovalError` (already finalised, empty draft, unknown person) |

2 approvers are needed when the amount is **above** VND 1,000,000 or the books change. All approvals in place → `ready_manual`: "sẵn sàng thực
hiện thủ công ngoài hệ thống" (ready to be carried out manually outside the system). If the proposal's content or
status changed after it was read (edited in another session, or two people deciding at the same time) → `RuntimeError`, nothing is recorded, and the UI asks the user to look at the proposal again.

`comment` is masked before it is stored in the approval slip and the audit log: buyer names become `KH-XXXX` tokens; emails and
runs of 9 or more digits (phone and account numbers) that are not attached to a letter or to an ID prefix such as `ORD-` become `[đã ẩn]` (hidden). Amounts of VND 100,000,000 or more written in a comment are therefore hidden too.

A PARTIAL_PAYMENT case has two alternative proposals (collect the rest, or reduce the receivable). Once one of them has an approval,
the other can only be rejected.

## 4. Consent and audit

| Function | Input | Main output | Errors |
|---|---|---|---|
| `record_consent(merchant_id, by, purpose=PURPOSE_FINANCING)` | shop owner | Consent record + 1 audit_event `consent_granted` | `ScopeError`; `ValueError` (not the merchant's shop owner, unknown purpose) |
| `revoke_consent(merchant_id, consent_id, by)` | consent ID | Revoked record + audit `consent_revoked` | `ScopeError` (another shop's consent); `ValueError` (already revoked) |
| `consents(merchant_id)` | merchant | Consent history, `active` flag | `ScopeError` |
| `verified_revenue_share(merchant_id, requested_by=…, purpose=…, role="bank_rm", *, owner_consent_id=None)` | requester and the role written to the audit; `owner_consent_id` (keyword only) when the shop owner prepares the summary, the role then comes from `config/users.yaml` | Verified order count, verified net amount and the monthly split (NONE orders), plus in-transit amount, open exposure, and owner capital and interest totals for internal use. Of these amounts, the screen of the VPBank relationship manager (RM) and the consent package offered for download show nothing beyond the first group (`app/Home.py`; `app/permissions_ui.py`, `PACKAGE_FIELDS`). No HTTP route exposes this function. Audit `verified_revenue_shared`. Not sent anywhere | `ScopeError`; `ConsentError` when there is no consent or it has been revoked; `ValueError` when the requester is missing or the purpose is unknown. With `owner_consent_id`: `ApprovalError` when the person is not in `config/users.yaml`, `ConsentError` when the caller is not the shop owner or the ID is not the active consent |
| `audit_log(merchant_id, case_id=None, actor=None, event=None, date_from=None, date_to=None)` | filters | Events: time, person, role, action, case, source records, before/after | `ScopeError` (another shop's case) |

## 5. Data errors and error codes

| Error | When | Behaviour |
|---|---|---|
| `ScopeError` (`PermissionError`) | Wrong merchant, ID does not exist | The case page shows "Không tìm thấy đơn trong phạm vi cửa hàng và vai trò hiện tại." (No order found within the current shop and role), shows nothing from other shops |
| `ApprovalError` (`ValueError`) | Approval rule broken | Shows the reason, no approval slip recorded |
| `RuntimeError` | The proposal changed after it was read | Nothing recorded; the user is asked to reopen the case |
| `ConsentError` (`PermissionError`) | No consent yet | Share button locked |
| `FileNotFoundError`, `ValueError` from `mra.loader` | SQLite missing, table missing, empty money column | Stops; rerun `make setup` (checks md5 + row counts of 18 files) |
| UNCLASSIFIED order | Engine cannot assign a code | `make pipeline` exits with code 1; currently 0 orders |
| `NotImplementedError` | `case` on an UNCLASSIFIED order (currently 0 orders) | UI shows "Chưa phân loại" (Unclassified) with the reason; a person has to look at the order |

## 6. HTTP (FastAPI)

`make api` runs `uvicorn mra.server:app` on `127.0.0.1:8000`; interactive docs at `/docs`, pre-exported schema
at [`docs/openapi.json`](../openapi.json) (`make openapi`). Each route calls one function above; the approve route first calls `pending_actions`, so a proposal the engine has changed or withdrawn is handled before the vote.

| Route | Function |
|---|---|
| `GET /merchant-overview`, `/merchant-kpis`, `/bank-signals`, `/owner-summary` | `merchant_overview`, `merchant_kpis`, `bank_signals`, `owner_summary` |
| `GET /exception-queue` (filters `code`, `owner_team`, `priority`, `aging_bucket`, `include_in_transit`) | `exception_queue` |
| `GET /orders/{order_id}/case`, `/forecast`, `/money-path`, `/ai-analysis`, `/tickets` | `case`, `forecast`, `money_path`, `ai_analysis`, `case_tickets` |
| `GET /pending-actions`, `/follow-up-cases`, `/audit-log`, `/consents` | `pending_actions`, `follow_up_cases`, `audit_log`, `consents` |
| `POST /actions/{action_id}/approve` (`approver`, `decision`, `comment`) | `approve` (the only write route) |

**Example (shortened: the real response has more fields).** The customer was charged twice, so the exposure is negative: the shop holds VND 922,807 of customer money.

```
GET /orders/ORD-00373/case
X-Merchant-Id: MCH-011

200 OK
{
  "case_id": "CASE-ORD-00373",
  "merchant_id": "MCH-011",
  "primary_code": "DUPLICATE_CAPTURE",
  "loss_stage": "excess",
  "exposure_vnd": -922807,
  "owner_team": "payment_ops",
  "priority": "P1",
  "needs_review": false,
  "evidence_ids": ["ORD-00373", "PAY-000368", "PAY-000369", "..."]
}
```

**Example: approve a proposal (shortened).** No earlier call is needed: the route first refreshes the shop's proposals from the engine, then records the vote. Approving the same proposal again returns 422.

```
POST /actions/CASE-ORD-00047-A1/approve
X-Merchant-Id: MCH-018
{"approver": "Ops vận chuyển 1", "decision": "approve", "comment": ""}

200 OK
{
  "action": {"type": "claim", "amount_vnd": 418460, "required_approvals": 1, "status": "ready_manual"},
  "status": "ready_manual",
  "step": 1,
  "audit_event_id": 1
}

422, for example a rejection without a reason
{"detail": "Từ chối phải ghi lý do để người làm đề xuất biết cần sửa gì"}
```

The message means: a rejection must give a reason, so the proposer knows what to fix. A missing `X-Merchant-Id` header or a badly formed body also returns 422; `detail` is then a list.

Another shop's ID in the header returns 403; an unknown shop returns 404.

- The required header `X-Merchant-Id` is a **simulated** session scope, not authentication: local use only.
- Error codes: shop does not exist → 404; `ScopeError` (another shop or ID does not exist, the same error) → 403;
  `ApprovalError`/`ValueError` → 422 (including approving both alternatives of a PARTIAL_PAYMENT case); proposal changed or
  decided by someone else in the meantime → 409.
- There are no routes for moving money, posting to the books, editing drafts, recording consent or sending messages. The AI only reads, according to `AI_MODE`.
