"""EXT-04: theo dõi ca sau khi duyệt đến khi tiền về + hạn khiếu nại tranh chấp thẻ.

Bước 7 "theo dõi và đóng" của quy trình Phụ lục C. Trạng thái được suy ra từ ca của engine và
trạng thái đề xuất trong bảng ``actions``, không có bảng mới, không ghi audit (chỉ hiển thị).

- Mọi đề xuất không bị từ chối đã đủ người duyệt (``approved`` / ``ready_manual``) →
  ``dang_theo_doi`` kèm ngày kiểm lại. Còn đề xuất chờ duyệt, mọi đề xuất đều bị từ chối, hoặc ca
  không có đề xuất → ``None``. Riêng ca đã khớp (NONE) thì engine không còn đề xuất: xét trạng
  thái cuối trong audit của các đề xuất cũ, có đề xuất đã đủ người duyệt → ``da_dong``.
- Ca chỉ ``da_dong`` khi engine chạy lại không còn coi là ngoại lệ, exposure 0 và không có tiền
  đang về. Ca sửa sổ đã duyệt vẫn theo dõi cho đến khi sổ được sửa thật.
  IN_TRANSIT (tiền còn trên đường, trong hạn) không bao giờ đóng và không bao giờ là mất tiền.
- Ngày kiểm lại: ``next_check_date`` của engine nếu có; không thì ngày chốt + số ngày làm việc
  theo loại việc (``config.FOLLOW_UP_BUSINESS_DAYS``), lấy ngày sớm nhất của các đề xuất đã duyệt.
- Hạn khiếu nại tranh chấp thẻ: ngày ghi nợ + ``CHARGEBACK_RESPONSE_DAYS`` (engine, giả định
  GĐ-8), so với ngày chốt dữ liệu chứ không so với đồng hồ máy. Đúng ngày hạn vẫn chưa quá hạn.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any

from mra import calendar, config
from mra.evaluate.context import EvalContext
from mra.evaluate.rules_bank_cash_mkt import chargeback
from mra.fmt import dmy
from mra.types import CaseResult

FOLLOWING = "dang_theo_doi"
CLOSED = "da_dong"
FOLLOW_UP_VI = {FOLLOWING: "Đang theo dõi", CLOSED: "Đã đóng"}
DONE_STATUSES = frozenset({"approved", "ready_manual"})


def recheck_date(
    next_check_date: date | None, action_types: Iterable[str], as_of: date = config.AS_OF
) -> date:
    """Ngày engine hẹn kiểm lại nếu có; không thì ngày sớm nhất theo loại việc."""
    if next_check_date is not None:
        return next_check_date
    return min(
        calendar.add_business_days(as_of, config.FOLLOW_UP_BUSINESS_DAYS[t]) for t in action_types
    )


def follow_up(
    case: CaseResult, statuses: Mapping[str, str], as_of: date = config.AS_OF
) -> dict[str, Any] | None:
    """Trạng thái sau duyệt của ca; ``statuses``: ``action_id`` → trạng thái trong kho.

    Ca không còn đề xuất: ``statuses`` là trạng thái cuối của các đề xuất cũ (theo audit).
    """
    closed = {"state": CLOSED, "label": FOLLOW_UP_VI[CLOSED], "recheck_date": None}
    if not case.actions:  # chỉ ca đã khớp mới đóng; IN_TRANSIT cũng không có đề xuất
        done = case.primary_code == "NONE" and not DONE_STATUSES.isdisjoint(statuses.values())
        return closed if done else None
    # Từ chối một đề xuất phụ không làm mất việc đã duyệt của ca.
    live = [a for a in case.actions if statuses.get(a.action_id) != "rejected"]
    if not live or any(statuses.get(a.action_id) not in DONE_STATUSES for a in live):
        return None
    # Chỉ đóng khi engine chạy lại không còn thấy lệch: duyệt xong chưa phải là đã làm xong,
    # vì app không tự ghi sổ hay chuyển tiền.
    still_open = (
        case.is_exception
        or case.primary_code == "IN_TRANSIT"
        or case.in_transit_vnd != 0
        or case.exposure_vnd != 0
    )
    if not still_open:
        return closed
    return {
        "state": FOLLOWING,
        "label": FOLLOW_UP_VI[FOLLOWING],
        "recheck_date": recheck_date(case.next_check_date, (a.type for a in live), as_of),
    }


def deadline_status(deadline: date, as_of: date = config.AS_OF) -> dict[str, Any]:
    """``level``: ``passed`` (đã qua), ``soon`` (còn ≤ ``CHARGEBACK_WARN_DAYS`` ngày), ``ok``."""
    days_left = (deadline - as_of).days
    if days_left < 0:
        level = "passed"
    elif days_left <= config.CHARGEBACK_WARN_DAYS:
        level = "soon"
    else:
        level = "ok"
    return {"deadline": deadline, "days_left": days_left, "level": level}


def deadline_text(info: Mapping[str, Any]) -> str:
    """Một dòng tiếng Việt cho hạn khiếu nại tranh chấp thẻ (ngày ``YYYY-MM-DD`` hoặc ``date``)."""
    day = info["deadline"]
    shown = dmy(date.fromisoformat(day) if isinstance(day, str) else day)
    left = info["days_left"]
    if left < 0:
        return f"Đã quá hạn khiếu nại tranh chấp thẻ {-left} ngày (hạn {shown})"
    if left == 0:
        return f"Hôm nay ({shown}) là hạn cuối khiếu nại tranh chấp thẻ"
    if info["level"] == "soon":
        return f"Sắp hết hạn khiếu nại tranh chấp thẻ: còn {left} ngày (hạn {shown})"
    return f"Hạn khiếu nại tranh chấp thẻ: {shown}, còn {left} ngày"


def chargeback_deadline(ctx: EvalContext, case: CaseResult) -> dict[str, Any] | None:
    """Hạn khiếu nại của ca có CHARGEBACK (mã chính hoặc mã phụ); ca khác → ``None``."""
    if "CHARGEBACK" not in (case.primary_code, *case.secondary_codes):
        return None
    deadlines = {s.order_id: s.facts["next_check_date"] for s in chargeback(ctx)}
    found = [deadlines[o] for o in case.order_ids if o in deadlines]
    return deadline_status(min(found), ctx.as_of) if found else None
