"""REC-01: gợi ý giữ / đổi / thêm / bỏ kênh thu tiền + phương án VPBank gần nhất [ĐỀ tr.4 §6.3].

Luật minh bạch trên số đếm của chính cửa hàng (phương thức thanh toán, mã ca, KPI theo kênh).
Không dùng phí hợp đồng sandbox để so với VPBank. Xếp hạng theo mức ảnh hưởng tới tiền của
shop, không ưu tiên VPBank: kênh sàn và kênh đang ổn được khuyên "giữ"; thẻ VPBank trên đó chỉ để
so sánh và nói rõ khi nào mới phù hợp hơn.
"""

from __future__ import annotations

from collections import Counter
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from mra.analyze import GATEWAY_METHODS

CATALOG = Path(__file__).with_name("vpbank_catalog.yaml")
# Giả định của đội: từ 1/5 số đơn của kênh là COD thì đáng thử QR trả trước.
COD_SHARE_MIN = 0.2
MARKETPLACE_METHOD = "ESCROW"
GATEWAY_ERRORS = {
    "DUPLICATE_CAPTURE": "trừ tiền hai lần",
    "FALSE_PAYMENT_SUCCESS": "báo thành công nhưng không có tiền",
    "PROVIDER_HOLD": "nhà cung cấp giữ tiền",
    "CHARGEBACK": "bị ghi nợ tranh chấp thẻ",
}
MARKETPLACE_CODES = {
    "COMMISSION_NOT_ACCRUED", "WITHHOLDING_NOT_ACCRUED", "PAYOUT_NETTING",
    "PLATFORM_SUBSIDY_MISSING", "SHIPPING_OMITTED", "SETTLEMENT_LATE",
}


@cache
def catalog() -> dict[str, dict[str, Any]]:
    return yaml.safe_load(CATALOG.read_text(encoding="utf-8"))["services"]


def _vpbank(key: str) -> dict[str, Any]:
    item = catalog()[key]
    return {
        "service": item["service"],
        "comparison": " ".join(item["comparison"].split()),
        "condition": " ".join(item["condition"].split()),
        "fee_source": dict(item["fee_source"]),
    }


def _pct(value: Any) -> str:
    return "chưa đủ dữ liệu" if value is None else f"{value:.2f}%".replace(".", ",")


def recommend(channels: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """``channels[code] = {"orders": int, "methods": Counter, "codes": Counter, "kpi": dict}``.

    ``methods`` đếm số đơn theo ``method_code``; ``codes`` đếm số ca theo mã chính (kể cả
    IN_TRANSIT); ``kpi`` là ``merchant_kpis(...)["by_channel"][code]``. Trả danh sách đề xuất đã
    xếp hạng (``option_rank`` 1 = nên làm trước).
    """
    found: list[tuple[int, dict[str, Any]]] = []  # (điểm ảnh hưởng, đề xuất)
    for code, facts in sorted(channels.items()):
        before = len(found)
        orders = max(int(facts["orders"]), 1)
        methods: Counter = facts["methods"]
        codes: Counter = facts["codes"]
        kpi = facts.get("kpi") or {}

        if methods.get(MARKETPLACE_METHOD, 0) * 2 >= orders:
            issues = sum(codes[c] for c in MARKETPLACE_CODES)
            fee = (kpi.get("effective_fee_pct") or {}).get("value")
            penalties = (kpi.get("penalty_count") or {}).get("value") or 0
            found.append((issues, {
                "channel": code,
                "action": "keep",
                "reason_vi": (
                    f"Kênh sàn {code}: {orders} đơn, phí hiệu dụng {_pct(fee)}, {penalties} lần "
                    f"bị phạt, {issues} ca lệch phí/khấu trừ/payout. Giữ kênh, nhưng mỗi kỳ đối "
                    "soát hoa hồng, khấu trừ và phạt với báo cáo của sàn."
                ),
                # Tiền sàn trả qua ví sàn, VPBank không thay được; chỉ so cho đơn ngoài sàn.
                "vpbank_option": _vpbank("merchantqr_repeat"),
            }))
            continue

        cod = methods.get("COD", 0)
        cod_late = codes["COD_NOT_REMITTED"]
        if cod and (cod / orders >= COD_SHARE_MIN or cod_late):
            found.append((10 * cod_late + cod, {
                "channel": code,
                "action": "add",
                "reason_vi": (
                    f"{cod}/{orders} đơn của kênh {code} là COD ({round(100 * cod / orders)}%)"
                    + (f", {cod_late} ca hãng đã thu mà chưa nộp tiền" if cod_late else "")
                    + ". Thêm QR trả trước lúc đặt đơn để bớt tiền nằm ở hãng vận chuyển."
                ),
                "vpbank_option": _vpbank("merchantqr_prepay"),
            }))

        transfer = methods.get("TRANSFER", 0)
        unmatched = codes["TRANSFER_UNMATCHED"]
        if transfer or unmatched:
            stuck = (
                f", {unmatched} khoản tiền đã về nhưng chưa gắn được vào đơn vì thiếu nội dung"
                if unmatched
                else ""
            )
            found.append((10 * unmatched + transfer, {
                "channel": code,
                "action": "add",
                "reason_vi": (
                    f"{transfer} đơn của kênh {code} trả bằng chuyển khoản tay{stuck}. QR theo "
                    "từng đơn giúp tiền về tự khớp đúng đơn, kế toán không phải dò sao kê."
                ),
                "vpbank_option": _vpbank("merchantqr_dynamic"),
            }))

        errors = sum(codes[c] for c in GATEWAY_ERRORS)
        if errors and any(methods.get(m) for m in GATEWAY_METHODS):
            kinds = ", ".join(
                f"{codes[c]} ca {name}" for c, name in GATEWAY_ERRORS.items() if codes[c]
            )
            fee = (kpi.get("gateway_fee_pct") or {}).get("value")
            found.append((10 * errors, {
                "channel": code,
                "action": "switch" if errors >= 2 else "keep",
                "reason_vi": (
                    f"Kênh {code} có lỗi cổng thanh toán: {kinds}; phí thẻ, ví và "
                    f"QR qua cổng {_pct(fee)}. "
                    + (
                        "Lỗi lặp lại: nên so cổng thay thế."
                        if errors >= 2
                        else "Mới một lỗi: xử lý ca này trước, theo dõi thêm rồi mới tính đổi cổng."
                    )
                ),
                # Bán tại quầy so với SoftPOS; bán online so với cổng thẻ EcomPay.
                "vpbank_option": _vpbank("softpos" if code == "POS" else "ecompay"),
            }))

        if len(found) == before:
            fee = (kpi.get("effective_fee_pct") or {}).get("value")
            found.append((-1, {
                "channel": code,
                "action": "keep",
                "reason_vi": (
                    f"Kênh {code}: {orders} đơn, phí hiệu dụng {_pct(fee)}. Chưa thấy lỗi cổng "
                    "thanh toán, COD trễ hay chuyển khoản tay cần xử lý. Giữ nguyên cách đang làm."
                ),
                "vpbank_option": _vpbank("softpos_compare" if code == "POS" else "ecompay"),
            }))

    found.sort(key=lambda item: (-item[0], item[1]["channel"]))
    return [{**rec, "option_rank": rank} for rank, (_, rec) in enumerate(found, start=1)]
