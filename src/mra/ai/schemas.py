"""Structured Claude output for the investigation workflow (AI_DESIGN §5)."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from mra.config import CODE_PRECEDENCE
from mra.types import ActionType, LossStage

RootCause = Literal[*CODE_PRECEDENCE]
EvidenceLayer = Literal[
    "bank_candidates", "cod_waybill", "refunds_chargebacks", "ledger", "tickets"
]
OwnerTeam = Literal[
    "merchant_finance",
    "payment_ops",
    "marketplace_ops",
    "carrier_ops",
    "bank_recon",
    "store_ops",
    "none",
]
CheckDate = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    text_vi: str
    evidence_ids: list[str] = Field(min_length=1)


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: ActionType
    owner_team: OwnerTeam
    recipient: str
    draft_text_vi: str
    required_approvals: Literal[1, 2]
    next_check_date: CheckDate | None


class InvestigationResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    primary_root_cause: RootCause
    secondary_root_causes: list[RootCause]
    is_exception: bool
    loss_stage: LossStage
    exposure_vnd: int
    customer_money_first: bool
    status: Literal["act", "wait", "human_review"]
    reasoning_steps: list[Step] = Field(max_length=6)
    evidence_ids: list[str]
    proposed_action: Action
    confidence: Literal["high", "medium", "low"]
    questions_for_human: list[str]
    evidence_requests: list[EvidenceLayer] = Field(max_length=2)
    owner_summary_vi: str
