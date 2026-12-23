"""Validate a parsed investigation before any AI draft is shown to a reviewer."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable, Iterator, Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, get_args

from mra.config import CODE_PRECEDENCE
from mra.governance.masking import Directory, find_leaks
from mra.types import ActionType, LossStage

_EVIDENCE_LAYERS = frozenset(
    {"bank_candidates", "cod_waybill", "refunds_chargebacks", "ledger", "tickets"}
)
_WAIT_CODES = frozenset({"IN_TRANSIT", "NONE"})
_ACTIONS = frozenset(get_args(ActionType))
_LOSS_STAGES = frozenset(get_args(LossStage))
_OWNER_TEAMS = frozenset(
    {
        "merchant_finance", "payment_ops", "marketplace_ops", "carrier_ops",
        "bank_recon", "store_ops", "none",
    }
)
_CURRENCY = r"(?:VND|VNĐ|đồng|[₫đ])"
# Một số chỉ dùng một loại dấu nghìn: "Nợ 112 922.807 đ" là tài khoản 112 và 922.807 đ.
_AMOUNT = (
    r"-?(?:\d{1,3}(?:\.\d{3})+|\d{1,3}(?:,\d{3})+|\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)"
)
# "hợp đồng 150 bps" không phải 150 đồng.
_MONEY = re.compile(
    rf"(?<!\w)(?<!hợp\s){_CURRENCY}\s*(?P<prefix>{_AMOUNT})(?![\w.,]\d|\d)"
    rf"|(?<![\w.,])(?P<suffix>{_AMOUNT})\s*{_CURRENCY}(?!\w)",
    re.IGNORECASE,
)
# Tiền viết tắt hoặc làm tròn ("5 triệu", "999k", "1tr5") không so được với số engine nên cấm hẳn.
_SHORT_MONEY = re.compile(
    r"(?<!\w)(?<![^\W\d]-)\d[\d.,]*\s*(?:k|tr|triệu|nghìn|ngàn|tỷ|tỉ)(?![^\W\d])"
    r"|\b(?:triệu|nghìn|ngàn|tỷ|tỉ)\s+đồng\b",
    re.IGNORECASE,
)
# "trả lại" chỉ tính khi nói về tiền: "khách đã trả lại hàng" là chuyện của khách, được phép.
_EXECUTED = re.compile(
    r"\b(?:đã|vừa)\s+(?:được\s+)?(?:hoàn|gửi|hạch\s+toán|chuyển|khiếu\s+nại|xóa|xoá|ghi\s+sổ|"
    r"thu\s+hồi|thực\s+hiện|sửa\s+sổ|điều\s+chỉnh|đòi(?!\s+hỏi)|đảo\s+bút\s+toán|"
    r"trả\s+lại\s+(?:(?:số\s+)?tiền|(?:cho\s+)?khách|\d[\d.]*\s*đ))\b"
    # Báo xong mà không có "đã": "Hoàn tiền thành công". Điều kiện, việc cần làm và khoản hoàn có
    # ngày trong hồ sơ ("khoản hoàn tiền hoàn tất ngày 27/11") không phải lời báo xong.
    # shortcut: không so ngày đó với bản ghi hoàn tiền; cần chặt hơn thì so với gói bằng chứng.
    r"|(?<!chưa\s)(?<!không\s)(?<!khi\s)(?<!nếu\s)(?<!cần\s)(?<!nên\s)(?<!để\s)(?<!chờ\s)"
    r"(?!(?:(?<=lệnh\s)|(?<=khoản\s)|(?<=giao\sdịch\s)|(?<=khách\s)|(?<=khách\sđược\s)|"
    r"(?:(?<=đề\snghị\s)|(?<=đề\sxuất\s))(?=(?:hạch\s+toán|ghi\s+sổ)\s+khoản\s+hoàn\s))"
    r"[^.;\n]{0,60}(?:thành\s+công|hoàn\s+tất)\s+(?:(?:vào|từ)\s+)?(?:ngày|lúc)\s+\d)"
    r"\b(?:hoàn\s+(?:(?:lại|trả)\s+)?(?:tiền|cho|khách|\d)|được\s+hoàn\b|trả\s+lại\s+tiền|"
    r"đòi|khiếu\s+nại|thu\s+hồi|hạch\s+toán|(?:ghi|sửa|điều\s+chỉnh)\s+sổ|"
    r"gửi\s+(?:yêu\s+cầu|hồ\s+sơ)|"
    r"chuyển\s+(?:(?:tiền|trả|lại|\d[\d.]*\s*đ)\s+)*cho\s+khách)"
    r"(?:(?!\b(?:giao|thanh|thu|báo|xác|khi|nếu|sau|trước|để|và|chưa|không|trạng\s+thái)\b)"
    r"(?:[^.,;:!?\n]|[.,](?=\d))){0,60}?\s(?:thành\s+công|hoàn\s+tất|xong)\b",
    re.IGNORECASE,
)
# Lời đòi hoặc hoàn tiền trong ca còn chờ tiền về (G9), kể cả khi không có chữ "đề nghị".
_CLAIM = re.compile(
    r"\b(?:đòi(?!\s+hỏi)|khiếu\s+nại|truy\s+thu|(?:đề\s+nghị|hãy|cần|nên|phải)\s+hoàn"
    r"|đề\s+nghị\s+(?:(?!(?:chờ|kiểm|khoản|lệnh|tạm|dừng|ngừng|khoan|hoãn)\b)\w+\s+){1,2}?"
    r"hoàn\s+(?:lại|trả|tiền|cho|\d+)"
    r"|hoàn\s+(?:(?:lại\s+)?tiền\b|\d)(?:[^.;!?\n]|\.(?=\d)){0,40}\bngay"
    r"|yêu\s+cầu\s+(?:\w+\s+){0,4}?(?:nộp|hoàn|chuyển\s+tiền|trả(?!\s+hàng))"
    # Phải có người trả tiền: "yêu cầu cổng thanh toán xác nhận" không phải lời đòi.
    r"|yêu\s+cầu\s+(?:bên\s+)?(?:hãng(?:\s+vận\s+chuyển)?|sàn|shop|khách|ngân\s+hàng|J&T|GHN|GHTK|"
    r"Shopee|TikTok|VNPAY|MoMo)\s+thanh\s+toán)\b",
    re.IGNORECASE,
)
# Lời khuyên chưa đòi là đúng nên bỏ ra trước khi tìm _CLAIM: "chưa cần đối soát hay đòi tiền".
_NO_CLAIM = re.compile(
    r"\b(?:không|chưa|đừng|tránh)\s+"
    # "nên" chỉ đi liền sau chữ phủ định: "tiền chưa đến nên đòi ngay" vẫn là lời đòi.
    r"(?:(?:cần|nên|phải|được|(?:có\s+)?thể|vội)\s+)*"
    r"(?:(?:có|để|hay|hoặc|quá\s+hạn|(?:đến|tới)\s+(?:hạn|ngày)|đến\s+mức|(?:(?:tới|đến)\s+)?lúc|"
    r"(?:đủ\s+)?(?:căn\s+cứ|cơ\s+sở|lý\s+do)|(?:gì|khoản(?:\s+nào)?)(?:\s+(?:cần|phải))?|"
    r"(?:đề\s+nghị|đề\s+xuất|thực\s+hiện|phát\s+sinh|gửi|lập|hồ\s+sơ|yêu\s+cầu|liên\s+hệ|"
    r"tranh\s+chấp|đối\s+soát|tra\s+soát|đòi|khiếu\s+nại|truy\s+thu|hoàn)"
    # Dấu phẩy chỉ nối danh sách có "hay/hoặc", hoặc đúng "khiếu nại, đòi tiền" ở cuối câu:
    # "không cần tra soát, đòi hãng ngay" là lời đòi.
    r"(?:\s+(?:tiền|khách|shop|hãng(?:\s+vận\s+chuyển)?|sàn))?"
    r"(?:,(?=[^.;!?\n]{0,60}\s(?:hay|hoặc)\s"
    r"|(?<=khiếu\snại,)\s+đòi\s+tiền\s*(?:[.;!?\n]|$)))?)\s+)*"
    r"(?:đòi|khiếu\s+nại|truy\s+thu|hoàn|yêu\s+cầu)\b",
    re.IGNORECASE,
)
# Mã bản ghi viết trong câu chữ (G2). Token che tên khách ("KH-3K7F") không thuộc nhóm này.
_CODE = re.compile(
    r"\b(?:ORD|PAY|TXN|STL|BNK|CTR|JNL|MCH|SHP|RFD|TKT)[-\u2010-\u2015]\d+(?:[-\u2010-\u2015]\d+)*",
    re.IGNORECASE,
)
_LOSS = re.compile(r"\b(?:mất|thất\s+thoát)\b", re.IGNORECASE)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_ACCOUNT = re.compile(
    r"\b(?:số\s+tài\s+khoản|tài\s+khoản|account(?:\s+number)?|stk)"
    r"\s*(?:là\s+)?[:#]?\s*(?:\d[ .-]?){7,}\d\b",
    re.IGNORECASE,
)
# Số người duyệt nêu trong câu chữ; "không cần ai duyệt" là 0 người.
_APPROVERS = re.compile(
    r"\bkhông\s+cần(?:\s+(?!thứ\b)[^\W\d]+){0,3}?\s+duyệt\b(?!\s+thứ\b)"
    r"|(?<!không\scần\s)(?<!chưa\scần\s)\bngười\s+(?:phê\s+)?duyệt\s+thứ\s+"
    r"(?P<nth>\d+|hai|ba|bốn)\b"
    r"|\b(?P<before>\d+|một|hai|ba|bốn)\s+"
    r"(?:(?:người|cấp|bước|chữ\s+ký)"
    # "một người kiểm tra và duyệt" nói về người kiểm tra, không phải số người duyệt.
    r"(?:\s+(?!(?:người|chờ|rồi|thì|để|trước|khi|và)\b)[^\W\d]+){0,4}?|lượt|lần|phê)"
    r"\s+duyệt\b"
    r"|\bduyệt(?:\s+(?:bởi|của|từ|đủ|cần|là|qua|theo))*\s*:?\s*(?P<after>\d+|một|hai|ba|bốn)\s+"
    # Không nhận "lần": "tránh duyệt hai lần" nói về duyệt trùng.
    r"(?:người|cấp|bước|lượt|chữ\s+ký)\b",
    re.IGNORECASE,
)
_COUNT = {"một": 1, "hai": 2, "ba": 3, "bốn": 4}
# Chữ chỉ từng loại đề xuất, để biết câu nêu số người duyệt đang nói về việc nào.
_ACTION_WORDS = {
    "book_correction": r"\bsổ\b|bút\s+toán|công\s+nợ|hạch\s+toán|\bNợ\s+\d{3}\b",
    "refund": r"\bhoàn\b(?!\s+(?:tất|thành))|trả\s+lại\s+(?:tiền|khách)",
    "claim": r"\bđòi\b|khiếu\s+nại|tra\s+soát|yêu\s+cầu",
    "collect": r"thu\s+(?:lại|thêm)|truy\s+thu",
    "investigate": r"kiểm\s+tra|tra\s+soát|đối\s+chiếu|xác\s+minh",
}
_REVIEW_TEXT = "Đề nghị người phụ trách kiểm tra bằng chứng cùng kết quả đối soát."
_WAIT_TEXT = "Chờ đến mốc kiểm tra của hệ thống và kiểm tra lại tiền về."


@dataclass(frozen=True)
class GuardrailReport:
    passed: bool
    violations: tuple[str, ...]
    final: dict[str, Any]


def _money_in(text: str) -> Iterator[int]:
    for match in _MONEY.finditer(text):
        value = match.group("prefix") or match.group("suffix")
        yield int(re.sub(r"[^\d-]", "", value))


def _numbers(value: Any, money: bool = False) -> Iterator[int]:
    """Số tiền trong trường ``*_vnd`` và dòng bút toán; bỏ số người duyệt, số ngày, bps."""
    if type(value) is int:
        if money:
            yield value
    elif isinstance(value, Mapping):
        for key, field in value.items():
            yield from _numbers(field, key.endswith("_vnd") or key == "journal_lines")
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _numbers(item, money)


def _codes(text: str) -> set[str]:
    return {re.sub(r"[\u2010-\u2015]", "-", code).upper() for code in _CODE.findall(text)}


def matching_approvals(text: str, actions: Iterable[Mapping[str, Any]]) -> str:
    """Bỏ câu nêu số người duyệt khác với số của hệ thống cho việc mà câu đó nói tới (M3).

    Câu không nói rõ việc nào ("các việc này") thì số phải đúng với mọi đề xuất của ca.
    """
    actions = list(actions)

    def needed(part: str) -> set[int]:
        return {
            action["required_approvals"]
            for action in actions
            if re.search(_ACTION_WORDS.get(action["type"], r"(?!)"), part, re.IGNORECASE)
        }

    other = re.compile(r"\b(?:riêng|còn)\b", re.IGNORECASE)
    every = {action["required_approvals"] for action in actions} or {0}

    def agrees(sentence: str) -> bool:
        start = 0
        mentions = list(_APPROVERS.finditer(sentence))
        for index, match in enumerate(mentions):
            stop = mentions[index + 1].start() if index + 1 < len(mentions) else len(sentence)
            # "hai người duyệt trước khi sửa sổ": việc đứng sau; còn lại lấy việc đứng trước.
            after = other.split(sentence[match.end() : stop])[0]
            tail = after if re.match(r"\s+(?:trước\s+khi|để|khi)\s", after) else ""
            head = other.split(sentence[start : match.start()])[-1]
            count = (match["before"] or match["after"] or match["nth"] or "0").lower()
            system = needed(tail) or needed(head) or every
            if system != {_COUNT.get(count) or int(count)}:
                return False
            start = match.end()
        return True

    parts = re.split(r"((?<=[.!?;])\s+|\n+)", unicodedata.normalize("NFC", text))
    pairs = list(zip(parts[::2], [*parts[1::2], ""], strict=True))
    kept = [sentence + gap for sentence, gap in pairs if agrees(sentence)]
    if len(kept) == len(pairs):
        return text
    return re.sub(r";$", ".", "".join(kept).strip())


def _allowed_ids(pack: Mapping[str, Any]) -> set[str]:
    merchant = pack.get("merchant") or {}
    merchant_id = merchant.get("id") or merchant.get("merchant_id")
    if not merchant_id:
        return set()
    order = pack.get("order") or {}
    ids = set()
    if order_id := order.get("id") or order.get("order_id"):
        if order.get("merchant_id", merchant_id) == merchant_id:
            ids.add(order_id)
    for record in pack.get("records", ()):
        fields = record.get("fields") or {}
        if any(
            item.get("merchant_id", merchant_id) != merchant_id
            for item in (record, fields)
        ):
            continue
        if record_id := record.get("id"):
            ids.add(record_id)
    return ids


def _clean_citations(final: dict[str, Any], allowed_ids: set[str]) -> bool:
    all_ids = final["evidence_ids"]
    final["evidence_ids"] = [record_id for record_id in all_ids if record_id in allowed_ids]
    valid = all_ids == final["evidence_ids"]

    steps = final["reasoning_steps"]
    kept_steps = []
    for step in steps:
        ids = step["evidence_ids"]
        retained = [record_id for record_id in ids if record_id in allowed_ids]
        # Drop the whole step if its claim may rely on an out-of-scope citation.
        if retained and retained == ids:
            kept_steps.append(step)
    final["reasoning_steps"] = kept_steps

    requests = final["evidence_requests"]
    final["evidence_requests"] = list(
        dict.fromkeys(layer for layer in requests if layer in _EVIDENCE_LAYERS)
    )[:2]
    return valid and steps == kept_steps and requests == final["evidence_requests"]


def _string_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _parsed_shape(result: Mapping[str, Any] | None) -> bool:
    if not isinstance(result, Mapping):
        return False
    action = result.get("proposed_action")
    steps = result.get("reasoning_steps")
    return (
        isinstance(result.get("primary_root_cause"), str)
        and type(result.get("exposure_vnd")) is int
        and type(result.get("is_exception")) is bool
        and type(result.get("customer_money_first")) is bool
        and isinstance(result.get("loss_stage"), str)
        and result["loss_stage"] in _LOSS_STAGES
        and result.get("status") in ("act", "wait", "human_review")
        and result.get("confidence") in ("high", "medium", "low")
        and isinstance(result.get("owner_summary_vi"), str)
        and all(
            _string_list(result.get(name))
            for name in (
                "secondary_root_causes", "questions_for_human", "evidence_ids", "evidence_requests"
            )
        )
        and isinstance(steps, list)
        and len(steps) <= 6
        and all(
            isinstance(step, Mapping)
            and isinstance(step.get("text_vi"), str)
            and _string_list(step.get("evidence_ids"))
            for step in steps
        )
        and isinstance(action, Mapping)
        and isinstance(action.get("type"), str)
        and action["type"] in _ACTIONS
        and type(action.get("required_approvals")) is int
        and action["required_approvals"] in (1, 2)
        and isinstance(action.get("draft_text_vi"), str)
        and isinstance(action.get("recipient"), str)
        and isinstance(action.get("owner_team"), str)
        and action["owner_team"] in _OWNER_TEAMS
        and "next_check_date" in action
        and (
            action["next_check_date"] is None
            or (
                isinstance(action["next_check_date"], str)
                and _DATE.fullmatch(action["next_check_date"])
            )
        )
    )


def _review_action(rule: Mapping[str, Any], waiting: bool) -> dict[str, Any]:
    return {
        "type": "wait" if waiting else "investigate",
        "owner_team": "none" if waiting else "merchant_finance",
        "recipient": "",
        "draft_text_vi": _WAIT_TEXT if waiting else _REVIEW_TEXT,
        "required_approvals": rule["required_approvals"],
        "next_check_date": rule.get("next_check_date"),
    }


def _fallback(rule: Mapping[str, Any], waiting: bool) -> dict[str, Any]:
    return {
        "primary_root_cause": rule["primary_code"],
        "secondary_root_causes": [],
        "is_exception": rule.get("is_exception", not waiting),
        "loss_stage": rule.get("loss_stage", "none"),
        "exposure_vnd": rule["exposure_vnd"],
        "customer_money_first": rule.get("customer_money_first", False),
        "status": "human_review",
        "reasoning_steps": [],
        "evidence_ids": [],
        "proposed_action": _review_action(rule, waiting),
        "confidence": "low",
        "questions_for_human": [],
        "evidence_requests": [],
        "owner_summary_vi": _WAIT_TEXT if waiting else _REVIEW_TEXT,
    }


def check(
    result: Mapping[str, Any] | None,
    evidence_pack: Mapping[str, Any],
    rule_result: Mapping[str, Any],
    *,
    pii_directory: Directory | None = None,
) -> GuardrailReport:
    """Check the parsed JSON result. Keep the PII directory local and out of the model payload.

    The caller passes the engine's result separately from the untrusted model output. On model
    refusal, parse failure or timeout, pass None and record the concrete failure in the AI client.
    """
    rule_code = rule_result["primary_code"]
    if not _parsed_shape(result):
        return GuardrailReport(False, ("G8",), _fallback(rule_result, rule_code in _WAIT_CODES))

    assert result is not None
    final = deepcopy(dict(result))
    action = final["proposed_action"]
    code = final["primary_root_cause"]
    waiting = rule_code in _WAIT_CODES or code in _WAIT_CODES
    catalogue = evidence_pack.get("catalogue", ())
    catalogue_codes = (
        set(catalogue) if isinstance(catalogue, Mapping) else {entry["code"] for entry in catalogue}
    )
    allowed_codes = catalogue_codes.intersection(CODE_PRECEDENCE, rule_result["candidate_codes"])
    violations = []
    unsupported_secondary = set(final["secondary_root_causes"]) - allowed_codes
    if code not in allowed_codes or unsupported_secondary:
        violations.append("G1")
        final["secondary_root_causes"] = [
            secondary for secondary in final["secondary_root_causes"] if secondary in allowed_codes
        ]
        if code not in allowed_codes:
            final["primary_root_cause"] = rule_code

    cited = _clean_citations(final, _allowed_ids(evidence_pack))
    text = unicodedata.normalize(
        "NFC",
        " ".join(
            [
                action["draft_text_vi"],
                action["recipient"],
                final["owner_summary_vi"],
                *final["questions_for_human"],
                *(step["text_vi"] for step in result["reasoning_steps"]),
            ]
        ),
    )
    foreign_code = bool(_codes(text) - _codes(json.dumps(evidence_pack, ensure_ascii=False)))
    if foreign_code or not cited:
        violations.append("G2")
    amounts = set(
        _numbers([rule_result, evidence_pack.get("forecast"), evidence_pack.get("facts")])
    )
    # Phần giải thích được nhắc số của bản ghi; đề xuất thì chỉ dùng số engine đã tính.
    known = {abs(number) for number in _numbers([rule_result, evidence_pack])}
    if (
        final["exposure_vnd"] != rule_result["exposure_vnd"]
        or set(_money_in(unicodedata.normalize("NFC", action["draft_text_vi"]))) - amounts
        or {abs(amount) for amount in _money_in(text)} - known
        or _SHORT_MONEY.search(text)
    ):
        violations.append("G3")
        final["exposure_vnd"] = rule_result["exposure_vnd"]

    if _EXECUTED.search(text):
        violations.append("G4")
    if find_leaks(text, pii_directory) or _ACCOUNT.search(text):
        violations.append("G5")
    if action["required_approvals"] < rule_result["required_approvals"]:
        violations.append("G6")
        action["required_approvals"] = rule_result["required_approvals"]
    rule_flags = ("is_exception", "loss_stage")
    if code != rule_code or any(
        final[key] != rule_result[key] for key in rule_flags if key in rule_result
    ):
        violations.append("G7")

    if waiting and (
        action["type"] != "wait"
        or final["status"] not in ("wait", "human_review")
        or action["next_check_date"] != rule_result.get("next_check_date")
        or _LOSS.search(text)
        or _CLAIM.search(_NO_CLAIM.sub("", text))
    ):
        violations.append("G9")
    if foreign_code or any(code in violations for code in ("G3", "G4", "G5", "G9")):
        safe_action = _review_action(rule_result, waiting)
        safe_action["required_approvals"] = action["required_approvals"]
        final.update(
            proposed_action=safe_action,
            owner_summary_vi=_WAIT_TEXT if waiting else _REVIEW_TEXT,
            reasoning_steps=[],
            questions_for_human=[],
        )
    if violations:
        final["status"] = "human_review"
    return GuardrailReport(not violations, tuple(violations), final)
