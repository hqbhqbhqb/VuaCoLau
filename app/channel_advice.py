"""Adapter tạm cho REC-01. Chỉ minh họa khi API chưa được khai báo."""

import json
import logging
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from mra import api

FIXTURE = Path(__file__).with_name("fixtures") / "channel_options.json"
ACTIONS = {"keep", "switch", "add", "drop"}


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Thiếu nội dung")
    return value.strip()


def _option(item):
    """vpbank_option = service, comparison, condition, fee_source, option_rank (nếu có)."""
    source = item["fee_source"]
    if source != "ASSUMPTION":
        url = _text(source["url"])
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Nguồn phí không hợp lệ")
        source = {"url": url, "date": date.fromisoformat(source["date"]).isoformat()}
    rank = item.get("option_rank")
    if rank is not None and (type(rank) is not int or rank < 1):
        raise ValueError("Thứ hạng không hợp lệ")
    return {
        "service": _text(item["service"]),
        "comparison": _text(item["comparison"]),
        "condition": _text(item["condition"]),
        "option_rank": rank,
        "fee_source": source,
    }


def _card(row, merchant):
    if row.get("merchant_id", merchant) != merchant or row["action"] not in ACTIONS:
        raise ValueError("Đề xuất sai phạm vi hoặc hành động")
    rank = row["option_rank"]
    if type(rank) is not int or rank < 1:
        raise ValueError("Thứ hạng không hợp lệ")
    option = row.get("vpbank_option")
    return {
        "action": row["action"],
        "channel": _text(row["channel"]),
        "reason_vi": _text(row["reason_vi"]),
        "option_rank": rank,
        "vpbank_option": _option(option) if option is not None else None,
    }


def recommendations(merchant, channels):
    # Không dùng mẫu khi REC-01 trả danh sách rỗng hoặc gặp lỗi.
    try:
        if hasattr(api, "channel_recommendations"):
            rows = api.channel_recommendations(merchant)
            state = "live"
        else:
            examples = json.loads(FIXTURE.read_text(encoding="utf-8"))
            rows = [r for r in examples if r["for_channel"] in channels]
            state = "sample"
        if not isinstance(rows, list):
            raise TypeError("Cần một danh sách đề xuất")
        cards = [_card(row, merchant) for row in rows]
        return {"state": state, "items": sorted(cards, key=lambda c: c["option_rank"])}
    except Exception as exc:
        # Không đưa chi tiết giao dịch hay thông báo lỗi nội bộ ra giao diện.
        logging.getLogger(__name__).warning("Không tải được đề xuất (%s)", type(exc).__name__)
        return {"state": "error", "items": []}
