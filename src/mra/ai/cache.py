"""Cache đã qua guardrail, chỉ giữ kết quả và dấu vân tay của đầu vào."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from dataclasses import asdict, dataclass
from importlib.resources import files
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from pydantic import BaseModel

from mra import config
from mra.ai import config as ai
from mra.ai.schemas import InvestigationResult

PROMPT_VERSION = "v1"
SCHEMA_VERSION = "v1"
_CACHE_KEY = re.compile(r"[a-f0-9]{64}")


def canonical_json(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class CacheIdentity:
    model: str
    prompt_version: str
    prompt_sha256: str
    schema_version: str
    schema_sha256: str
    request_sha256: str

    def key(self, evidence: dict[str, Any]) -> str:
        return _hash(canonical_json([asdict(self), evidence]))


@dataclass(frozen=True)
class Prompt:
    system: str
    examples: list[dict[str, Any]]
    identity: CacheIdentity

    def messages(self, evidence: dict[str, Any]) -> list[dict[str, str]]:
        messages = []
        for example in self.examples:
            messages.extend(
                [
                    {"role": "user", "content": canonical_json(example["input"])},
                    {"role": "assistant", "content": canonical_json(example["output"])},
                ]
            )
        messages.append({"role": "user", "content": canonical_json(evidence)})
        return messages


def load_prompt() -> Prompt:
    root = files("mra.ai").joinpath("prompts")
    system = root.joinpath(f"investigator_{PROMPT_VERSION}.md").read_text(encoding="utf-8")
    examples = json.loads(
        root.joinpath(f"examples_{PROMPT_VERSION}.json").read_text(encoding="utf-8")
    )
    return Prompt(
        system,
        examples,
        CacheIdentity(
            model=ai.MODEL,
            prompt_version=PROMPT_VERSION,
            prompt_sha256=_hash(canonical_json([system, examples])),
            schema_version=SCHEMA_VERSION,
            schema_sha256=_hash(canonical_json(InvestigationResult.model_json_schema())),
            request_sha256=_hash(canonical_json(ai.request_options())),
        ),
    )


def _read(
    path: Path, identity: CacheIdentity, model: type[BaseModel] = InvestigationResult
) -> BaseModel:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not _CACHE_KEY.fullmatch(path.stem):
        raise ValueError("tên hoặc định dạng cache không hợp lệ")
    if data.get("key") != path.stem or data.get("identity") != asdict(identity):
        raise ValueError("khóa cache hoặc dấu vân tay model, prompt, schema đã thay đổi")
    if set(data) != {"key", "identity", "result"}:
        raise ValueError("cache có trường ngoài định dạng")
    return model.model_validate(data["result"], strict=True)


def get(
    directory: Path,
    key: str,
    identity: CacheIdentity,
    model: type[BaseModel] = InvestigationResult,
) -> Any:
    if not _CACHE_KEY.fullmatch(key):
        return None
    try:
        return _read(directory / f"{key}.json", identity, model)
    except (OSError, ValueError):
        return None


def save(directory: Path, key: str, identity: CacheIdentity, result: BaseModel) -> None:
    """Ghi kết quả đã kiểm tra bằng cách thay thế file nguyên tử."""
    if not _CACHE_KEY.fullmatch(key):
        raise ValueError("khóa cache không hợp lệ")
    directory.mkdir(parents=True, exist_ok=True)
    payload = {"key": key, "identity": asdict(identity), "result": result.model_dump(mode="json")}
    with NamedTemporaryFile(dir=directory, suffix=".tmp", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write((canonical_json(payload) + "\n").encode("utf-8"))
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(directory / f"{key}.json")
    finally:
        temporary.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", required=True, action="store_true")
    parser.add_argument("--directory", type=Path, default=config.AI_CACHE_DIR)
    args = parser.parse_args(argv)
    identity = load_prompt().identity
    entries = sorted(args.directory.glob("*.json"))
    failures = 0
    for entry in entries:
        try:
            _read(entry, identity)
        except (OSError, ValueError):
            print(f"Cache không hợp lệ: {entry.name}")
            failures += 1
    from mra.ai import owner_summary

    summary = owner_summary.load_prompt().identity
    for entry in sorted((args.directory / owner_summary.CACHE_SUBDIR).glob("*.json")):
        entries.append(entry)
        try:
            _read(entry, summary, owner_summary.OwnerSummary)
        except (OSError, ValueError):
            print(f"Cache không hợp lệ: {owner_summary.CACHE_SUBDIR}/{entry.name}")
            failures += 1
    print(f"Kiểm tra {len(entries)} file cache, lỗi {failures}.")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
