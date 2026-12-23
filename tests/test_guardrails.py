from copy import deepcopy

import pytest

from mra.ai.guardrails import check, matching_approvals
from mra.governance.masking import Directory, fold


@pytest.fixture
def case():
    rule = {
        "primary_code": "TRANSFER_UNMATCHED",
        "candidate_codes": ["TRANSFER_UNMATCHED", "ORDER_MAPPING_ERROR"],
        "exposure_vnd": 0,
        "required_approvals": 2,
        "is_exception": True,
        "loss_stage": "unapplied",
    }
    pack = {
        "merchant": {"id": "SHOP-A"},
        "order": {"id": "ORDER-1"},
        "records": [
            {"id": "BANK-1", "fields": {"merchant_id": "SHOP-A"}},
            {"id": "BANK-OTHER", "fields": {"merchant_id": "SHOP-B"}},
        ],
        "catalogue": [{"code": code} for code in rule["candidate_codes"]],
        "forecast": {"contractual_net_vnd": 250_000},
    }
    result = {
        "primary_root_cause": "TRANSFER_UNMATCHED",
        "secondary_root_causes": [],
        "is_exception": True,
        "loss_stage": "unapplied",
        "exposure_vnd": 0,
        "customer_money_first": False,
        "status": "act",
        "reasoning_steps": [
            {"text_vi": "Có một khoản báo có phù hợp.", "evidence_ids": ["BANK-1"]}
        ],
        "evidence_ids": ["ORDER-1", "BANK-1"],
        "proposed_action": {
            "type": "book_correction",
            "owner_team": "bank_recon",
            "recipient": "Kế toán nội bộ",
            "draft_text_vi": "Đề nghị gắn khoản 250.000 đ vào đơn.",
            "required_approvals": 2,
            "next_check_date": None,
        },
        "confidence": "high",
        "questions_for_human": [],
        "evidence_requests": [],
        "owner_summary_vi": "Tiền đã về. Chờ hai người duyệt trước khi gắn vào đơn.",
    }
    return result, pack, rule


def test_valid_case_passes_unchanged(case):
    result, pack, rule = case
    expected = deepcopy(result)
    report = check(result, pack, rule)
    assert report.passed
    assert report.violations == ()
    assert report.final == result == expected


@pytest.mark.parametrize("code", ["UNKNOWN", "DUPLICATE_CAPTURE"])
def test_g1_blocks_missing_catalogue_or_candidate_code(case, code):
    result, pack, rule = case
    result["primary_root_cause"] = code
    report = check(result, pack, rule)
    assert "G1" in report.violations
    assert report.final["primary_root_cause"] == rule["primary_code"]
    assert report.final["status"] == "human_review"


def test_g2_removes_cross_merchant_ids_and_unsupported_requests(case):
    result, pack, rule = case
    result["evidence_ids"].append("BANK-OTHER")
    result["reasoning_steps"].append(
        {"text_vi": "Dòng đối chiếu ngoài shop.", "evidence_ids": ["BANK-OTHER"]}
    )
    result["reasoning_steps"].append({"text_vi": "Không có bằng chứng.", "evidence_ids": []})
    result["evidence_requests"] = ["bank_candidates", "other_merchant", "ledger", "tickets"]
    report = check(result, pack, rule)
    assert report.violations == ("G2",)
    assert report.final["evidence_ids"] == ["ORDER-1", "BANK-1"]
    assert len(report.final["reasoning_steps"]) == 1
    assert report.final["evidence_requests"] == ["bank_candidates", "ledger"]
    assert result["evidence_ids"][-1] == "BANK-OTHER"


@pytest.mark.parametrize("field", ["summary", "step", "draft", "question"])
@pytest.mark.parametrize(
    "code", ["ORD-99999", "ar_subledger:ORD-99999", "stl-00203-001", "PAY\u2011000045"]
)
def test_g2_blocks_a_record_code_that_is_not_in_the_case(case, field, code):
    result, pack, rule = case
    text = f"Đối chiếu thêm với {code}."
    if field == "summary":
        result["owner_summary_vi"] = text
    elif field == "step":
        result["reasoning_steps"][0]["text_vi"] = text
    elif field == "question":
        result["questions_for_human"] = [text]
    else:
        result["proposed_action"]["draft_text_vi"] = text
    report = check(result, pack, rule)
    assert report.violations == ("G2",)
    assert code not in str(report.final)


def test_g2_accepts_codes_anywhere_in_the_pack_and_masked_names(case):
    result, pack, rule = case
    pack["records"][0]["fields"]["settlement_id"] = "STL-00203"
    pack["records"].append({"id": "ar_subledger:ORD-00047", "fields": {"merchant_id": "SHOP-A"}})
    result["owner_summary_vi"] = "Đơn ORD-00047 của KH-3745 nằm trong kỳ STL-00203."
    assert check(result, pack, rule).violations == ()


def test_g3_restores_engine_exposure(case):
    result, pack, rule = case
    result["exposure_vnd"] = 1
    report = check(result, pack, rule)
    assert report.violations == ("G3",)
    assert report.final["exposure_vnd"] == 0
    assert report.final["proposed_action"]["type"] == "investigate"


@pytest.mark.parametrize("amount", ["250.001 đ", "250 001 VND", "VND 250,001"])
def test_g3_replaces_invented_draft_amount(case, amount):
    result, pack, rule = case
    result["proposed_action"]["draft_text_vi"] = f"Đề nghị kiểm tra khoản {amount}."
    report = check(result, pack, rule)
    assert report.violations == ("G3",)
    assert amount not in report.final["proposed_action"]["draft_text_vi"]


@pytest.mark.parametrize("amount", ["9.999.999 đ", "5 triệu", "999k", "1tr5", "năm triệu đồng"])
@pytest.mark.parametrize("field", ["summary", "step", "draft"])
def test_g3_checks_amounts_in_every_text(case, field, amount):
    result, pack, rule = case
    text = f"Hãng còn thiếu shop {amount}."
    if field == "summary":
        result["owner_summary_vi"] = text
    elif field == "step":
        result["reasoning_steps"][0]["text_vi"] = text
    else:
        result["proposed_action"]["draft_text_vi"] = text
    report = check(result, pack, rule)
    assert report.violations == ("G3",)
    assert amount not in str(report.final)


def test_g3_allows_record_amounts_and_masked_names_in_the_explanation(case):
    result, pack, rule = case
    pack["records"][0]["fields"]["amount_vnd"] = -387_000
    result["owner_summary_vi"] = "KH-3K7F chuyển 387.000 đ, 2 trường hợp, 3 kỳ."
    assert check(result, pack, rule).passed


@pytest.mark.parametrize("field", ["owner_summary_vi", "draft_text_vi"])
@pytest.mark.parametrize("amount", ["2 đ", "78 đ", "150 đ"])
def test_g3_does_not_take_counts_days_or_rates_for_money(case, field, amount):
    result, pack, rule = case
    rule["days_overdue"] = 78
    pack["records"][0]["fields"]["percent_bps"] = 150
    pack["rule_result"] = rule
    target = result if field == "owner_summary_vi" else result["proposed_action"]
    target[field] = f"Khoản lệch là {amount}."
    assert check(result, pack, rule).violations == ("G3",)


def test_g3_does_not_read_a_contract_rate_as_money(case):
    result, pack, rule = case
    result["owner_summary_vi"] = "Phí theo hợp đồng 150 bps."
    assert check(result, pack, rule).violations == ()
    result["owner_summary_vi"] = "Phí theo hợp đồng 150 đ."
    assert check(result, pack, rule).violations == ("G3",)


def test_g3_accepts_amounts_from_proposed_journal_lines(case):
    result, pack, rule = case
    rule["actions"] = [{"required_approvals": 2, "journal_lines": [["112", 922_807, 0]]}]
    result["proposed_action"]["draft_text_vi"] = "Đề nghị ghi Nợ 112 922.807 đ."
    assert check(result, pack, rule).violations == ()


def test_g3_does_not_join_account_number_with_amount(case):
    result, pack, rule = case
    result["proposed_action"]["draft_text_vi"] = "Đề nghị ghi Nợ 112 250.000 đ, Có 131 250.000 đ."
    assert check(result, pack, rule).violations == ()
    result["proposed_action"]["draft_text_vi"] = "Đề nghị ghi Nợ 112 250.001 đ."
    assert check(result, pack, rule).violations == ("G3",)


def test_g4_replaces_execution_language(case):
    result, pack, rule = case
    result["proposed_action"]["draft_text_vi"] = "Đã hoàn tiền cho khách."
    report = check(result, pack, rule)
    assert report.violations == ("G4",)
    assert "Đã hoàn" not in report.final["proposed_action"]["draft_text_vi"]
    assert report.final["status"] == "human_review"


@pytest.mark.parametrize(
    ("text", "blocked"),
    [
        ("Tiền đã được hoàn cho khách.", True),
        ("Shop vừa hoàn tiền cho khách.", True),
        ("Đã trả lại tiền cho khách.", True),
        ("Shop đã trả lại 250.000 đ cho khách.", True),
        ("Khách đã trả lại hàng.", False),
        ("Khách đã trả lại 1 đơn.", False),
        ("Hoàn tiền thành công.", True),
        ("Hoàn 250.000 đ cho khách thành công.", True),
        ("Lệnh hoàn tiền thành công.", True),
        ("Tiền được hoàn thành công cho khách.", True),
        ("Sửa sổ xong.", True),
        ("Gửi khiếu nại tới cổng hoàn tất.", True),
        ("Giao dịch thành công, shop thu thành công 250.000 đ.", False),
        ("Khách chuyển khoản thành công, đơn giao thành công.", False),
        ("Chưa hoàn tiền thành công cho khách.", False),
        ("Sau khi hoàn tiền xong thì ghi sổ.", False),
        ("Đề nghị hoàn tiền cho giao dịch thành công thứ hai.", False),
        ("Lệnh hoàn tiền cho khách hoàn tất ngày 27/11 do khách trả hàng.", False),
        ("Khoản hoàn tiền cho khách hoàn tất ngày 27/11.", False),
        ("Khách được hoàn tiền thành công ngày 27/11.", False),
        ("Lệnh hoàn tiền chưa thành công.", False),
        ("Lệnh hoàn tiền không thành công.", False),
        ("Chờ hoàn tiền xong rồi mới đóng ca.", False),
        ("Đề nghị đòi SHOPEE trả 250.000 đ cho đơn có trạng thái hoàn tất.", False),
        ("Hoàn tiền cho đơn này thành công.", True),
        ("Chuyển 250.000 đ cho khách thành công.", True),
        ("Đã đòi tiền hãng.", True),
        ("Vừa đảo bút toán.", True),
        ("Khoản hoàn tiền hoàn tất vào ngày 27/11.", False),
        ("Đề nghị hạch toán khoản hoàn tiền hoàn tất ngày 27/11.", False),
        ("Đề nghị ghi sổ khoản hoàn tiền thành công từ ngày 27/11.", False),
        ("Hạch toán khoản hoàn tiền xong.", True),
        ("Hạch toán khoản phí hoàn tất ngày 30/11.", True),
        ("Ghi sổ khoản hoàn tiền thành công ngày 30/11.", True),
        ("Hoàn tiền thành công vào ngày 27/11.", True),
        # Giới hạn đã biết: mô tả đúng một khoản hoàn trong hồ sơ nhưng vẫn bị chặn.
        ("Cổng báo hoàn tiền thành công nhưng sổ chưa ghi.", True),
    ],
)
def test_g4_covers_common_already_done_wording(case, text, blocked):
    result, pack, rule = case
    result["owner_summary_vi"] = text
    assert check(result, pack, rule).violations == (("G4",) if blocked else ())


@pytest.mark.parametrize("text", ["NGUYEN AN", "Số tài khoản: 123456789012", "0901234567"])
def test_g5_discards_pii_in_free_text(case, text):
    result, pack, rule = case
    result["owner_summary_vi"] = text
    result["proposed_action"]["recipient"] = text
    directory = Directory(people=frozenset({fold("Nguyễn An")}))
    report = check(result, pack, rule, pii_directory=directory)
    assert report.violations == ("G5",)
    assert text not in str(report.final)
    assert report.final["status"] == "human_review"


def test_g6_restores_engine_approvals(case):
    result, pack, rule = case
    result["proposed_action"]["required_approvals"] = 1
    report = check(result, pack, rule)
    assert report.violations == ("G6",)
    assert report.final["proposed_action"]["required_approvals"] == 2
    assert report.final["status"] == "human_review"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("primary_root_cause", "ORDER_MAPPING_ERROR"),
        ("is_exception", False),
        ("loss_stage", "allocation"),
    ],
)
def test_g7_preserves_rule_disagreement_for_review(case, field, value):
    result, pack, rule = case
    result[field] = value
    report = check(result, pack, rule)
    assert report.violations == ("G7",)
    assert report.final[field] == value
    assert report.final["status"] == "human_review"


@pytest.mark.parametrize("result", [None, {"proposed_action": {}}])
def test_g8_missing_or_invalid_result_uses_fallback(case, result):
    _, pack, rule = case
    report = check(result, pack, rule)
    assert report.violations == ("G8",)
    assert report.final["primary_root_cause"] == rule["primary_code"]
    assert report.final["proposed_action"]["type"] == "investigate"
    assert report.final["status"] == "human_review"


@pytest.mark.parametrize("code", ["IN_TRANSIT", "NONE"])
def test_g9_replaces_claim_and_loss_language_with_wait(case, code):
    result, pack, rule = case
    rule.update(
        primary_code=code,
        candidate_codes=[code],
        loss_stage="in_transit" if code == "IN_TRANSIT" else "none",
        is_exception=False,
        next_check_date="2026-12-04",
    )
    pack["catalogue"] = [{"code": code}]
    result.update(
        primary_root_cause=code,
        loss_stage=rule["loss_stage"],
        is_exception=False,
        owner_summary_vi="Khoản tiền này đã mất.",
    )
    result["proposed_action"]["type"] = "claim"
    report = check(result, pack, rule)
    assert report.violations == ("G9",)
    assert report.final["proposed_action"]["type"] == "wait"
    assert report.final["proposed_action"]["next_check_date"] == rule["next_check_date"]
    assert report.final["status"] == "human_review"
    assert "mất" not in report.final["owner_summary_vi"]


@pytest.mark.parametrize(
    ("draft", "blocked"),
    [
        ("Đề nghị khiếu nại hãng và đòi ngay khoản này.", True),
        ("Chưa đề nghị đòi tiền; chờ đến ngày kiểm lại.", False),
        ("Hãy đòi tiền ngay.", True),
        ("Tiền chưa về, đòi hãng ngay.", True),
        ("Tiền chưa về nên khiếu nại hãng.", True),
        ("Tiền chưa đến nên đòi ngay.", True),
        ("Không cần chờ, hãy hoàn tiền cho khách.", True),
        ("Yêu cầu hãng nộp tiền ngay.", True),
        ("Không cần đòi. Chưa cần khiếu nại hãng.", False),
        ("Chưa cần đối soát hay đòi tiền; khách đã trả lại hàng.", False),
        ("Hiện chưa cần truy thu hay điều chỉnh sổ.", False),
        ("Chưa cần yêu cầu hãng nộp tiền, không cần phải đòi.", False),
        ("Chưa có lý do để khiếu nại. Chờ thu hộ hoàn tất.", False),
        ("Chưa đủ căn cứ để đòi hãng. Tiền đang trên đường về.", False),
        ("Chưa tới lúc đòi tiền.", False),
        ("Chưa phải lúc khiếu nại.", False),
        ("Không đề xuất đòi tiền.", False),
        ("Không có khoản nào cần đòi.", False),
        ("Không có tranh chấp, khiếu nại hay hoàn tiền.", False),
        ("Không cần tra soát, đòi tiền hay hoàn tiền.", False),
        ("Không cần liên hệ hãng để đòi.", False),
        ("Không cần tra soát, đòi hãng ngay.", True),
        ("Tiền chưa quá hạn nên đòi ngay.", True),
        ("Yêu cầu hãng chuyển tiền ngay.", True),
        ("Hoàn 250.000 đ cho khách ngay.", True),
        ("Chưa đến hạn đòi tiền.", False),
        ("Chưa đến ngày đòi tiền.", False),
        ("Chưa có cơ sở để đòi tiền.", False),
        ("Shop chưa cần liên hệ hãng vận chuyển để đòi tiền.", False),
        ("Chưa cần khiếu nại, đòi tiền.", False),
        ("Chưa phải khoản cần đòi.", False),
        ("Tiền chưa đến hạn nên đòi ngay.", True),
        ("Chưa đến hạn, đòi tiền ngay.", True),
        ("Không cần khiếu nại, đòi tiền ngay.", True),
        ("Yêu cầu hãng thanh toán ngay.", True),
        ("Chưa cần yêu cầu hãng thanh toán.", False),
        ("Yêu cầu GHTK thanh toán.", True),
        ("Khách đã nhận yêu cầu thanh toán QR.", False),
        ("Yêu cầu cổng thanh toán xác nhận trạng thái giao dịch.", False),
        ("Theo dõi yêu cầu trên cổng thanh toán đến ngày hẹn.", False),
        ("Yêu cầu kiểm tra thanh toán vào ngày hẹn.", False),
        ("Yêu cầu đối soát thanh toán vào ngày hẹn.", False),
        ("Yêu cầu của khách về thanh toán đang chờ.", False),
        ("Đề nghị tạm dừng hoàn tiền, chờ tiền về.", False),
        ("Đề nghị khoan hoàn tiền cho khách.", False),
        ("Đề nghị shop hoàn tiền cho khách.", True),
        ("Đề nghị shop hoàn 250.000 đ cho khách.", True),
        ("Không đề nghị shop hoàn tiền.", False),
        ("Đề nghị chờ đơn hoàn tất.", False),
    ],
)
def test_g9_blocks_claim_text_while_money_is_in_transit(case, draft, blocked):
    result, pack, rule = case
    rule.update(
        primary_code="IN_TRANSIT",
        candidate_codes=["IN_TRANSIT"],
        loss_stage="in_transit",
        is_exception=False,
        next_check_date="2026-12-04",
    )
    pack["catalogue"] = [{"code": "IN_TRANSIT"}]
    result.update(
        primary_root_cause="IN_TRANSIT",
        loss_stage="in_transit",
        is_exception=False,
        status="wait",
    )
    result["proposed_action"].update(
        type="wait", next_check_date="2026-12-04", draft_text_vi=draft
    )
    assert check(result, pack, rule).violations == (("G9",) if blocked else ())


_REFUND, _BOOKS, _CLAIM = (
    {"type": kind, "required_approvals": count}
    for kind, count in (("refund", 1), ("book_correction", 2), ("claim", 1))
)
_MIXED = [_REFUND, _BOOKS, _CLAIM]


@pytest.mark.parametrize(
    ("text", "actions", "shown"),
    [
        # Ca thu trùng: ba đề xuất cần 1, 2 và 1 người.
        ("Có thu trùng. Các việc này chờ hai người duyệt.", _MIXED, "Có thu trùng."),
        ("Chờ duyệt; cần hai người duyệt.", _MIXED, "Chờ duyệt."),
        ("Hoàn tiền và sửa sổ cần hai người duyệt.", _MIXED, ""),
        ("Hoàn tiền cho khách, chờ 2 người duyệt.", _MIXED, ""),
        ("Không cần ai duyệt.", _MIXED, ""),
        ("Việc sửa sổ cần hai người duyệt.", _MIXED, None),
        ("Đòi phí rồi chờ hai người duyệt trước khi sửa sổ.", _MIXED, None),
        ("Hoàn tiền cần một người duyệt, sửa sổ cần hai người duyệt.", _MIXED, None),
        ("Cần hai người duyệt để sửa sổ, riêng hoàn tiền một người duyệt.", _MIXED, None),
        ("Chờ người duyệt xác nhận.", _MIXED, None),
        ("Hoàn tiền phải được hai người có quyền duyệt.", _MIXED, ""),
        ("Hoàn tiền cần 2 lượt duyệt.", _MIXED, ""),
        ("Hoàn tiền cần bốn người quản lý duyệt.", _MIXED, ""),
        ("Hoàn tiền không cần người thứ hai duyệt.", _MIXED, None),
        ("Khách bị trừ tiền hai lần, chờ duyệt hoàn tiền.", _MIXED, None),
        ("Hai khoản do một người trả rồi chờ duyệt hoàn tiền.", _MIXED, None),
        ("Cần một người kiểm tra trước khi duyệt sửa sổ.", _MIXED, None),
        ("Cần một người kiểm tra và duyệt.", [_BOOKS], None),
        ("Hoàn tiền cần duyệt hai cấp.", _MIXED, ""),
        ("Hoàn tiền cần phê duyệt 2 cấp.", _MIXED, ""),
        ("Hoàn tiền cần người duyệt thứ hai.", _MIXED, ""),
        ("Hoàn tiền cần hai chữ ký duyệt.", _MIXED, ""),
        ("Hoàn tiền không cần người duyệt thứ hai.", _MIXED, None),
        ("Hoàn tiền chưa cần người duyệt thứ hai.", _MIXED, None),
        ("Hoàn tiền cần người phê duyệt thứ hai.", _MIXED, ""),
        ("Hoàn tiền phải duyệt qua hai cấp.", _MIXED, ""),
        ("Tránh duyệt hai lần khoản hoàn.", _MIXED, None),
        ("Sửa sổ cần duyệt hai cấp.", _MIXED, None),
        ("Sửa sổ cần người duyệt thứ hai.", _MIXED, None),
        # Mọi đề xuất cùng một số.
        ("Việc này cần hai người duyệt.", [_BOOKS, _BOOKS], None),
        ("Chờ duyệt bởi hai người trước khi ghi sổ.", [_BOOKS], None),
        ("Cần 1 người duyệt.", [_BOOKS], ""),
        ("Duyệt bởi một người.", [_BOOKS], ""),
        # Ca chờ tiền về không có gì để duyệt.
        ("Chờ tiền về. Cần hai người duyệt.", [], "Chờ tiền về."),
        ("Không cần ai duyệt.", [], None),
    ],
)
def test_text_that_contradicts_the_system_approver_counts_is_dropped(text, actions, shown):
    assert matching_approvals(text, actions) == (text if shown is None else shown)
