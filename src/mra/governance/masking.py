"""Che dữ liệu cá nhân (PII) trước khi dữ liệu rời engine (AI-02).

Dùng ở mọi chỗ dữ liệu có thể lộ ra ngoài: gói bằng chứng gửi model, log, ``ai_cache/``, bảng
``ai_results``, giao diện và video [ĐỀ tr.4 §6.4, tr.11]; docs/AI_DESIGN.md §8.

Quy tắc:

- ``customer_name``, ``payer_name`` → token ổn định ``KH-XXXX``. Cùng tên (không phân biệt hoa
  thường, dấu, khoảng trắng) → cùng token trong một merchant. Khác merchant → token khác, nên
  không nối được một người mua giữa các shop.
- ``counterparty`` của sao kê:
  - tên tổ chức trong dữ liệu chủ (ngân hàng, nhà cung cấp, sàn, hãng vận chuyển, tên của chính
    các merchant) giữ nguyên;
  - nhãn chung giữ nguyên: cùng một giá trị xuất hiện ở ≥ 3 merchant và không phải tên người đã
    biết (ví dụ nhãn của khoản chuyển khoản không ghi tên người chuyển);
  - tên người đã biết → token; giá trị lạ còn lại cũng → token (mặc định che).
- Tên người đã biết nằm trong cột văn bản tự do (``description``, ``note``, ``memo``…) → token.
  Nhiều dòng sao kê ghi tên người chuyển ngay trong ``description`` (dạng ``<TÊN> CK``), nên chỉ
  che ``counterparty`` là chưa đủ.
- ``account_no``, ``bank_account_no`` → ``****1234`` (giữ 4 số cuối).
- Số điện thoại đã che sẵn trong dữ liệu (``097***866``) giữ nguyên; số đầy đủ → ``097***866``.

Token là bí danh để người duyệt và AI thấy "cùng một người", không phải mã hóa. Module chỉ đổi
cách hiển thị, không ra quyết định nghiệp vụ nào từ tên hay văn bản tự do (03 §3.2 quy ước 4).

Với dữ liệu thật, luôn tạo bộ che từ dữ liệu chủ::

    m = masker_for(ds, merchant_id)
    m.record(row)       # một dòng (dict)
    m.df(frame)         # cả bảng
    m.leaks(pack)       # {} là sạch; nếu không: {"name": 2, ...} (chỉ đếm, không in giá trị)
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import pandas as pd

from mra import config
from mra.types import ScopeError

if TYPE_CHECKING:
    from mra.loader import Dataset

__all__ = [
    "ACCOUNT_COLUMNS",
    "COUNTERPARTY_COLUMNS",
    "FREE_TEXT_COLUMNS",
    "NAME_COLUMNS",
    "TOKEN_PATTERN",
    "Directory",
    "Masker",
    "directory_for",
    "find_leaks",
    "fold",
    "mask_account",
    "mask_df",
    "mask_email",
    "mask_name",
    "mask_phone",
    "mask_record",
    "masker_for",
]

TOKEN_PREFIX = "KH-"
TOKEN_LENGTH = 4
# Crockford base32 (bỏ I, L, O, U cho dễ đọc): 32^4 ≈ 1 triệu giá trị, ít trùng hơn 4 ký tự hex.
_TOKEN_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
# Đổi chuỗi này là đổi mọi token, kéo theo đổi gói bằng chứng và khóa cache AI.
_TOKEN_NAMESPACE = "mra-pii-v1"
TOKEN_PATTERN = re.compile(r"KH-[0-9A-HJKMNP-TV-Z]{4}")

NAME_COLUMNS = frozenset({"customer_name", "payer_name"})
COUNTERPARTY_COLUMNS = frozenset({"counterparty"})
ACCOUNT_COLUMNS = frozenset({"account_no", "bank_account_no"})
FREE_TEXT_COLUMNS = frozenset(
    {
        "description",
        "note",
        "notes",
        "memo",
        "latest_note",
        "reason_text",
        "symptom",
        "failure_reason",
        "rule_vi",
    }
)
# Một giá trị counterparty có mặt ở từ chừng này merchant trở lên là nhãn chung, không phải tên
# của một người mua (khi nó không trùng tên người đã biết).
GENERIC_LABEL_MIN_MERCHANTS = 3

# Nguồn tên tổ chức trong dữ liệu chủ (giữ nguyên khi gặp trong counterparty).
_ORG_SOURCES: dict[str, tuple[str, ...]] = {
    "merchants": ("bank_name", "legal_name", "trade_name", "bank_account_name"),
    "bank_accounts": ("bank_name", "account_name"),
    "bank_statement": ("bank_name",),
    "merchant_provider_contracts": ("provider_code",),
    "sla_policies": ("provider_code",),
    "payments": ("provider_code",),
    "settlements": ("provider_code",),
    "settlement_lines": ("provider_code",),
    "cod_shipments": ("carrier",),
}
# Nguồn tên người đã biết.
_PEOPLE_SOURCES: tuple[tuple[str, str], ...] = (
    ("sales_orders", "customer_name"),
    ("payments", "payer_name"),
)
# Nguồn số tài khoản đầy đủ (chỉ để dò rò rỉ).
_ACCOUNT_SOURCES: tuple[tuple[str, str], ...] = (
    ("bank_accounts", "account_no"),
    ("merchants", "bank_account_no"),
    ("bank_statement", "account_no"),
    ("settlements", "bank_account_no"),
)
# Số di động Việt Nam 10 chữ số chưa che.
_PHONE = re.compile(r"(?<![\d*])0[35789]\d{8}(?![\d*])")
# Email và dãy từ 9 chữ số (điện thoại, tài khoản) người dùng gõ trong ghi chú.
# shortcut: số tiền từ 100.000.000 viết trong ghi chú cũng bị ẩn, tách riêng khi cần giữ.
# Không bắt đầu từ phần số của mã nguồn: "ORD-00373 931.000 đ" phải còn nguyên trong audit.
_CONTACT = re.compile(r"\S+@\S+|(?<!\w)(?<![A-Z]{3}-)\+?\d(?:[ .-]?\d){8,}(?!\w)")


# ---------------------------------------------------------------------------
# Chuẩn hóa tên
# ---------------------------------------------------------------------------
def _fold_char(ch: str) -> str:
    """Một ký tự → đúng một ký tự: bỏ dấu, chữ hoa (giữ độ dài để ánh xạ vị trí)."""
    if ch in "đĐ":
        return "D"
    base = unicodedata.normalize("NFD", ch)[0]
    upper = base.upper()
    return upper if len(upper) == 1 else base


def _fold_same_length(text: str) -> str:
    """Bản bỏ dấu, chữ hoa của ``text`` (đã NFC), cùng độ dài, để tìm tên rồi thay đúng vị trí."""
    return "".join(_fold_char(ch) for ch in text)


def fold(value: Any) -> str:
    """Khóa so tên: bỏ dấu, chữ hoa, gộp khoảng trắng ("Nguyễn  Văn An" → "NGUYEN VAN AN")."""
    if _missing(value):
        return ""
    text = unicodedata.normalize("NFC", str(value))
    return " ".join(_fold_same_length(text).split())


def _missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):  # list, dict…: không phải giá trị thiếu
        return False


def _digits(value: Any) -> str:
    return "" if _missing(value) else re.sub(r"\D", "", str(value))


def _names_regex(names: Iterable[str]) -> re.Pattern[str] | None:
    """Regex tìm tên (đã fold) trong văn bản đã fold. Tên dài trước; chỉ tên ≥ 2 chữ.

    Tên một chữ vẫn bị che ở cột tên, nhưng không dò trong văn bản tự do để tránh che nhầm từ
    thường.
    """
    keys = sorted({n for n in names if len(n.split()) >= 2}, key=lambda s: (-len(s), s))
    if not keys:
        return None
    alternatives = "|".join(r"\s+".join(re.escape(word) for word in key.split()) for key in keys)
    return re.compile(rf"(?<![0-9A-Z])(?:{alternatives})(?![0-9A-Z])")


# ---------------------------------------------------------------------------
# Che từng loại giá trị
# ---------------------------------------------------------------------------
def mask_name(name: Any, merchant_id: str) -> Any:
    """Tên người → ``KH-XXXX`` ổn định theo (merchant, tên đã fold). Giá trị thiếu giữ nguyên."""
    key = fold(name)
    if not key:
        return name
    if not merchant_id:
        raise ValueError("Cần merchant_id để tạo token (token khác nhau giữa các merchant)")
    digest = hashlib.sha256(f"{_TOKEN_NAMESPACE}|{merchant_id}|{key}".encode()).digest()
    number = int.from_bytes(digest[:4], "big") >> (32 - 5 * TOKEN_LENGTH)
    chars = [
        _TOKEN_ALPHABET[(number >> (5 * i)) & 31] for i in reversed(range(TOKEN_LENGTH))
    ]
    return TOKEN_PREFIX + "".join(chars)


def mask_account(value: Any) -> Any:
    """Số tài khoản → ``****1234`` (giữ 4 số cuối). Giá trị thiếu giữ nguyên."""
    if _missing(value):
        return value
    digits = _digits(value)
    return "****" + digits[-4:] if len(digits) >= 8 else "****"


def mask_phone(value: Any) -> Any:
    """Số điện thoại đầy đủ → ``097***866``. Số đã che sẵn (có ``*``) giữ nguyên."""
    if _missing(value) or "*" in str(value):
        return value
    digits = _digits(value)
    return f"{digits[:3]}***{digits[-3:]}" if len(digits) >= 7 else "***"


def mask_email(value: Any) -> Any:
    """Email → ký tự đầu + ``***@tên-miền``."""
    if _missing(value):
        return value
    local, sep, domain = str(value).partition("@")
    return f"{local[:1]}***@{domain}" if sep else "***"


# ---------------------------------------------------------------------------
# Danh bạ (dữ liệu chủ + tên người đã biết)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Directory:
    """Danh bạ dùng để che. Mọi tên đã chuẩn hóa bằng ``fold``.

    - ``orgs``: tên tổ chức, giữ nguyên trong ``counterparty``.
    - ``labels``: nhãn chung (không phải tên người), giữ nguyên trong ``counterparty``.
    - ``people``: tên người đã biết (người mua, người trả tiền): luôn che, kể cả trong văn bản
      tự do.
    - ``accounts``: số tài khoản đầy đủ, chỉ để dò rò rỉ.
    - ``public_numbers``: số công khai 10 chữ số (mã số thuế merchant) để không nhầm là số điện
      thoại khi dò rò rỉ.
    """

    orgs: frozenset[str] = frozenset()
    labels: frozenset[str] = frozenset()
    people: frozenset[str] = frozenset()
    accounts: frozenset[str] = frozenset()
    public_numbers: frozenset[str] = frozenset()

    @classmethod
    def minimal(cls) -> Directory:
        """Danh bạ khi không có dữ liệu: chỉ tên nhà cung cấp trong ``config.PROVIDER_NAMES``.

        Counterparty khác sẽ bị che (mặc định che). Với dữ liệu thật dùng ``directory_for(ds)``.
        """
        names = {fold(v) for pair in config.PROVIDER_NAMES.items() for v in pair}
        return cls(orgs=frozenset(names - {""}))


def directory_for(ds: Dataset) -> Directory:
    """Danh bạ dựng từ dữ liệu chủ và tên người trong ``ds`` (tính một lần cho mỗi Dataset).

    Không phụ thuộc thứ tự dòng: chỉ dùng tập hợp và số merchant phân biệt.
    """

    def column(table: str, col: str) -> list[Any]:
        return [row.get(col) for row in ds.records(table)] if len(ds.table(table)) else []

    def build() -> Directory:
        orgs = set(Directory.minimal().orgs)
        for table, columns in _ORG_SOURCES.items():
            for col in columns:
                orgs |= {fold(v) for v in column(table, col)}
        people = set()
        for table, col in _PEOPLE_SOURCES:
            people |= {fold(v) for v in column(table, col)}
        people.discard("")
        orgs.discard("")
        merchants_by_value: dict[str, set[str]] = defaultdict(set)
        if len(ds.table("bank_statement")):
            for line in ds.records("bank_statement"):
                value = fold(line.get("counterparty"))
                if value and value not in orgs and value not in people:
                    merchants_by_value[value].add(str(line.get("merchant_id")))
        labels = {
            value
            for value, merchants in merchants_by_value.items()
            if len(merchants) >= GENERIC_LABEL_MIN_MERCHANTS
        }
        accounts = set()
        for table, col in _ACCOUNT_SOURCES:
            accounts |= {_digits(v) for v in column(table, col)}
        accounts = {a for a in accounts if len(a) >= 8}
        public_numbers = {_digits(v) for v in column("merchants", "mst")} - {""}
        return Directory(
            orgs=frozenset(orgs),
            labels=frozenset(labels),
            people=frozenset(people),
            accounts=frozenset(accounts),
            public_numbers=frozenset(public_numbers),
        )

    return ds.cached("masking.directory", build)


# ---------------------------------------------------------------------------
# Bộ che cho một merchant
# ---------------------------------------------------------------------------
class Masker:
    """Che dữ liệu của MỘT merchant (token phụ thuộc merchant).

    ``record`` của merchant khác → ``ScopeError`` (lớp chặn thứ hai cho cô lập merchant).
    """

    def __init__(self, merchant_id: str, directory: Directory | None = None) -> None:
        if _missing(merchant_id):
            raise ValueError("Cần merchant_id để tạo token (token khác nhau giữa các merchant)")
        self.merchant_id = str(merchant_id)
        self.directory = directory or Directory.minimal()
        self._people_regex = _names_regex(self.directory.people)

    def token(self, name: Any) -> Any:
        """Tên người → ``KH-XXXX`` của merchant này."""
        return mask_name(name, self.merchant_id)

    def counterparty(self, value: Any) -> Any:
        """Tên người → token; tổ chức và nhãn chung giữ nguyên; giá trị lạ → token."""
        key = fold(value)
        if not key:
            return value
        if key in self.directory.people:
            return self.token(value)
        if key in self.directory.orgs or key in self.directory.labels:
            return value
        return self.token(value)

    def text(self, value: Any, extra_names: Iterable[Any] = ()) -> Any:
        """Thay mọi tên người đã biết (và ``extra_names``) trong văn bản tự do bằng token.

        Không có tên nào → trả lại đúng chuỗi cũ.
        """
        if not isinstance(value, str) or not value:
            return value
        extra = {fold(n) for n in extra_names} - {""}
        regex = (
            _names_regex(self.directory.people | extra)
            if extra - self.directory.people
            else self._people_regex
        )
        if regex is None:
            return value
        nfc = unicodedata.normalize("NFC", value)
        folded = _fold_same_length(nfc)
        parts: list[str] = []
        last = 0
        for match in regex.finditer(folded):
            parts.append(nfc[last : match.start()])
            parts.append(self.token(match.group()))
            last = match.end()
        if not parts:
            return value
        parts.append(nfc[last:])
        return "".join(parts)

    def comment(self, value: str) -> str:
        """Ghi chú do người dùng gõ: tên người mua → token; email, số điện thoại → ``[đã ẩn]``."""
        return _CONTACT.sub("[đã ẩn]", self.text(value))

    def record(self, record: Mapping[str, Any]) -> dict[str, Any]:
        """Bản sao đã che của một dòng (dict). Không sửa ``record``."""
        owner = record.get("merchant_id")
        if not _missing(owner) and str(owner) != self.merchant_id:
            raise ScopeError(
                f"Bản ghi của merchant khác, không che bằng bộ che của {self.merchant_id}"
            )
        out = dict(record)
        names_here = [record[c] for c in NAME_COLUMNS if c in record and not _missing(record[c])]
        for col in COUNTERPARTY_COLUMNS & record.keys():
            value = record[col]
            masked = self.counterparty(value)
            out[col] = masked
            if masked != value:  # counterparty là tên người: cũng che trong description
                names_here.append(value)
        for col, value in record.items():
            if _missing(value) or col in COUNTERPARTY_COLUMNS:
                continue
            if col in NAME_COLUMNS:
                out[col] = self.token(value)
            elif col in ACCOUNT_COLUMNS:
                out[col] = mask_account(value)
            elif "phone" in col:
                out[col] = mask_phone(value)
            elif "email" in col:
                out[col] = mask_email(value)
            elif col in FREE_TEXT_COLUMNS:
                out[col] = self.text(value, extra_names=names_here)
        return out

    def df(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Bản sao đã che của một bảng thuộc merchant này."""
        return mask_df(frame, merchant_id=self.merchant_id, directory=self.directory)

    def leaks(self, obj: Any) -> dict[str, int]:
        """Đếm PII còn sót trong ``obj`` (xem ``find_leaks``)."""
        return find_leaks(obj, self.directory)


def masker_for(ds: Dataset, merchant_id: str) -> Masker:
    """Bộ che của ``merchant_id`` với danh bạ dựng từ ``ds``."""
    return Masker(merchant_id, directory_for(ds))


# ---------------------------------------------------------------------------
# Hàm tiện dụng theo brief AI-02
# ---------------------------------------------------------------------------
def _is_pii_column(col: str) -> bool:
    return (
        col in NAME_COLUMNS
        or col in COUNTERPARTY_COLUMNS
        or col in ACCOUNT_COLUMNS
        or col in FREE_TEXT_COLUMNS
        or "phone" in col
        or "email" in col
    )


def mask_record(
    record: Mapping[str, Any],
    *,
    merchant_id: str | None = None,
    directory: Directory | None = None,
) -> dict[str, Any]:
    """Bản sao đã che của một dòng. Merchant lấy từ ``merchant_id`` hoặc cột ``merchant_id``."""
    merchant = merchant_id if merchant_id is not None else record.get("merchant_id")
    if _missing(merchant):
        raise ValueError("Cần merchant_id (tham số hoặc cột merchant_id) để che")
    return Masker(str(merchant), directory).record(record)


def mask_df(
    frame: pd.DataFrame,
    *,
    merchant_id: str | None = None,
    directory: Directory | None = None,
) -> pd.DataFrame:
    """Bản sao đã che của một bảng; mỗi dòng che theo merchant của dòng đó.

    Cột không chứa PII giữ nguyên (kể cả kiểu dữ liệu). Có ``merchant_id`` mà bảng có dòng của
    merchant khác → ``ScopeError``.
    """
    out = frame.copy()
    targets = [c for c in frame.columns if _is_pii_column(str(c))]
    if frame.empty or not targets:
        return out
    if "merchant_id" in frame.columns:
        merchants = frame["merchant_id"].astype(object).tolist()
        if merchant_id is not None and any(str(m) != str(merchant_id) for m in merchants):
            raise ScopeError(f"Bảng có dòng không thuộc {merchant_id}")
    elif merchant_id is not None:
        merchants = [merchant_id] * len(frame)
    else:
        raise ValueError("Cần merchant_id (tham số hoặc cột merchant_id) để che")
    maskers: dict[str, Masker] = {}
    rows = frame[targets].to_dict("records")
    masked = []
    for merchant, row in zip(merchants, rows, strict=True):
        key = str(merchant)
        if key not in maskers:
            maskers[key] = Masker(key, directory)
        masked.append(maskers[key].record(row))
    for col in targets:
        values = pd.Series([row[col] for row in masked], index=frame.index, dtype=object)
        try:  # giữ kiểu cột gốc (object hoặc string) khi được
            out[col] = values.astype(frame[col].dtype)
        except (TypeError, ValueError):
            out[col] = values
    return out


def find_leaks(
    obj: Any,
    directory: Directory | None = None,
    *,
    names: Iterable[Any] = (),
    accounts: Iterable[Any] = (),
) -> dict[str, int]:
    """Đếm PII còn sót trong ``obj`` (chuỗi, hoặc dữ liệu dạng JSON): ``{}`` là sạch.

    Đếm theo loại (``name``, ``account_no``, ``phone``), không trả giá trị để log không làm lộ
    thêm. Tên so theo dạng đã fold (bắt cả bản viết hoa không dấu). Dùng trong test và guardrail
    G5 (AI-03).
    """
    text = (
        obj
        if isinstance(obj, str)
        else json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)
    )
    text = unicodedata.normalize("NFC", text)
    counts: Counter[str] = Counter()
    people = set(directory.people) if directory else set()
    people |= {fold(n) for n in names}
    people.discard("")
    regex = _names_regex(people)
    if regex is not None:
        counts["name"] += sum(1 for _ in regex.finditer(_fold_same_length(text)))
    known_accounts = set(directory.accounts) if directory else set()
    known_accounts |= {_digits(a) for a in accounts}
    known_accounts = {a for a in known_accounts if a}
    if known_accounts:
        pattern = "|".join(re.escape(a) for a in sorted(known_accounts, key=len, reverse=True))
        counts["account_no"] += len(re.findall(rf"(?<!\d)(?:{pattern})(?!\d)", text))
    public = (directory.public_numbers if directory else frozenset()) | known_accounts
    counts["phone"] += sum(1 for m in _PHONE.finditer(text) if m.group() not in public)
    return {kind: n for kind, n in sorted(counts.items()) if n}
