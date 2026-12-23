"""Phiên demo UI-01. Chọn vai trò mô phỏng, chưa xác thực danh tính."""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from mra import api

ROLES = {
    "owner": "Chủ shop",
    "accountant": "Kế toán",
    "bank_rm": "RM ngân hàng",
    "approver": "Người duyệt",
}
TEAMS = {
    "payment_ops": "Vận hành thanh toán",
    "carrier_ops": "Vận hành vận chuyển",
    "merchant_finance": "Tài chính cửa hàng",
    "bank_recon": "Đối soát ngân hàng",
    "store_ops": "Quản lý cửa hàng",
    "marketplace_ops": "Vận hành sàn",
}


@dataclass(frozen=True)
class Scope:
    merchant_id: str
    role: str
    team: str | None = None

    @property
    def approval_teams(self) -> tuple[str, ...]:
        if self.role == "approver" and self.team:
            return (self.team,)
        if self.role == "owner":
            return ("chu_shop",)
        if self.role == "accountant":
            return ("ke_toan_truong", "ke_toan_dich_vu")
        return ()

    def sees_pending(self, row: dict) -> bool:
        if self.role == "approver":
            return row["owner_team"] == self.team and row["approvals_done"] == 0
        return self.role in ("owner", "accountant")


def start(selection: dict) -> Scope:
    """Kiểm tra lại dữ liệu từ component trước khi thay phiên."""
    if not isinstance(selection, dict):
        raise ValueError("Lựa chọn không hợp lệ.")
    role, team = selection.get("role"), selection.get("team")
    merchant = selection.get("merchant_id")
    if not isinstance(role, str) or role not in ROLES:
        raise ValueError("Hãy chọn một vai trò.")
    if role == "approver":
        if not isinstance(team, str) or team not in TEAMS:
            raise ValueError("Hãy chọn đội phê duyệt.")
    elif team is not None:
        raise ValueError("Vai trò này không chọn đội phê duyệt.")
    if not isinstance(merchant, str) or merchant not in api.merchant_ids():
        raise ValueError("Hãy chọn mã cửa hàng trong danh sách.")
    scope = Scope(merchant, role, team)
    reset()
    st.session_state.update(scope=scope, merchant_id=merchant, role=role, approver_team=team)
    return scope


def reset() -> None:
    st.session_state.clear()
    st.query_params.clear()


def require_scope(*, overview: bool = False, approval: bool = False) -> Scope:
    """Đặt trước mọi truy vấn trên trang nghiệp vụ. RM chỉ vào phần tổng hợp ở Home."""
    scope = st.session_state.get("scope")
    if not isinstance(scope, Scope) or scope.role == "bank_rm":
        st.switch_page("Home.py")
        st.stop()
    if st.query_params.get("merchant", scope.merchant_id) != scope.merchant_id:
        st.error("Liên kết này không thuộc cửa hàng đang chọn.")
        st.page_link("Home.py", label="Đổi phiên làm việc")
        st.stop()
    if overview:
        if scope.role not in ("owner", "accountant"):
            st.switch_page("pages/5_Phe_duyet.py")
            st.stop()
        return scope
    if approval:  # Phê duyệt và Chi tiết ca tự hiển thị thông tin phiên.
        return scope
    if scope.role in ("owner", "accountant"):
        st.page_link("pages/1_Tong_quan.py", label="Về tổng quan")
    label = TEAMS[scope.team] if scope.team else ROLES[scope.role]
    st.caption(f"{scope.merchant_id} · {label} · Phiên demo")
    st.page_link("Home.py", label="Đổi vai trò hoặc cửa hàng")
    return scope
