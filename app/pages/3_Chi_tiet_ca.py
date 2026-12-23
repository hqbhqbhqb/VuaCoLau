"""Chi tiết ca (DEV-07, DEV-14).

- Phạm vi cửa hàng và đội duyệt lấy từ phiên đã chọn trên Home.
- Ca cần người xem lại thì hiện cờ và phần bằng chứng còn thiếu.
- Dải "đường đi của tiền": Đơn → Thu tiền/COD → Settlement → Sao kê → Sổ. Đơn chuyển khoản chưa
  gắn được báo có thì cột Sao kê hiện các dòng báo có ứng viên.
- Yêu cầu hỗ trợ (ticket vận hành) của các đơn trong ca, đã che PII (EXT-03). Ca còn đề xuất chờ
  duyệt mà đã có ticket mở thì nhắc cập nhật ticket đó thay vì tạo yêu cầu đòi tiền trùng.
- Đề xuất + nháp; chọn người duyệt theo luật 03 §5.5 (``api.eligible_approvers``) → trạng thái +
  nhật ký audit. Không có nút "thực hiện".
- EXT-04: dòng trạng thái "Đang theo dõi" (ngày kiểm lại) / "Đã đóng" sau khi đủ người duyệt, và
  cảnh báo hạn khiếu nại tranh chấp thẻ.
- Mọi dữ liệu lấy qua ``mra.api`` kèm ``merchant_id``; trang không đọc SQLite trực tiếp.
"""

from __future__ import annotations

from datetime import date, datetime

import streamlit as st
from case_tips import case_tip
from session import TEAMS, require_scope
from ui_style import style_scrollbars

from mra import api
from mra.ai.guardrails import matching_approvals
from mra.config import AS_OF, CHARGEBACK_RESPONSE_DAYS
from mra.fmt import action_status, action_type, dmy, event_label, source_status, vnd, when
from mra.followup import deadline_text
from mra.governance.approvals import team_label

st.set_page_config(page_title="Chi tiết ca", layout="wide")
scope = require_scope()
style_scrollbars()
if scope.role in ("owner", "accountant") and st.query_params.get("source") == "audit":
    st.page_link("pages/6_Audit.py", label="Về nhật ký hoạt động")
if scope.role in ("owner", "accountant") and st.query_params.get("source") == "queue":
    st.page_link("pages/2_Ngoai_le.py", label="Về danh sách đã lọc")
merchant_id = scope.merchant_id
st.title("Chi tiết ca")


def _d(text: str | None) -> str:
    if not text:
        return "—"
    value = datetime.fromisoformat(text) if "T" in text else date.fromisoformat(text)
    return dmy(value)


order_id = st.text_input("Mã đơn", value=st.query_params.get("order", "")).strip().upper()
if not order_id:
    st.page_link("pages/5_Phe_duyet.py", label="Xem danh sách đề xuất chờ duyệt")
    st.stop()

try:
    fc = api.forecast(order_id, merchant_id)
    path = api.money_path(order_id, merchant_id)
except api.ScopeError:
    st.error("Đơn này không thuộc merchant đang chọn.")
    st.stop()

pending_reason = ""
try:
    case = api.case(order_id, merchant_id)
except NotImplementedError as exc:
    case = None
    pending_reason = str(exc)

# ---------------------------------------------------------------------------
# Tóm tắt ca
# ---------------------------------------------------------------------------
if case is None:
    st.info(f"Chưa phân loại — {pending_reason or 'chưa có luật cho đơn này'}.")
else:
    st.subheader(case["primary_name"])
    st.caption(f"Mã lỗi: {case['primary_code']}")
    if tip := case_tip(case):
        st.info(f"**Lộc gợi ý** · {tip}")
    cols = st.columns([1.4, 0.7, 1.4, 1, 1])
    if case["primary_code"] == "IN_TRANSIT":
        cols[0].metric("Đang trên đường", vnd(case["in_transit_vnd"]))
    else:
        cols[0].metric("Chênh lệch", vnd(case["exposure_vnd"], signed=True))
    cols[1].metric("Ưu tiên", case["priority"])
    team = case["owner_team"]
    cols[2].caption("Phụ trách")
    cols[2].write(TEAMS.get(team, team or "—"))
    overdue = case["days_overdue"]
    cols[3].metric("Quá hạn", "—" if overdue is None else f"{overdue} ngày")
    cols[4].metric(
        "Kiểm lại", _d((case["follow_up"] or {}).get("recheck_date") or case["next_check_date"])
    )
    if case["secondary_codes"]:
        st.caption("Mã phụ: " + ", ".join(case["secondary_codes"]))
    if case["needs_review"]:
        missing = "; ".join(case["missing_evidence"]) or "bằng chứng chưa đủ để kết luận"
        st.warning(f"Cần người xem lại: {missing}.")
    follow = case["follow_up"]
    if follow and follow["state"] == "da_dong":
        st.success("Đã đóng: hệ thống chạy lại không còn thấy lệch và không còn tiền phải chờ.")
    elif follow:
        st.info(
            f"Đang theo dõi: không còn đề xuất chờ duyệt. Kiểm lại ngày "
            f"{_d(follow['recheck_date'])}. Ca vẫn mở cho đến khi tiền về đủ."
        )
    if cb := case["chargeback_deadline"]:
        alert = {"passed": st.error, "soon": st.warning}.get(cb["level"], st.info)
        alert(
            f"{deadline_text(cb)}. Hạn giả định: ngày bị ghi nợ + {CHARGEBACK_RESPONSE_DAYS} "
            "ngày, chờ xác minh quy định của tổ chức thẻ."
        )

# ---------------------------------------------------------------------------
# Đường đi của tiền
# ---------------------------------------------------------------------------
st.markdown("#### Đường đi của tiền")
stages = st.columns(5)
order = path["order"]
with stages[0].container(border=True):
    st.markdown("**1. Đơn**")
    st.write(f"{order['order_id']} · {order['channel_code']}")
    st.write(f"Khách phải trả: {vnd(order['customer_payable_vnd'])}")
    st.caption(f"Đặt {_d(order['order_time'])} · {source_status(order['fulfillment_status'])}")

with stages[1].container(border=True):
    st.markdown("**2. Thu tiền / COD**")
    if path["shipments"]:
        for s in path["shipments"]:
            collected = "đã thu" if s["delivered_at"] else "chưa giao"
            st.write(f"{s['carrier']} {collected} {vnd(s['cod_amount_vnd'])}")
            st.write(f"Phí hãng: {vnd(s['carrier_fee_vnd'])}")
            remitted = f"nộp {_d(s['remitted_at'])}" if s["remitted_at"] else "chưa nộp về"
            st.caption(f"Vận đơn {s['tracking_no']} · giao {_d(s['delivered_at'])} · {remitted}")
    elif path["payments"]:
        for p in path["payments"]:
            st.write(f"{p['provider']}: {vnd(p['amount_vnd'])} ({source_status(p['status'])})")
            st.caption(f"{p['payment_id']} · phí {vnd(p['fee_vnd'])} · {_d(p['time'])}")
    else:
        st.warning("Không có giao dịch thu tiền")

with stages[2].container(border=True):
    st.markdown("**3. Settlement**")
    if path["settlement_lines"]:
        total = sum(line["amount_vnd"] for line in path["settlement_lines"])
        ids = sorted({line["settlement_id"] for line in path["settlement_lines"]})
        st.write(f"{len(path['settlement_lines'])} dòng, cộng {vnd(total)}")
        st.caption(", ".join(ids))
    else:
        st.warning("Chưa có settlement")

with stages[3].container(border=True):
    st.markdown("**4. Sao kê**")
    if path["bank_lines"]:
        for b in path["bank_lines"]:
            st.write(f"Báo có {vnd(b['amount_vnd'])}")
            st.caption(f"{b['statement_line_id']} · {_d(b['booking_date'])}")
    elif path["bank_candidates"]:
        window = path["transfer_window"]
        st.write("Báo có chưa gắn vào đơn:")
        for b in path["bank_candidates"]:
            shared = " · cũng khớp đơn khác" if b["shared"] else ""
            st.write(f"{b['statement_line_id']}: {vnd(b['amount_vnd'])}")
            st.caption(f"ngày {_d(b['booking_date'])}{shared}")
        st.caption(
            f"Ứng viên: cùng shop, đúng số khách phải trả, từ {_d(window['start'])} "
            f"đến {_d(window['end'])}"
        )
    else:
        st.warning("Chưa có báo có")

with stages[4].container(border=True):
    st.markdown("**5. Sổ**")
    books = path["books"]
    if books:
        st.write(f"Công nợ còn mở: {vnd(books['open_ar_vnd'])}")
        st.caption(
            f"Đã ghi ngân hàng {vnd(books['bank_booked_vnd'])} · phí {vnd(books['fee_booked_vnd'])}"
        )
    else:
        st.warning("Không có dòng sổ phải thu")

net = path["expected_net_vnd"]
st.caption(
    f"Theo hợp đồng: net {vnd(net)} · payout {_d(path['expected_payout_date'])} · "
    f"hết ân hạn {_d(path['grace_end_date'])} · đã về {vnd(path['received_vnd'])} "
    f"(tính đến hết {dmy(AS_OF)})"
)
if case is not None and case["is_exception"]:
    if case["exposure_vnd"] > 0:
        st.error(f"Số cần đòi: **{vnd(case['exposure_vnd'])}**")
    elif case["exposure_vnd"] < 0:
        st.error(
            f"Chênh lệch đang giữ thừa **{vnd(-case['exposure_vnd'])}**. "
            "Xem mục Đề xuất để kiểm tra số tiền cần hoàn."
        )

if case is None:
    st.stop()

st.markdown("#### Bằng chứng")
st.write(" · ".join(f"`{i}`" for i in case["evidence_ids"]))

st.markdown("#### Phân tích AI")
analysis = api.ai_analysis(order_id, merchant_id)
result = analysis["result"]
if result is None:
    st.info("Chưa có phân tích AI. Xem bằng chứng và đề xuất của hệ thống bên dưới.")
else:
    st.caption("Câu trả lời của Claude đã lưu và qua kiểm tra. Mở trang này không gọi AI.")
    ai_name = api.code_name(result["primary_root_cause"])
    if "G7" in analysis["violations"]:
        st.warning(
            f"AI và hệ thống chưa đồng thuận. AI nghĩ là: {ai_name}. "
            f"Kết luận hệ thống là mặc định: {case['primary_name']}."
        )
    elif result["status"] == "human_review":
        st.warning("AI đề nghị người duyệt xem lại.")
    else:
        st.success(f"AI đồng ý với hệ thống: {ai_name}")
    draft = result["proposed_action"]["draft_text_vi"]
    steps = [step["text_vi"] for step in result["reasoning_steps"]]
    questions = result["questions_for_human"]
    said = [result["owner_summary_vi"], draft, *steps, *questions]
    # Chỉ hiện câu nêu số người duyệt khi số đó đúng với đề xuất của hệ thống.
    shown = {text: matching_approvals(text, case["actions"]) for text in said}
    if summary := shown[result["owner_summary_vi"]]:
        st.text(summary)
    if case["actions"]:
        st.caption(
            "Số người duyệt áp dụng, theo hệ thống: "
            + " · ".join(
                f"{action_type(a['type'])} {a['required_approvals']} người"
                for a in case["actions"]
            )
        )
    if any(shown[text] != text for text in said):
        st.caption("Đã ẩn câu AI nêu số người duyệt không khớp, hoặc không rõ cho việc nào.")
    with st.container(border=True):
        st.markdown("**AI đã đọc gì**")
        for number, step in enumerate(result["reasoning_steps"], start=1):
            st.text(f"{number}. {shown[step['text_vi']] or '(câu đã ẩn)'}")
            st.caption(" · ".join(step["evidence_ids"]))
    if shown[draft]:
        with st.expander("Nháp gợi ý từ AI"):
            st.text(shown[draft])
    request_labels = {
        "bank_candidates": "Sao kê ứng viên",
        "cod_waybill": "Vận đơn COD",
        "refunds_chargebacks": "Hoàn tiền và tranh chấp",
        "ledger": "Sổ kế toán",
        "tickets": "Yêu cầu hỗ trợ",
    }
    asked = [request_labels[key] for key in analysis["requested"]]
    if analysis["round"] == 2:
        st.info(
            f"AI đã xin xem thêm: {' · '.join(asked)}. App lấy thêm "
            f"{len(analysis['added'])} bản ghi của cửa hàng này rồi hỏi AI lượt 2. "
            "Kết luận trên là của lượt 2."
        )
        st.caption("Bản ghi lấy thêm: " + " · ".join(analysis["added"]))
    elif asked and not analysis["added"]:
        st.caption(
            f"AI đã xin xem thêm: {' · '.join(asked)}. Đơn này không có bản ghi nào khác "
            "thuộc nhóm này, nên giữ kết luận lượt 1."
        )
    elif asked:
        st.caption("Bằng chứng AI đề nghị người duyệt kiểm thêm: " + " · ".join(asked))
    for question in filter(None, map(shown.get, questions)):
        st.text(question)

# ---------------------------------------------------------------------------
# Yêu cầu hỗ trợ (ops_tickets) của các đơn trong ca
# ---------------------------------------------------------------------------
st.markdown("#### Yêu cầu hỗ trợ liên quan")
TICKET_STATUS = {"open": "Đang mở", "closed": "Đã đóng"}
tickets = api.case_tickets(order_id, merchant_id)
if not tickets:
    st.caption("Chưa có yêu cầu hỗ trợ nào cho đơn của ca này.")
else:
    open_action = any(a["status"] in api.OPEN_STATUSES for a in case["actions"])
    if open_action and any(t["status"] != "closed" for t in tickets):
        st.info(
            "Đơn này đã có yêu cầu hỗ trợ đang mở. Hãy cập nhật yêu cầu đó, "
            "không tạo thêm yêu cầu đòi tiền trùng."
        )
    st.dataframe(
        [
            {
                "Mã": t["ticket_id"],
                "Đơn": t["order_id"],
                "Trạng thái": TICKET_STATUS.get(t["status"], t["status"]),
                "Đội xử lý": TEAMS.get(t["assigned_team"], t["assigned_team"]),
                "Vấn đề": t["symptom"],
                "Số tiền đề nghị": vnd(t["amount_claimed_vnd"]),
                "Ghi chú gần nhất": t["latest_note"],
                "Mở ngày": _d(t["opened_at"]),
                "Cập nhật": _d(t["updated_at"]),
            }
            for t in tickets
        ],
        hide_index=True,
        width="stretch",
    )

# ---------------------------------------------------------------------------
# Đề xuất + duyệt
# ---------------------------------------------------------------------------
st.markdown("#### Đề xuất")
if not case["actions"]:
    st.success("Không cần hành động.")
for action in case["actions"]:
    with st.container(border=True):
        st.markdown(
            f"**{action_type(action['type'])}** → {action['recipient']} · "
            f"{vnd(action['amount_vnd'])} · "
            f"{action['required_approvals']} người duyệt · "
            f"{'đổi sổ' if action['changes_books'] else 'không đổi sổ'} · "
            f"{action_status(action['status'])}"
        )
        if action["draft_text"]:
            # Cao theo nội dung (~90 ký tự một dòng) để không cắt mất các dòng cuối của nháp.
            rows = sum(len(line) // 90 + 1 for line in action["draft_text"].splitlines())
            st.text_area(
                "Nháp (chưa gửi)", action["draft_text"], height=min(900, 40 + 26 * rows),
                disabled=True, key=f"draft-{action['action_id']}",
            )
        if action["draft_edited"]:
            st.caption(f"Nháp đã sửa bởi {', '.join(action['makers'])} (maker, không được duyệt)")
        for a in action["approvals"]:
            st.caption(
                f"{event_label(a['decision'])}: {a['approver']} ({team_label(a['role'])}), "
                f"lúc {when(a['created_at'])}"
            )
        if action["status"] in ("proposed", "approved_1"):
            step = 1 + sum(a["decision"] == "approve" for a in action["approvals"])
            names = api.eligible_approvers(
                action["action_id"], merchant_id, teams=scope.approval_teams
            )
            if not names:
                st.caption("Phiên hiện tại không có quyền duyệt bước này.")
                continue
            rule = (
                f"đội {TEAMS.get(action['owner_team'], action['owner_team'])}"
                if step == 1
                else "chủ shop, kế toán trưởng hoặc kế toán dịch vụ (khác người 1, người sửa nháp)"
            )
            with st.form(key=f"approve-{action['action_id']}"):
                name = st.selectbox(
                    f"Người duyệt {step}/{action['required_approvals']} — {rule}",
                    names, index=None, placeholder="Chọn tên người duyệt",
                )
                comment = st.text_input("Lý do / ghi chú (bắt buộc khi từ chối)")
                ok, no = st.columns(2)
                approve = ok.form_submit_button("Duyệt")
                reject = no.form_submit_button("Từ chối")
            if approve or reject:
                try:
                    api.approve(
                        action["action_id"], name if name in names else "", merchant_id,
                        decision="approve" if approve else "reject", comment=comment,
                    )
                except (ValueError, RuntimeError) as exc:  # RuntimeError: phiên khác vừa đổi
                    st.error(str(exc))
                else:
                    st.rerun()
        elif action["status"] == "ready_manual":
            st.success("Đủ người duyệt: sẵn sàng thực hiện thủ công ngoài hệ thống.")

st.markdown("#### Nhật ký audit")
events = api.audit_log(merchant_id, case["case_id"])
if scope.role == "approver":
    events = [e for e in events if e["role"] == scope.team and case["owner_team"] == scope.team]
if events:
    st.dataframe(
        [
            {
                "Thời điểm": when(e["ts"]),
                "Người": e["actor"],
                "Vai trò": team_label(e["role"]),
                "Việc": event_label(e["event"]),
                "Trước → sau": f"{action_status((e['before'] or {}).get('status') or '—')} → "
                f"{action_status((e['after'] or {}).get('status') or '—')}",
                "Bản ghi nguồn": ", ".join(e["source_ids"] or []),
            }
            for e in events
        ],
        hide_index=True,
        width="stretch",
    )
else:
    st.caption("Chưa có sự kiện.")

st.divider()
st.caption(
    "Hệ thống chỉ đề xuất. Không có nút thực hiện: đủ người duyệt thì người phụ trách "
    "làm thủ công ngoài hệ thống."
)
