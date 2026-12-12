"""Duyệt 1/2 người và maker ≠ checker (03 §5.5; ĐỀ tr.4 §6.4, tr.11). KHÔNG có hàm thực hiện.

- ``required_approvals``: 2 nếu ``amount_vnd > 1.000.000`` (lớn hơn hẳn) hoặc đề xuất đổi sổ;
  ngược lại 1.
- Người duyệt 1 phải thuộc ``owner_team`` của đề xuất.
- Người duyệt 2 phải là chủ shop, kế toán trưởng hoặc kế toán dịch vụ, và khác người duyệt 1.
- Người đã sửa nháp (maker) không được duyệt hay từ chối đề xuất đó.
- Người ra quyết định phải có trong ``config/users.yaml`` và được phép với merchant của phiên.
- Đủ số người duyệt → ``ready_manual``: "Sẵn sàng thực hiện thủ công ngoài hệ thống".

Sai luật thì ``ApprovalError`` (một ``ValueError``) với thông báo nêu rõ lý do để hiện cho người
dùng. Danh sách người dùng chỉ là mô phỏng: tên chung chung, không phải người thật.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from mra import config

USERS_PATH = config.CONFIG_DIR / "users.yaml"
DECISIONS = ("approve", "reject")
OPEN_STATUSES = ("proposed", "approved_1")
READY_STATUS = "ready_manual"
ALL_MERCHANTS = "*"

# Người duyệt 2 (03 §5.5).
CHECKER_TEAMS: dict[str, str] = {
    "chu_shop": "chủ shop",
    "ke_toan_truong": "kế toán trưởng",
    "ke_toan_dich_vu": "kế toán dịch vụ",
}
# Đội chịu trách nhiệm (cột default_owner của reference/root_causes.csv) → tên hiển thị.
OWNER_TEAMS: dict[str, str] = {
    "payment_ops": "vận hành thanh toán",
    "carrier_ops": "vận hành vận chuyển",
    "merchant_finance": "tài chính shop",
    "bank_recon": "đối soát ngân hàng",
    "store_ops": "quản lý cửa hàng",
    "marketplace_ops": "vận hành sàn",
}


class ApprovalError(ValueError):
    """Quyết định duyệt/sửa nháp không hợp lệ; thông báo nêu rõ lý do."""


def required_approvals(amount_vnd: int, changes_books: bool) -> int:
    """Số người duyệt (03 §5.5): > 1.000.000 (lớn hơn hẳn) hoặc đổi sổ → 2, ngược lại 1."""
    return 2 if changes_books or amount_vnd > config.APPROVAL_THRESHOLD_VND else 1


def team_label(team: str | None) -> str:
    if team is None:
        return "-"
    return OWNER_TEAMS.get(team) or CHECKER_TEAMS.get(team) or team


@dataclass(frozen=True)
class User:
    name: str
    team: str
    merchants: tuple[str, ...]  # ("*",) = mọi merchant

    def allowed(self, merchant_id: str) -> bool:
        return ALL_MERCHANTS in self.merchants or merchant_id in self.merchants

    @property
    def is_checker(self) -> bool:
        return self.team in CHECKER_TEAMS


def same_person(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


@lru_cache(maxsize=4)
def _registry(path: Path) -> tuple[tuple[User, ...], tuple[tuple[str, str], ...]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    users = tuple(
        User(
            name=str(item["name"]).strip(),
            team=str(item["team"]).strip(),
            merchants=tuple(str(m).strip() for m in item.get("merchants") or ()),
        )
        for item in data.get("users") or ()
    )
    templates = tuple(
        (str(item["name"]).strip(), str(item["team"]).strip())
        for item in data.get("per_merchant") or ()
    )
    teams = set(OWNER_TEAMS) | set(CHECKER_TEAMS)
    seen: set[str] = set()
    for user in users:
        key = user.name.casefold()
        if not user.name or key in seen:
            raise ValueError(f"{path}: tên người dùng trống hoặc trùng: {user.name!r}")
        if user.team not in teams:
            raise ValueError(f"{path}: đội không hợp lệ {user.team!r} của {user.name!r}")
        if not user.merchants:
            raise ValueError(f"{path}: {user.name!r} thiếu danh sách merchants")
        seen.add(key)
    for name, team in templates:
        if "{merchant_id}" not in name or team not in teams:
            raise ValueError(f"{path}: mẫu per_merchant không hợp lệ: {name!r} / {team!r}")
    return users, templates


def users_for(merchant_id: str, path: Path | None = None) -> list[User]:
    """Người dùng mô phỏng được phép với merchant (gồm cả mẫu ``per_merchant``)."""
    users, templates = _registry(path or USERS_PATH)
    out = [u for u in users if u.allowed(merchant_id)]
    out += [
        User(name=name.format(merchant_id=merchant_id), team=team, merchants=(merchant_id,))
        for name, team in templates
    ]
    return out


def find_user(name: str, merchant_id: str, path: Path | None = None) -> User | None:
    return next((u for u in users_for(merchant_id, path) if same_person(u.name, name)), None)


def require_user(name: str, merchant_id: str, path: Path | None = None) -> User:
    clean = (name or "").strip()
    if not clean:
        raise ApprovalError("Cần ghi tên người dùng")
    user = find_user(clean, merchant_id, path)
    if user is None:
        raise ApprovalError(
            f"{clean} không có trong danh sách người dùng của {merchant_id} (config/users.yaml)"
        )
    return user


@dataclass(frozen=True)
class Decision:
    step: int  # người duyệt thứ mấy của đề xuất (1 hoặc 2)
    new_status: str
    user: User


def needed(action: Mapping[str, Any]) -> int:
    """Số người duyệt cần cho đề xuất: không bao giờ ít hơn luật §5.5."""
    return max(
        int(action["required_approvals"]),
        required_approvals(int(action["amount_vnd"]), bool(action["changes_books"])),
    )


def check_decision(
    action: Mapping[str, Any],
    name: str,
    merchant_id: str,
    decision: str,
    approvals: Sequence[Mapping[str, Any]],
    makers: Iterable[str] = (),
    path: Path | None = None,
) -> Decision:
    """Kiểm một quyết định duyệt/từ chối theo 03 §5.5; sai thì ``ApprovalError``.

    ``approvals``: các phiếu của nội dung hiện tại; ``makers``: những người đã sửa nháp.
    """
    clean = (name or "").strip()
    if not clean:
        raise ApprovalError("Cần ghi tên người duyệt")
    if decision not in DECISIONS:
        raise ApprovalError(f"decision phải là một trong {DECISIONS}")
    if action["status"] not in OPEN_STATUSES:
        raise ApprovalError(f"Đề xuất đã ở trạng thái {action['status']}, không duyệt thêm")
    user = find_user(clean, merchant_id, path)
    if user is None:
        raise ApprovalError(
            f"{clean} không có trong danh sách người duyệt của {merchant_id} (config/users.yaml)"
        )
    if any(same_person(m, user.name) for m in makers):
        raise ApprovalError(
            f"{user.name} đã sửa nháp (maker) nên không được duyệt đề xuất này; "
            "cần người khác duyệt"
        )
    if any(same_person(a["approver"], user.name) for a in approvals):
        raise ApprovalError(
            f"{user.name} đã duyệt đề xuất này; người duyệt tiếp theo phải là người khác"
        )
    step = 1 + sum(a["decision"] == "approve" for a in approvals)
    owner = action["owner_team"]
    if step == 1 and user.team != owner:
        raise ApprovalError(
            f"Người duyệt 1 phải thuộc đội {team_label(owner)} ({owner}); "
            f"{user.name} thuộc {team_label(user.team)}"
        )
    if step >= 2 and not user.is_checker:
        raise ApprovalError(
            "Người duyệt 2 phải là chủ shop, kế toán trưởng hoặc kế toán dịch vụ; "
            f"{user.name} thuộc {team_label(user.team)}"
        )
    if decision == "reject":
        new_status = "rejected"
    else:
        new_status = READY_STATUS if step >= needed(action) else "approved_1"
    return Decision(step=step, new_status=new_status, user=user)


def eligible_approvers(
    action: Mapping[str, Any],
    merchant_id: str,
    approvals: Sequence[Mapping[str, Any]],
    makers: Iterable[str] = (),
    path: Path | None = None,
) -> list[str]:
    """Tên những người được ra quyết định ở bước tiếp theo (UI cho chọn; rỗng nếu đã chốt)."""
    makers = tuple(makers)
    out = []
    for user in users_for(merchant_id, path):
        try:
            check_decision(action, user.name, merchant_id, "approve", approvals, makers, path)
        except ApprovalError:
            continue
        out.append(user.name)
    return out
