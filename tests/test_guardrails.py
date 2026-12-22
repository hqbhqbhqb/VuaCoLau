from copy import deepcopy

import pytest

from mra.ai.guardrails import check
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
