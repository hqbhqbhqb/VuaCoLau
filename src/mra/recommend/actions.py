"""Mẫu hành động đề xuất theo mã chính (03 §5.2, §5.5). Chỉ là ĐỀ XUẤT: không có hàm thực hiện.

- ``required_approvals = 2`` khi ``amount_vnd > 1.000.000`` (lớn hơn hẳn) hoặc ``changes_books``;
  ngược lại 1.
- Nháp không chứa tên người mua, tên người trả hay số tài khoản; luôn ghi
  "đây là đề xuất, chưa gửi".
- Bút toán (``journal_lines``) chỉ là đề xuất, luôn cân Nợ = Có, theo
  ``reference/chart_of_accounts.csv``; hệ thống không ghi sổ.

Mẫu theo mã (03 §5.2):

- COD_NOT_REMITTED: claim hãng vận chuyển.
- DUPLICATE_CAPTURE, mỗi lần thu thừa: refund (hoàn đúng giao dịch); book_correction
  Nợ 112 + Nợ 138 / Có 3387; claim phí cổng (nếu > 0).
- CANCEL_NOT_REFUNDED: refund ``customer_payable``; book_correction Nợ 511 + Nợ 3331 / Có 3387.
- PARTIAL_PAYMENT: collect phần thiếu; hoặc book_correction điều chỉnh giảm
  Nợ 511 + Nợ 3331 / Có 131.
- FALSE_PAYMENT_SUCCESS: investigate (log POS ↔ cổng); book_correction mở lại công nợ
  Nợ 131 / Có 112.
- PROVIDER_HOLD: investigate (lý do giữ tiền, chứng từ cần bổ sung, ngày nhả tiền).
- SETTLEMENT_LATE: investigate (mở tra soát với nhà cung cấp).
- FEE_OVERCHARGE: claim phần phí vượt hợp đồng (thẻ không rõ tuyến: ghi rõ giả định).
- SHIPPING_OMITTED: claim phí ship khách đã trả mà settlement thiếu.
- FEE_NOT_ACCRUED / STALE_FEE_SCHEDULE: book_correction Nợ 642 / Có 131 (biểu phí cũ: thêm việc
  cập nhật biểu phí nội bộ, không khiếu nại cổng).
- COMMISSION_NOT_ACCRUED: Nợ 6422 / Có 131. WITHHOLDING_NOT_ACCRUED: Nợ 811 / Có 131.
- PLATFORM_SUBSIDY_MISSING: Nợ 3387 / Có 511.
- REFUND_NOT_SYNCED: Nợ 511 + Nợ 3331 / Có 112 (đảo doanh thu và VAT phần đã hoàn).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date, datetime

from mra import config
from mra.evaluate.context import EvalContext
from mra.fmt import dmy, vnd
from mra.types import ProposedAction, Signal

REVENUE = "511"

PROPOSAL_NOTICE = (
    "Lưu ý: đây là đề xuất, chưa gửi. Người duyệt kiểm tra số liệu rồi tự gửi thủ công."
)


def required_approvals(amount_vnd: int, changes_books: bool) -> int:
    """Số người duyệt (03 §5.5)."""
    return 2 if changes_books or amount_vnd > config.APPROVAL_THRESHOLD_VND else 1


def action_id(case_id: str, index: int) -> str:
    return f"{case_id}-A{index}"


JournalLines = list[tuple[str, int, int]]


def balanced(lines: Sequence[tuple[str, int, int]]) -> JournalLines:
    """Bỏ dòng 0 và kiểm Nợ = Có (đề xuất sai cân thì không bao giờ được đưa ra)."""
    kept = [(acct, debit, credit) for acct, debit, credit in lines if debit or credit]
    if sum(d for _, d, _ in kept) != sum(c for _, _, c in kept):
        raise ValueError(f"Bút toán không cân: {kept}")
    return kept


def make_action(
    case_id: str,
    index: int,
    type_: str,
    owner: str,
    recipient: str,
    amount_vnd: int,
    draft_lines: Sequence[str],
    journal_lines: Sequence[tuple[str, int, int]] = (),
) -> ProposedAction:
    changes_books = bool(journal_lines)
    return ProposedAction(
        action_id=action_id(case_id, index),
        case_id=case_id,
        type=type_,  # type: ignore[arg-type]
        owner_team=owner,
        recipient=recipient,
        amount_vnd=amount_vnd,
        changes_books=changes_books,
        required_approvals=required_approvals(amount_vnd, changes_books),
        journal_lines=balanced(journal_lines),
        draft_text="\n".join([*draft_lines, "", PROPOSAL_NOTICE]),
    )


def _time(value: datetime | None) -> str:
    return value.astimezone(config.TZINFO).strftime("%H:%M:%S %d/%m/%Y") if value else "—"


def _journal_text(lines: Sequence[tuple[str, int, int]]) -> list[str]:
    out = []
    for acct, debit, credit in lines:
        out.append(f"  Nợ {acct}: {vnd(debit)}" if debit else f"      Có {acct}: {vnd(credit)}")
    return out


def _cod_claim(ctx: EvalContext, case_id: str, owner: str, primary: Signal) -> list[ProposedAction]:
    f = primary.facts
    carrier = config.provider_name(f["carrier"])
    amount = primary.exposure_vnd
    expected: date = f["expected_payout_date"]
    draft = "\n".join(
        [
            f"Kính gửi {carrier},",
            "",
            f"Shop mã {primary.merchant_id} đề nghị đối soát và nộp tiền thu hộ (COD) "
            f"cho vận đơn {f['tracking_no']}:",
            f"- Ngày giao thành công: {dmy(f['delivered_date'])}",
            f"- Tiền COD hãng đã thu: {vnd(f['cod_amount_vnd'])}",
            f"- Phí hãng theo hợp đồng: {vnd(f['carrier_fee_vnd'])}",
            f"- Số tiền cần nộp về: {vnd(amount)}",
            f"- Hạn nộp theo hợp đồng: {dmy(expected)} (hết ân hạn {dmy(f['grace_end_date'])})",
            "",
            f"Đến hết ngày {dmy(ctx.as_of)}, shop chưa nhận được khoản này: chưa có bảng kê nộp "
            "tiền và chưa có báo có ngân hàng. Đề nghị hãng gửi bảng kê đối soát vận đơn và "
            "chuyển số tiền trên vào tài khoản shop đã đăng ký.",
            "",
            PROPOSAL_NOTICE,
        ]
    )
    return [
        ProposedAction(
            action_id=action_id(case_id, 1),
            case_id=case_id,
            type="claim",
            owner_team=owner,
            recipient=carrier,
            amount_vnd=amount,
            changes_books=False,
            required_approvals=required_approvals(amount, False),
            draft_text=draft,
        )
    ]


# ---------------------------------------------------------------------------
# Nhóm A (DEV-08): tiền của khách & trạng thái thanh toán
# ---------------------------------------------------------------------------
def _customer(order_id: str, provider_code: str | None = None) -> str:
    """Người nhận là khách của đơn — chỉ ghi mã đơn, không ghi tên."""
    via = f" (hoàn qua {config.provider_name(provider_code)})" if provider_code else ""
    return f"Khách hàng của đơn {order_id}{via}"


def _duplicate(ctx: EvalContext, case_id: str, owner: str, primary: Signal) -> list[ProposedAction]:
    f = primary.facts
    order_id, merchant = primary.order_id, primary.merchant_id
    actions: list[ProposedAction] = []
    for s in f["surplus"]:
        provider = config.provider_name(s["provider_code"])
        txn, amount, net, fee = s["provider_txn_id"], s["amount_vnd"], s["net_vnd"], s["fee_vnd"]
        where = ", ".join([*s["settlement_ids"], *s["bank_line_ids"]]) or "chưa có quyết toán"
        n = len(actions)
        actions.append(
            make_action(
                case_id,
                n + 1,
                "refund",
                owner,
                _customer(order_id, s["provider_code"]),
                amount,
                [
                    f"Đề xuất hoàn tiền thu trùng — đơn {order_id} (shop mã {merchant}).",
                    f"- Đơn có {f['capture_count']} lần thu thành công cho cùng một khoản phải "
                    f"trả {vnd(f['customer_payable_vnd'])}.",
                    f"- Giữ lần sớm nhất: {f['kept_txn_id']} "
                    f"(hoàn tất {_time(f['kept_completed_at'])}).",
                    f"- Lần thu thừa cần hoàn/hủy: {txn} (hoàn tất {_time(s['completed_at'])}), "
                    f"số tiền {vnd(amount)}.",
                    f"- Hoàn theo giao dịch {txn} qua {provider} (về đúng nguồn khách đã trả); "
                    "không hoàn bằng tiền mặt hay tài khoản khác.",
                ],
            )
        )
        if s["credited"]:
            journal = [("112", net, 0), ("138", fee, 0), ("3387", 0, amount)]
            basis = f"Căn cứ: {txn} đã nằm trong {where}; sổ chưa ghi lần thu này."
        else:
            journal = [("138", amount, 0), ("3387", 0, amount)]
            basis = f"Căn cứ: {txn} thành công nhưng chưa có báo có; ghi phải thu {provider}."
        actions.append(
            make_action(
                case_id,
                n + 2,
                "book_correction",
                owner,
                "Kế toán shop",
                amount,
                [
                    f"Đề xuất bút toán treo tiền thu trùng — đơn {order_id}, giao dịch {txn}:",
                    *_journal_text(balanced(journal)),
                    basis,
                    "Khi đã hoàn cho khách (thực hiện ngoài hệ thống): Nợ 3387 / Có 112.",
                ],
                journal,
            )
        )
        if fee > 0:
            actions.append(
                make_action(
                    case_id,
                    n + 3,
                    "claim",
                    owner,
                    provider,
                    fee,
                    [
                        f"Kính gửi {provider},",
                        "",
                        f"Shop mã {merchant} đề nghị hoàn phí {vnd(fee)} đã trừ trên giao dịch "
                        f"{txn} (đơn {order_id}). Giao dịch này là lần thu trùng của "
                        f"{f['kept_txn_id']} và đang được hoàn toàn bộ {vnd(amount)} cho khách, "
                        "nên phí xử lý của nó không còn căn cứ.",
                    ],
                )
            )
    return actions


def _cancel(ctx: EvalContext, case_id: str, owner: str, primary: Signal) -> list[ProposedAction]:
    f = primary.facts
    order_id = primary.order_id
    payable = f["customer_payable_vnd"]
    provider = config.provider_name(f["provider_code"])
    arrived = (
        f"Tiền đã về tài khoản shop {vnd(f['received_vnd'])}."
        if f["money_arrived"]
        else "Tiền chưa về tài khoản shop (theo dõi để hoàn ngay khi về)."
    )
    kept_fees = f["deductions_vnd"]
    actions = [
        make_action(
            case_id,
            1,
            "refund",
            owner,
            _customer(order_id, f["provider_code"]),
            payable,
            [
                f"Đề xuất hoàn tiền đơn đã hủy — đơn {order_id} (shop mã {primary.merchant_id}).",
                f"- Đơn hủy ngày {dmy(f['cancelled_date'])}; khách đã trả {vnd(payable)} qua "
                f"{provider} (giao dịch {f['provider_txn_id']}); chưa có giao dịch hoàn nào.",
                f"- {arrived}",
                f"- Hoàn {vnd(payable)} cho khách qua {provider}, đúng giao dịch gốc.",
                *(
                    [
                        f"- Phí/hoa hồng/khấu trừ {vnd(kept_fees)} đã bị trừ trên payout có thể "
                        "không được trả lại: theo dõi riêng với nhà cung cấp."
                    ]
                    if kept_fees
                    else []
                ),
            ],
        )
    ]
    revenue, vat = f["revenue_511_vnd"], f["vat_amount_vnd"]
    if revenue + vat > 0:
        journal = [("511", revenue, 0), ("3331", vat, 0), ("3387", 0, revenue + vat)]
        platform_part = revenue + vat - payable
        owed = f"phải trả khách {vnd(payable)}" + (
            f" + phần sàn đã trả thay {vnd(platform_part)}" if platform_part > 0 else ""
        )
        actions.append(
            make_action(
                case_id,
                2,
                "book_correction",
                owner,
                "Kế toán shop",
                revenue + vat,
                [
                    f"Đề xuất đảo doanh thu và thuế GTGT của đơn đã hủy {order_id}:",
                    *_journal_text(balanced(journal)),
                    f"Có 3387 = {owed}; giữ đến khi hoàn xong (Nợ 3387 / Có 112 khi hoàn).",
                ],
                journal,
            )
        )
    return actions


def _partial(ctx: EvalContext, case_id: str, owner: str, primary: Signal) -> list[ProposedAction]:
    f = primary.facts
    order_id = primary.order_id
    shortfall, vat = f["shortfall_vnd"], f["shortfall_vat_vnd"]
    provider = config.provider_name(f["provider_code"])
    journal = [("511", shortfall - vat, 0), ("3331", vat, 0), ("131", 0, shortfall)]
    return [
        make_action(
            case_id,
            1,
            "collect",
            owner,
            f"Khách hàng của đơn {order_id}",
            shortfall,
            [
                f"Đề xuất thu nốt phần còn thiếu — đơn {order_id} (shop mã {primary.merchant_id}).",
                f"- Khách phải trả {vnd(f['customer_payable_vnd'])}, mới trả {vnd(f['paid_vnd'])} "
                f"qua {provider} ({', '.join(f['payment_ids'])}, trạng thái partial).",
                f"- Còn thiếu {vnd(shortfall)}. Đơn đã giao.",
                "- Liên hệ khách qua kênh shop đang dùng để thu nốt; không thu trùng phần đã trả.",
            ],
        ),
        make_action(
            case_id,
            2,
            "book_correction",
            owner,
            "Kế toán shop",
            shortfall,
            [
                f"Chỉ dùng nếu shop đồng ý giảm phần thiếu {vnd(shortfall)} cho đơn {order_id} "
                "(thay cho việc thu nốt): xuất hóa đơn điều chỉnh giảm và ghi",
                *_journal_text(balanced(journal)),
            ],
            journal,
        ),
    ]


def _false_success(
    ctx: EvalContext, case_id: str, owner: str, primary: Signal
) -> list[ProposedAction]:
    f = primary.facts
    order_id = primary.order_id
    provider = config.provider_name(f["provider_code"]) if f["provider_code"] else None
    attempts = ", ".join(f"{pid} ({status})" for pid, status in f["payment_statuses"])
    booked = f["bank_booked_vnd"]
    journal = [("131", booked, 0), ("112", 0, booked)]
    return [
        make_action(
            case_id,
            1,
            "investigate",
            owner,
            provider or "Quản lý cửa hàng (máy POS)",
            f["customer_payable_vnd"],
            [
                f"Đề xuất đối chiếu giao dịch — đơn {order_id} (shop mã {primary.merchant_id}).",
                f"- OMS ghi đã thanh toán {vnd(f['customer_payable_vnd'])}; sổ đã ghi tiền vào "
                f"ngân hàng {vnd(booked)}.",
                "- Phía cổng không có giao dịch thành công nào cho đơn"
                + (f" (chỉ có: {attempts})." if attempts else "."),
                "- Không có dòng quyết toán hay báo có nào quy về đơn.",
                "- Đối chiếu log máy POS/biên lai với cổng"
                + (f" {provider}" if provider else "")
                + " trước khi liên hệ khách.",
            ],
        ),
        make_action(
            case_id,
            2,
            "book_correction",
            owner,
            "Kế toán shop",
            booked,
            [
                f"Đề xuất mở lại công nợ đơn {order_id} (tiền ghi vào ngân hàng chưa có thật):",
                *_journal_text(balanced(journal)),
                "Sau khi xác minh: thu lại khách hoặc ghi nhận thất thoát (quyết định của shop).",
            ],
            journal,
        ),
    ]


def _hold(ctx: EvalContext, case_id: str, owner: str, primary: Signal) -> list[ProposedAction]:
    f = primary.facts
    provider = config.provider_name(f["provider_code"])
    return [
        make_action(
            case_id,
            1,
            "investigate",
            owner,
            provider,
            primary.exposure_vnd,
            [
                f"Kính gửi {provider},",
                "",
                f"Giao dịch {f['provider_txn_id']} của shop mã {primary.merchant_id} "
                f"(đơn {primary.order_id}, {vnd(f['held_amount_vnd'])}) "
                "đang ở trạng thái giữ tiền.",
                f"Theo lịch dự kiến nội bộ của shop, khoản net {vnd(f['reference_net_vnd'])} lẽ ra "
                f"về ngày {dmy(f['reference_payout_date'])} (hết ân hạn "
                f"{dmy(f['grace_end_date'])}); đến hết ngày {dmy(ctx.as_of)} chưa được nhả.",
                "Đề nghị cho biết lý do giữ tiền, chứng từ shop cần bổ sung và ngày nhả tiền "
                "dự kiến.",
                "(Ngày dự kiến là lịch nội bộ — giả định, không phải cam kết của cổng.)",
            ],
        )
    ]


def _late(ctx: EvalContext, case_id: str, owner: str, primary: Signal) -> list[ProposedAction]:
    f = primary.facts
    provider = config.provider_name(f["provider_code"])
    return [
        make_action(
            case_id,
            1,
            "investigate",
            owner,
            provider,
            primary.exposure_vnd,
            [
                f"Kính gửi {provider},",
                "",
                f"Shop mã {primary.merchant_id} đề nghị tra soát giao dịch {f['provider_txn_id']} "
                f"(đơn {primary.order_id}) đã thành công, số tiền {vnd(f['paid_vnd'])}.",
                f"- Theo hợp đồng, tiền phải về ngày {dmy(f['expected_payout_date'])} "
                f"(hết ân hạn {dmy(f['grace_end_date'])}).",
                f"- Đến hết ngày {dmy(ctx.as_of)}: chưa có dòng quyết toán nào đã báo có cho "
                "giao dịch này.",
                f"- Số cần chuyển về theo hợp đồng: {vnd(primary.exposure_vnd)}.",
                "Đề nghị cổng kiểm tra và chuyển khoản này, hoặc gửi bảng quyết toán có giao dịch.",
            ],
        )
    ]


# ---------------------------------------------------------------------------
# Nhóm B (DEV-09): phí & sổ sách
# ---------------------------------------------------------------------------
BOOKKEEPER = "Kế toán shop"


def _stl(f: dict) -> str:
    return ", ".join(f["settlement_ids"]) or "settlement"


def _fee_overcharge(
    ctx: EvalContext, case_id: str, owner: str, primary: Signal
) -> list[ProposedAction]:
    f = dict(primary.facts)
    provider = config.provider_name(f["provider_code"])
    lines = [
        f"Kính gửi {provider},",
        "",
        f"Shop mã {primary.merchant_id} đề nghị hoàn phần phí thu vượt hợp đồng trên giao dịch "
        f"{f['provider_txn_id']} (đơn {primary.order_id}, {vnd(f['amount_vnd'])}):",
        f"- Phí đã trừ trong {_stl(f)}: {vnd(f['charged_fee_vnd'])}.",
        f"- Phí theo hợp đồng {f['contract_id']}: {vnd(f['contract_fee_vnd'])}.",
        f"- Phần vượt đề nghị hoàn: {vnd(primary.exposure_vnd)}.",
    ]
    if f.get("assumption"):
        lines += [
            "",
            "Giả định: phí đã trừ không khớp biểu tuyến thẻ nào, nên tính theo tuyến nội địa "
            f"({f['contract_id']}).",
        ]
        if f.get("alt_contract_id"):
            lines.append(
                f"Nếu giao dịch là tuyến {f['alt_rail']} ({f['alt_contract_id']}, phí "
                f"{vnd(f['alt_contract_fee_vnd'])}) thì phần vượt chỉ là "
                f"{vnd(f['overcharge_vs_int_vnd'])}. Người duyệt xác nhận tuyến trước khi gửi."
            )
    return [
        make_action(case_id, 1, "claim", owner, provider, primary.exposure_vnd, lines),
    ]


def _shipping_omitted(
    ctx: EvalContext, case_id: str, owner: str, primary: Signal
) -> list[ProposedAction]:
    f = dict(primary.facts)
    provider = config.provider_name(f["provider_code"])
    return [
        make_action(
            case_id,
            1,
            "claim",
            owner,
            provider,
            primary.exposure_vnd,
            [
                f"Kính gửi {provider},",
                "",
                f"Shop mã {primary.merchant_id} đề nghị trả bổ sung phí vận chuyển khách đã trả "
                f"cho giao dịch {f['provider_txn_id']} (đơn {primary.order_id}):",
                f"- Khách đã trả đủ {vnd(f['paid_vnd'])}, trong đó phí ship "
                f"{vnd(f['shipping_customer_vnd'])}.",
                f"- {_stl(f)} chỉ ghi doanh thu {vnd(f['gross_paid_vnd'])} "
                f"(đúng ra {vnd(f['gross_expected_vnd'])}); không có dòng ship bù.",
                f"- Số đề nghị chuyển bổ sung: {vnd(primary.exposure_vnd)}.",
            ],
        )
    ]


def _accrual(
    case_id: str,
    owner: str,
    primary: Signal,
    account: str,
    what: str,
    amount: int,
    notes: Sequence[str] = (),
    charged: int | None = None,
    booked: int = 0,
) -> list[ProposedAction]:
    """Ghi bổ sung khoản settlement đã trừ mà sổ chưa ghi đủ: Nợ ``account`` / Có 131."""
    f = dict(primary.facts)
    charged = amount if charged is None else charged
    in_books = f"sổ phải thu mới ghi {vnd(booked)}" if booked else "sổ phải thu chưa ghi"
    journal = [(account, amount, 0), ("131", 0, amount)]
    return [
        make_action(
            case_id,
            1,
            "book_correction",
            owner,
            BOOKKEEPER,
            amount,
            [
                f"Đề xuất ghi {what} — đơn {primary.order_id} (shop mã {primary.merchant_id}):",
                *_journal_text(balanced(journal)),
                f"Căn cứ: {_stl(f)} đã trừ {vnd(charged)} và tiền đã về; {in_books} nên công nợ "
                f"còn mở {vnd(f['open_ar_vnd'])}.",
                *notes,
                "Không ảnh hưởng tiền: exposure 0, chỉ sửa sổ.",
            ],
            journal,
        )
    ]


def _fee_not_accrued(
    ctx: EvalContext, case_id: str, owner: str, primary: Signal
) -> list[ProposedAction]:
    f = primary.facts
    return _accrual(case_id, owner, primary, "642", "phí thanh toán", f["accrue_vnd"])


def _stale_fee(ctx: EvalContext, case_id: str, owner: str, primary: Signal) -> list[ProposedAction]:
    f = primary.facts
    provider = config.provider_name(f["provider_code"])
    return _accrual(
        case_id,
        owner,
        primary,
        "642",
        "phần phí còn thiếu do sổ dùng biểu phí cũ",
        f["accrue_vnd"],
        [
            f"Sổ ghi phí theo {f['old_contract_id']} ({f['old_contract_bps']} bps, hết hiệu lực "
            f"{dmy(f['old_effective_to'])}); {provider} thu đúng {f['contract_id']} "
            f"({f['contract_bps']} bps từ {dmy(f['effective_from'])}).",
            f"Cập nhật biểu phí nội bộ theo {f['contract_id']} từ {dmy(f['effective_from'])}. "
            f"Không khiếu nại {provider}: phí đã thu đúng hợp đồng.",
        ],
        charged=f["charged_fee_vnd"],
        booked=f["fee_booked_vnd"],
    )


def _commission(
    ctx: EvalContext, case_id: str, owner: str, primary: Signal
) -> list[ProposedAction]:
    f = primary.facts
    return _accrual(case_id, owner, primary, "6422", "hoa hồng sàn", f["accrue_vnd"])


def _withholding(
    ctx: EvalContext, case_id: str, owner: str, primary: Signal
) -> list[ProposedAction]:
    f = primary.facts
    return _accrual(
        case_id,
        owner,
        primary,
        "811",
        "khấu trừ payout của sàn",
        f["accrue_vnd"],
        [
            f"Khấu trừ = {vnd(f['accrue_vnd'])} trên seller basis {vnd(f['seller_basis_vnd'])} "
            f"theo hợp đồng {f['contract_id']} — biểu giả lập của bộ dữ liệu, không phải thuế "
            "suất pháp định.",
        ],
    )


def _subsidy(ctx: EvalContext, case_id: str, owner: str, primary: Signal) -> list[ProposedAction]:
    f = dict(primary.facts)
    amount = f["subsidy_vnd"]
    journal = [("3387", amount, 0), (REVENUE, 0, amount)]
    return [
        make_action(
            case_id,
            1,
            "book_correction",
            owner,
            BOOKKEEPER,
            amount,
            [
                f"Đề xuất ghi nhận doanh thu trợ giá sàn — đơn {primary.order_id} "
                f"(shop mã {primary.merchant_id}):",
                *_journal_text(balanced(journal)),
                f"Căn cứ: {_stl(f)} có dòng trợ giá {vnd(amount)} và tiền đã về; sổ đang treo "
                f"đúng số này ở 3387 ({vnd(f['liability_3387_vnd'])}).",
                "Trợ giá không cộng vào cơ sở thuế GTGT trong bộ dữ liệu này.",
                "Không ảnh hưởng tiền: exposure 0, chỉ sửa sổ.",
            ],
            journal,
        )
    ]


def _refund_not_synced(
    ctx: EvalContext, case_id: str, owner: str, primary: Signal
) -> list[ProposedAction]:
    f = dict(primary.facts)
    provider = config.provider_name(f["provider_code"])
    revenue, vat = f["revenue_reverse_vnd"], f["vat_reverse_vnd"]
    amount = revenue + vat
    journal = [(REVENUE, revenue, 0), ("3331", vat, 0), ("112", 0, amount)]
    notes = [
        f"Căn cứ: {', '.join(f['refund_ids'])} đã hoàn {vnd(f['refunded_vnd'])} cho khách "
        f"(hoàn tất {_time(f['refund_completed_at'])}); {provider} đã trừ khoản hoàn trên "
        f"{', '.join(f['refund_settlement_ids'])}. Sổ chưa có bút toán đảo: vẫn ghi ngân hàng "
        f"{vnd(f['bank_booked_vnd'])}, "
        f"tiền thực về của đơn {vnd(f['received_vnd'])}.",
    ]
    if f["partial_refund"]:
        notes.append("Hoàn một phần: thuế GTGT chia theo tỷ lệ trên hóa đơn (giả định).")
    if f["kept_deductions_vnd"]:
        notes.append(
            f"Phí/hoa hồng/khấu trừ {vnd(f['kept_deductions_vnd'])} không được hoàn kèm: đối "
            f"chiếu với {provider} trước khi đóng ca."
        )
    return [
        make_action(
            case_id,
            1,
            "book_correction",
            owner,
            BOOKKEEPER,
            amount,
            [
                f"Đề xuất đảo doanh thu và thuế GTGT của phần đã hoàn — đơn {primary.order_id} "
                f"(shop mã {primary.merchant_id}):",
                *_journal_text(balanced(journal)),
                *notes,
                "Không ảnh hưởng tiền: exposure 0, chỉ sửa sổ (và trạng thái OMS).",
            ],
            journal,
        )
    ]


Builder = Callable[[EvalContext, str, str, Signal], list[ProposedAction]]

BUILDERS: dict[str, Builder] = {
    "COD_NOT_REMITTED": _cod_claim,
    "DUPLICATE_CAPTURE": _duplicate,
    "CANCEL_NOT_REFUNDED": _cancel,
    "PARTIAL_PAYMENT": _partial,
    "FALSE_PAYMENT_SUCCESS": _false_success,
    "PROVIDER_HOLD": _hold,
    "SETTLEMENT_LATE": _late,
    "FEE_OVERCHARGE": _fee_overcharge,
    "SHIPPING_OMITTED": _shipping_omitted,
    "FEE_NOT_ACCRUED": _fee_not_accrued,
    "STALE_FEE_SCHEDULE": _stale_fee,
    "COMMISSION_NOT_ACCRUED": _commission,
    "WITHHOLDING_NOT_ACCRUED": _withholding,
    "PLATFORM_SUBSIDY_MISSING": _subsidy,
    "REFUND_NOT_SYNCED": _refund_not_synced,
}


def propose(
    ctx: EvalContext,
    case_id: str,
    owner_team: str | None,
    primary: Signal,
    signals: Sequence[Signal] = (),
) -> list[ProposedAction]:
    """Đề xuất cho mã chính. IN_TRANSIT / NONE và mã chưa có mẫu → không có đề xuất."""
    builder = BUILDERS.get(primary.code)
    if builder is None or owner_team is None:
        return []
    return builder(ctx, case_id, owner_team, primary)
