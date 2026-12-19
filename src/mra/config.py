"""Tham số nghiệp vụ và đường dẫn của engine.

Mọi tham số nghiệp vụ nằm ở đây (03 §2) và phải khớp docs/METHOD.md và BRD §5.
Không viết cứng các giá trị này rải rác trong code.
"""

from __future__ import annotations

import os
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

try:  # .env là tùy chọn (AI_MODE, MRA_DATA_DIR, ANTHROPIC_API_KEY). Không commit .env.
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - python-dotenv là dependency, chỉ phòng khi thiếu
    load_dotenv = None

# ---------------------------------------------------------------------------
# Đường dẫn
# ---------------------------------------------------------------------------
ROOT = Path(os.environ.get("MRA_ROOT", Path(__file__).resolve().parents[2]))

if load_dotenv is not None:
    # override=False: biến môi trường đã đặt (vd. AI_MODE=off của pytest) luôn thắng .env
    load_dotenv(ROOT / ".env", override=False)


def _path_from_env(name: str, default: Path) -> Path:
    value = os.environ.get(name)
    if not value:
        return default
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"  # bị ignore: giải nén ZIP chính thức vào đây
DATASET_DIRNAME = "ai-merchant-revenue-assurance"
DATASET_DIR = RAW_DIR / DATASET_DIRNAME
WORK_DIR = _path_from_env("MRA_DATA_DIR", DATA_DIR / "work")  # bị ignore
DB_NAME = "revenue_assurance.sqlite"
DB_PATH = WORK_DIR / DB_NAME  # dữ liệu gốc, CHỈ ĐỌC
RESULTS_DB_PATH = WORK_DIR / "results.sqlite"  # kết quả + trạng thái app
REPORTS_DIR = ROOT / "reports"
CONFIG_DIR = ROOT / "config"
AI_CACHE_DIR = ROOT / "ai_cache"

# ---------------------------------------------------------------------------
# Ngày chốt và lịch [ĐỀ tr.8, Phụ lục A]
# ---------------------------------------------------------------------------
TZ = "Asia/Ho_Chi_Minh"
# Việt Nam không có giờ mùa hè nên múi giờ cố định +07:00 là chính xác,
# và không cần gói tzdata trên Windows.
TZINFO = timezone(timedelta(hours=7), "ICT")
AS_OF = date(2026, 12, 2)  # hết ngày 02/12/2026 (23:59:59 giờ Việt Nam)
AS_OF_END = datetime.combine(AS_OF, time(23, 59, 59), tzinfo=TZINFO)
HOLIDAYS = frozenset({date(2026, 9, 2)})  # lịch sandbox: T2–T6, trừ 02/09/2026

# ---------------------------------------------------------------------------
# Payout, ân hạn, khớp tiền
# ---------------------------------------------------------------------------
GRACE_BUSINESS_DAYS = 1  # reference/sla_policies.csv: grace_business_days luôn = 1
COD_SLA_BUSINESS_DAYS = 7  # Phụ lục A: COD tính từ giờ đặt đơn, SLA 7 ngày làm việc
SUCCESS_STATUSES = frozenset({"success", "collected_by_carrier"})  # thu thành công (03 §4)
TRANSFER_MATCH_WINDOW_BD = 3  # [ĐX] báo có từ ngày đặt đơn đến +3 ngày làm việc
# [GIẢ ĐỊNH GĐ-8] Số ngày lịch để chuẩn bị hồ sơ phản hồi chargeback, tính từ ngày bị ghi nợ.
# Chọn mức thận trọng; chờ Minh xác minh nguồn quy định của tổ chức thẻ.
CHARGEBACK_RESPONSE_DAYS = 7
# [DATA] Ghi nợ tranh chấp = số tiền giao dịch thẻ + 100.000 (SAMPLE-16: 50.000 + 100.000;
# 15 dòng ghi nợ không e2e trong bộ dữ liệu đều khớp đúng 1 payment thẻ theo quy tắc này).
CHARGEBACK_FEE_VND = 100_000
# [Giả định] EXT-04: còn ≤ 3 ngày lịch đến hạn khiếu nại thì cảnh báo "sắp hết hạn". Gom hóa đơn,
# bằng chứng giao hàng, log giao dịch mất vài ngày; 3 ngày ≈ nửa cửa sổ giả định 7 ngày ở trên.
CHARGEBACK_WARN_DAYS = 3

# ---------------------------------------------------------------------------
# Theo dõi sau duyệt (EXT-04, bước 7 Phụ lục C)
# ---------------------------------------------------------------------------
# [Giả định] Số ngày làm việc từ ngày chốt đến ngày kiểm lại ca đã duyệt xong, dùng khi engine
# không hẹn ngày (next_check_date trống). Đòi tiền / thu thêm / hoàn tiền: bên kia phải xử lý rồi
# chuyển tiền, lấy mức SLA dài nhất của Phụ lục A (COD 7 ngày làm việc). Điều chỉnh sổ, kiểm tra,
# chờ: việc nội bộ, kiểm lại ngày làm việc kế tiếp (cùng nhịp ân hạn 1 ngày làm việc).
FOLLOW_UP_BUSINESS_DAYS: dict[str, int] = {
    "claim": 7,
    "collect": 7,
    "refund": 7,
    "book_correction": 1,
    "investigate": 1,
    "wait": 1,
}

# ---------------------------------------------------------------------------
# Duyệt [ĐỀ tr.4 §6.4]
# ---------------------------------------------------------------------------
APPROVAL_THRESHOLD_VND = 1_000_000  # > ngưỡng (lớn hơn hẳn) hoặc đổi sổ → 2 người duyệt

# ---------------------------------------------------------------------------
# 22 mã nguyên nhân (reference/root_causes.csv)
# ---------------------------------------------------------------------------
# Thứ tự cố định của bảng 03 §5.2, dùng để phá hòa khi chọn mã chính (03 §5.3).
CODE_PRECEDENCE: tuple[str, ...] = (
    "DUPLICATE_CAPTURE",
    "CANCEL_NOT_REFUNDED",
    "CHARGEBACK",
    "COD_NOT_REMITTED",
    "SETTLEMENT_LATE",
    "FALSE_PAYMENT_SUCCESS",
    "PROVIDER_HOLD",
    "FEE_OVERCHARGE",
    "SHIPPING_OMITTED",
    "PAYOUT_NETTING",
    "PARTIAL_PAYMENT",
    "CASH_DRAWER_SHORT",
    "TRANSFER_UNMATCHED",
    "ORDER_MAPPING_ERROR",
    "FEE_NOT_ACCRUED",
    "STALE_FEE_SCHEDULE",
    "COMMISSION_NOT_ACCRUED",
    "WITHHOLDING_NOT_ACCRUED",
    "PLATFORM_SUBSIDY_MISSING",
    "REFUND_NOT_SYNCED",
    "IN_TRANSIT",
    "NONE",
)

# Nhóm ưu tiên lấy thẳng từ cột loss_stage của root_causes.csv (03 §5.2).
PRIORITY_BY_LOSS_STAGE: dict[str, str] = {
    "excess": "P1",  # tiền của khách
    "realized": "P2",
    "at_risk": "P2",
    "unapplied": "P3",
    "allocation": "P3",
    "accounting": "P4",
    "in_transit": "P5",
    "none": "P6",
}

# Tên hiển thị của nhà cung cấp/hãng (người nhận đề xuất). Mã lấy từ provider_code / carrier.
PROVIDER_NAMES: dict[str, str] = {
    "JNT": "J&T Express",
    "GHN": "Giao Hàng Nhanh (GHN)",
    "GHTK": "Giao Hàng Tiết Kiệm (GHTK)",
    "MOMO": "MoMo",
    "ZALOPAY": "ZaloPay",
    "VNPAY": "VNPAY",
    "ONEPAY": "OnePay",
    "VIETQR": "VietQR",
    "BANK_TRANSFER": "Ngân hàng (chuyển khoản)",
    "SHOPEE": "Shopee",
    "LAZADA": "Lazada",
    "TIKTOK": "TikTok Shop",
    "GRABFOOD": "GrabFood",
    "SHOPEEFOOD": "ShopeeFood",
    "CASH": "Thu ngân tại cửa hàng",
}


def provider_name(code: str | None) -> str:
    return PROVIDER_NAMES.get(code or "", code or "")


# ---------------------------------------------------------------------------
# AI
# ---------------------------------------------------------------------------
AI_MODES = ("live", "cache", "off")


def ai_mode() -> str:
    """Chế độ AI hiện tại: live | cache | off (mặc định cache cho demo và giám khảo)."""
    mode = os.environ.get("AI_MODE", "cache").strip().lower()
    return mode if mode in AI_MODES else "cache"
