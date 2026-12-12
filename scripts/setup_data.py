"""Chuẩn bị dữ liệu (DEV-02): giải nén ZIP chính thức, kiểm md5 + số dòng, nạp SQLite làm việc.

Cách dùng (qua Makefile):

    make setup ZIP="<đường dẫn ZIP chính thức>"   # giải nén vào data/raw/ rồi kiểm
    make setup                                    # chỉ kiểm lại data/raw/ đã giải nén

Các bước:
1. Giải nén ZIP vào ``data/raw/`` (chặn đường dẫn thoát ra ngoài thư mục).
2. Kiểm 18 file CSV (14 trong ``data/``, 4 trong ``reference/``) theo ``_manifest.json``:
   md5 và số dòng (không tính header). Lệch → dừng, in tên file + kỳ vọng/thực tế.
3. Kiểm ``revenue_assurance.sqlite`` đủ bảng, số dòng khớp manifest.
4. Copy SQLite sang ``data/work/`` và mở lại ở chế độ chỉ đọc để kiểm bản copy.

Script chỉ đọc/ghi trong ``data/`` (ngoài file ZIP được chỉ định). Dữ liệu không bao giờ vào git.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DATASET_DIRNAME = "ai-merchant-revenue-assurance"
DB_NAME = "revenue_assurance.sqlite"
MANIFEST_REL = Path("data") / "_manifest.json"
EXPECTED_FILES = {"data": 14, "reference": 4}


class SetupError(RuntimeError):
    """Dữ liệu không khớp manifest hoặc thiếu file: dừng với thông báo rõ."""


@dataclass(frozen=True)
class FileCheck:
    rel: str
    expected_md5: str
    actual_md5: str | None
    expected_rows: int
    actual_rows: int | None

    @property
    def ok(self) -> bool:
        return self.actual_md5 == self.expected_md5 and self.actual_rows == self.expected_rows

    def problem(self) -> str:
        if self.actual_md5 is None:
            return f"{self.rel}: THIẾU FILE"
        parts = []
        if self.actual_md5 != self.expected_md5:
            parts.append(f"md5 kỳ vọng {self.expected_md5}, thực tế {self.actual_md5}")
        if self.actual_rows != self.expected_rows:
            parts.append(f"số dòng kỳ vọng {self.expected_rows}, thực tế {self.actual_rows}")
        return f"{self.rel}: " + "; ".join(parts)


def safe_extract(zip_path: Path, dest: Path) -> list[Path]:
    """Giải nén ZIP vào ``dest``; từ chối mục có đường dẫn tuyệt đối hoặc ``..``."""
    if not zip_path.is_file():
        raise SetupError(f"Không thấy file ZIP: {zip_path}")
    if not zipfile.is_zipfile(zip_path):
        raise SetupError(f"Không phải file ZIP hợp lệ: {zip_path}")
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            name = PurePosixPath(info.filename.replace("\\", "/"))
            if name.is_absolute() or ".." in name.parts:
                raise SetupError(f"ZIP có đường dẫn không an toàn: {info.filename}")
            is_symlink = (info.external_attr >> 16) & 0o170000 == 0o120000
            if is_symlink:
                raise SetupError(f"ZIP có symlink, không giải nén: {info.filename}")
            target = (dest / Path(*name.parts)).resolve()
            if target != dest and dest not in target.parents:
                raise SetupError(f"ZIP có đường dẫn thoát khỏi {dest}: {info.filename}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
            written.append(target)
    return written


def find_dataset_root(raw_dir: Path) -> Path:
    """Thư mục gốc của gói dữ liệu (chứa ``data/_manifest.json``)."""
    preferred = raw_dir / DATASET_DIRNAME
    if (preferred / MANIFEST_REL).is_file():
        return preferred
    if (raw_dir / MANIFEST_REL).is_file():
        return raw_dir
    found = sorted(p.parent.parent for p in raw_dir.glob(f"*/{MANIFEST_REL.as_posix()}"))
    if len(found) == 1:
        return found[0]
    if len(found) > 1:
        raise SetupError(f"Có nhiều bộ dữ liệu trong {raw_dir}: {', '.join(map(str, found))}")
    raise SetupError(
        f"Chưa có dữ liệu trong {raw_dir}. Chạy: make setup ZIP=\"<đường dẫn ZIP chính thức>\""
    )


def load_manifest(dataset_root: Path) -> dict:
    path = dataset_root / MANIFEST_REL
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SetupError(f"Không đọc được {path}: {exc}") from exc
    if not isinstance(manifest.get("files"), dict) or not manifest["files"]:
        raise SetupError(f"{path}: thiếu mục 'files'")
    return manifest


def md5_of(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def count_csv_rows(path: Path) -> int:
    """Số bản ghi CSV, không tính header (đếm bằng csv, không đếm dòng thô)."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        total = sum(1 for _ in csv.reader(stream))
    return max(total - 1, 0)


def check_files(
    dataset_root: Path, manifest: dict, expected_counts: dict[str, int] | None = EXPECTED_FILES
) -> list[FileCheck]:
    files: dict = manifest["files"]
    if expected_counts is not None:
        by_folder: dict[str, int] = {}
        for rel in files:
            folder = PurePosixPath(rel).parts[0]
            by_folder[folder] = by_folder.get(folder, 0) + 1
        if by_folder != expected_counts:
            raise SetupError(
                f"Manifest có {by_folder}, kỳ vọng {expected_counts}"
                " (14 file data/ + 4 file reference/)"
            )
    results = []
    for rel, meta in sorted(files.items()):
        path = dataset_root / PurePosixPath(rel)
        if not path.is_file():
            results.append(FileCheck(rel, meta["md5"], None, int(meta["rows"]), None))
            continue
        results.append(
            FileCheck(rel, meta["md5"], md5_of(path), int(meta["rows"]), count_csv_rows(path))
        )
    return results


def table_name(rel: str) -> str:
    return PurePosixPath(rel).stem


def sqlite_row_counts(db_path: Path, tables: list[str]) -> dict[str, int | None]:
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        present = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        return {
            t: (conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] if t in present else None)
            for t in tables
        }


def check_sqlite(db_path: Path, manifest: dict) -> list[str]:
    if not db_path.is_file():
        return [f"{db_path.name}: THIẾU FILE"]
    expected = {table_name(rel): int(meta["rows"]) for rel, meta in manifest["files"].items()}
    actual = sqlite_row_counts(db_path, sorted(expected))
    problems = []
    for table, rows in sorted(expected.items()):
        if actual[table] is None:
            problems.append(f"{db_path.name}: thiếu bảng {table}")
        elif actual[table] != rows:
            problems.append(
                f"{db_path.name}: bảng {table} số dòng kỳ vọng {rows}, thực tế {actual[table]}"
            )
    return problems


def install_work_db(source: Path, work_dir: Path) -> Path:
    """Copy SQLite sang ``work_dir`` (ghi file tạm rồi thay, không để file dở)."""
    work_dir.mkdir(parents=True, exist_ok=True)
    target = work_dir / DB_NAME
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-", suffix=".sqlite", dir=work_dir)
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        shutil.copyfile(source, tmp)
        if md5_of(tmp) != md5_of(source):
            raise SetupError("Bản copy SQLite không khớp md5 với bản gốc")
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


def run(
    zip_path: Path | None,
    raw_dir: Path,
    work_dir: Path,
    expected_counts: dict[str, int] | None = EXPECTED_FILES,
    echo: Callable[[str], None] = print,
) -> Path:
    if zip_path is not None:
        written = safe_extract(zip_path, raw_dir)
        echo(f"Đã giải nén {len(written)} file vào {raw_dir}")
    dataset_root = find_dataset_root(raw_dir)
    manifest = load_manifest(dataset_root)

    checks = check_files(dataset_root, manifest, expected_counts)
    bad = [c for c in checks if not c.ok]
    if bad:
        raise SetupError(
            "Dữ liệu không khớp _manifest.json:\n  - " + "\n  - ".join(c.problem() for c in bad)
        )
    echo(f"{len(checks)}/{len(checks)} file khớp md5 + số dòng")

    source_db = dataset_root / "data" / DB_NAME
    problems = check_sqlite(source_db, manifest)
    if problems:
        raise SetupError("SQLite không khớp _manifest.json:\n  - " + "\n  - ".join(problems))

    target = install_work_db(source_db, work_dir)
    problems = check_sqlite(target, manifest)  # mở lại bản copy ở chế độ chỉ đọc
    if problems:
        raise SetupError("Bản SQLite làm việc lỗi:\n  - " + "\n  - ".join(problems))
    echo(
        f"SQLite: {len(manifest['files'])}/{len(manifest['files'])} bảng khớp số dòng → "
        f"{target} (engine mở chỉ đọc)"
    )
    return target


def default_work_dir() -> Path:
    """``data/work`` hoặc ``MRA_DATA_DIR`` (đọc cả .env) — cùng chỗ engine sẽ đọc."""
    try:
        from mra import config  # gói đã cài bằng `make install`
    except ImportError:
        env = os.environ.get("MRA_DATA_DIR")
        if not env:
            return ROOT / "data" / "work"
        path = Path(env)
        return path if path.is_absolute() else ROOT / path
    return config.WORK_DIR


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--zip", type=Path, help="đường dẫn ZIP chính thức của BTC")
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--work-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        run(args.zip, args.raw_dir, args.work_dir or default_work_dir())
    except SetupError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
