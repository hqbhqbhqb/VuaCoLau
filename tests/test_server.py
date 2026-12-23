"""EXT-02: server FastAPI bọc ``mra.api``: mã lỗi HTTP, phạm vi merchant, luồng duyệt, OpenAPI.

Người duyệt mô phỏng lấy từ config/users.yaml; ca ORD-00373 (MCH-011) như tests/test_governance.py.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from mra import api, config
from mra.server import app

client = TestClient(app)


def _as(merchant_id):
    return {"X-Merchant-Id": merchant_id}


def test_openapi_matches_docs_and_only_approve_writes():
    schema = client.get("/openapi.json").json()
    saved = json.loads((config.ROOT / "docs" / "openapi.json").read_text(encoding="utf-8"))
    routes = {(path, method) for path, ops in schema["paths"].items() for method in ops}
    assert routes == {(path, method) for path, ops in saved["paths"].items() for method in ops}
    assert {r for r in routes if r[1] != "get"} == {("/actions/{action_id}/approve", "post")}


def test_errors_map_to_http_status(monkeypatch):
    monkeypatch.setattr(api, "merchant_ids", lambda: ["SHOP-1", "SHOP-2"])

    def case(order_id, merchant_id):
        if merchant_id != "SHOP-1":
            raise api.ScopeError("Đơn không thuộc merchant")
        return {"order_id": order_id}

    calls = []

    def approve(action_id, approver, merchant_id, decision, comment):
        calls.append((action_id, approver, merchant_id, decision, comment))
        if approver == "trùng":
            raise api.ApprovalError("Người duyệt 2 phải là người khác")
        if approver == "cũ":
            raise RuntimeError("Đề xuất vừa đổi ở phiên khác")
        return {"status": "approved_1"}

    monkeypatch.setattr(api, "case", case)
    monkeypatch.setattr(api, "approve", approve)
    synced = []
    monkeypatch.setattr(api, "pending_actions", synced.append)

    assert client.get("/orders/ORD-1/case", headers=_as("SHOP-1")).json() == {"order_id": "ORD-1"}
    assert client.get("/orders/ORD-1/case", headers=_as("SHOP-2")).status_code == 403
    assert client.get("/orders/ORD-1/case", headers=_as("SHOP-9")).status_code == 404
    assert client.get("/orders/ORD-1/case").status_code == 422  # thiếu header

    url = "/actions/ACT-1/approve"
    ok = client.post(url, headers=_as("SHOP-1"), json={"approver": "A", "decision": "reject",
                                                       "comment": "Sai số"})
    assert ok.json() == {"status": "approved_1"}
    assert calls == [("ACT-1", "A", "SHOP-1", "reject", "Sai số")]
    assert synced == ["SHOP-1"]  # đồng bộ đề xuất trước khi ghi phiếu
    bad = client.post(url, headers=_as("SHOP-1"), json={"approver": "trùng"})
    assert (bad.status_code, bad.json()) == (422, {"detail": "Người duyệt 2 phải là người khác"})
    assert client.post(url, headers=_as("SHOP-1"), json={"approver": "cũ"}).status_code == 409
    wrong = client.post(url, headers=_as("SHOP-1"), json={"approver": "A", "decision": "execute"})
    assert wrong.status_code == 422 and len(calls) == 3  # quyết định lạ không tới api.approve


@pytest.fixture()
def rapi(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "DB_PATH", db_path)
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    api.reset()
    yield api
    api.reset()


@pytest.mark.data
def test_requests_are_scoped_to_the_header_merchant(rapi):
    mine = client.get("/orders/ORD-00047/case", headers=_as("MCH-018"))
    assert mine.status_code == 200 and mine.json() == rapi.case("ORD-00047", "MCH-018")
    ai = client.get("/orders/ORD-00047/ai-analysis", headers=_as("MCH-018")).json()
    assert ai == {  # AI_MODE=off trong test
        "source": "off",
        "result": None,
        "violations": [],
        "round": 1,
        "requested": [],
        "added": [],
    }
    for path in ("case", "forecast", "money-path", "ai-analysis"):
        assert client.get(f"/orders/ORD-00047/{path}", headers=_as("MCH-011")).status_code == 403
    # Mã đơn không tồn tại trả cùng lỗi với đơn của shop khác (không lộ đơn thuộc shop nào).
    assert client.get("/orders/ORD-99999/case", headers=_as("MCH-018")).status_code == 403
    assert client.get("/merchant-overview", headers=_as("MCH-999")).status_code == 404
    queue = client.get("/exception-queue", headers=_as("MCH-018"), params={"priority": ["P2"]})
    assert queue.json() == rapi.exception_queue("MCH-018", priority=["P2"])


@pytest.mark.data
def test_approve_keeps_maker_and_checker_apart(rapi):
    case = rapi.case("ORD-00373", "MCH-011")
    book = {a["type"]: a for a in case["actions"]}["book_correction"]  # đổi sổ → 2 người
    rapi.edit_draft(book["action_id"], "Chủ shop MCH-011", "MCH-011", book["draft_text"] + "\n.")
    url = f"/actions/{book['action_id']}/approve"

    def post(merchant_id, approver, **body):
        return client.post(url, headers=_as(merchant_id), json={"approver": approver, **body})

    assert post("MCH-018", "Ops thanh toán 1").status_code == 403  # đề xuất của shop khác
    first = post("MCH-011", "Ops thanh toán 1")
    assert (first.status_code, first.json()["status"]) == (200, "approved_1")
    assert "người khác" in post("MCH-011", "Ops thanh toán 1").json()["detail"]  # cùng người
    assert "sửa nháp" in post("MCH-011", "Chủ shop MCH-011").json()["detail"]  # maker
    assert post("MCH-011", "Kế toán trưởng MCH-011", decision="reject").status_code == 422
    done = post("MCH-011", "Kế toán trưởng MCH-011")
    assert done.json()["status"] == "ready_manual"  # chỉ sẵn sàng làm thủ công ngoài hệ thống
    query = {"case_id": case["case_id"], "event": "approve"}
    events = client.get("/audit-log", headers=_as("MCH-011"), params=query).json()
    assert [e["actor"] for e in events] == ["Ops thanh toán 1", "Kế toán trưởng MCH-011"]
    assert client.get("/audit-log", headers=_as("MCH-018"),
                      params={"case_id": case["case_id"]}).status_code == 403
