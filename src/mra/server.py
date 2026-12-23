"""Server HTTP (FastAPI) bọc ``mra.api`` (EXT-02). Không có logic riêng: mỗi route gọi đúng một hàm.

- Phạm vi cửa hàng lấy từ header bắt buộc ``X-Merchant-Id``. Mã cửa hàng không có → 404.
- ``ScopeError`` → 403: đơn, đề xuất, ca của shop khác HOẶC không tồn tại trả cùng một lỗi để không
  lộ bản ghi thuộc shop nào (docs/API.md). ``ApprovalError``/``ValueError`` → 422; đề xuất vừa đổi
  ở phiên khác (``RuntimeError``) → 409.
- Duyệt/từ chối đi qua ``api.approve`` nên giữ nguyên luật duyệt và audit. Không route nào chuyển
  tiền, ghi sổ hay gửi gì: đủ người duyệt chỉ chuyển đề xuất sang ``ready_manual``.
- Phân tích AI chỉ đọc (``api.ai_analysis`` theo ``AI_MODE``), không gọi Claude trong request.

Chạy: ``make api`` rồi mở ``/docs``. Xuất schema: ``python -m mra.server > docs/openapi.json``.
"""

from __future__ import annotations

import json
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from mra import __version__, api

app = FastAPI(
    title="Merchant Revenue Assurance API",
    version=__version__,
    description=(
        "Đối soát doanh thu cho cửa hàng: hàng đợi ngoại lệ, chi tiết ca, đề xuất và phê duyệt. "
        "Hệ thống chỉ đề xuất; không chuyển tiền, không ghi sổ, không gửi tin. "
        "Header X-Merchant-Id là phạm vi phiên mô phỏng, chưa phải xác thực."
    ),
)


def _error(status: int):
    async def handler(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=status, content={"detail": str(exc)})

    return handler


app.add_exception_handler(api.ScopeError, _error(403))
app.add_exception_handler(ValueError, _error(422))  # gồm ApprovalError
app.add_exception_handler(RuntimeError, _error(409))


def _merchant(x_merchant_id: Annotated[str, Header()]) -> str:
    if x_merchant_id not in api.merchant_ids():
        raise HTTPException(404, f"Không có cửa hàng {x_merchant_id}")
    return x_merchant_id


Merchant = Annotated[str, Depends(_merchant)]
Many = Annotated[list[str] | None, Query()]


class Decision(BaseModel):
    approver: str
    decision: Literal["approve", "reject"] = "approve"
    comment: str = ""


@app.get("/merchant-overview")
def merchant_overview(merchant_id: Merchant) -> dict[str, Any]:
    return api.merchant_overview(merchant_id)


@app.get("/merchant-kpis")
def merchant_kpis(merchant_id: Merchant) -> dict[str, Any]:
    return api.merchant_kpis(merchant_id)


@app.get("/exception-queue")
def exception_queue(
    merchant_id: Merchant,
    include_in_transit: bool = False,
    code: Many = None,
    owner_team: Many = None,
    priority: Many = None,
    aging_bucket: Many = None,
) -> list[dict[str, Any]]:
    filters = dict(code=code, owner_team=owner_team, priority=priority, aging_bucket=aging_bucket)
    wanted = {key: value for key, value in filters.items() if value}
    return api.exception_queue(merchant_id, include_in_transit, **wanted)


@app.get("/orders/{order_id}/case")
def case(order_id: str, merchant_id: Merchant) -> dict[str, Any]:
    return api.case(order_id, merchant_id)


@app.get("/orders/{order_id}/forecast")
def forecast(order_id: str, merchant_id: Merchant) -> dict[str, Any]:
    return api.forecast(order_id, merchant_id)


@app.get("/orders/{order_id}/money-path")
def money_path(order_id: str, merchant_id: Merchant) -> dict[str, Any]:
    return api.money_path(order_id, merchant_id)


@app.get("/orders/{order_id}/ai-analysis")
def ai_analysis(order_id: str, merchant_id: Merchant) -> dict[str, Any]:
    return api.ai_analysis(order_id, merchant_id)


@app.get("/orders/{order_id}/tickets")
def case_tickets(order_id: str, merchant_id: Merchant) -> list[dict[str, Any]]:
    return api.case_tickets(order_id, merchant_id)


@app.get("/bank-signals")
def bank_signals(merchant_id: Merchant) -> dict[str, Any]:
    return api.bank_signals(merchant_id)


@app.get("/follow-up-cases")
def follow_up_cases(merchant_id: Merchant) -> list[dict[str, Any]]:
    return api.follow_up_cases(merchant_id)


@app.get("/owner-summary")
def owner_summary(merchant_id: Merchant) -> dict[str, Any] | None:
    return api.owner_summary(merchant_id)


@app.get("/pending-actions")
def pending_actions(merchant_id: Merchant) -> list[dict[str, Any]]:
    return api.pending_actions(merchant_id)


@app.post("/actions/{action_id}/approve")
def approve(action_id: str, body: Decision, merchant_id: Merchant) -> dict[str, Any]:
    """Ghi quyết định duyệt/từ chối (``decision``) của ``approver``; từ chối phải có ``comment``."""
    api.pending_actions(merchant_id)  # đồng bộ trước: đề xuất engine đã đổi hoặc rút thì chặn
    return api.approve(action_id, body.approver, merchant_id, body.decision, body.comment)


@app.get("/audit-log")
def audit_log(
    merchant_id: Merchant,
    case_id: str | None = None,
    actor: str | None = None,
    event: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict[str, Any]]:
    return api.audit_log(merchant_id, case_id, actor, event, date_from, date_to)


@app.get("/consents")
def consents(merchant_id: Merchant) -> list[dict[str, Any]]:
    return api.consents(merchant_id)


if __name__ == "__main__":
    print(json.dumps(app.openapi(), ensure_ascii=False, indent=2))
