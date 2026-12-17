"""DOC-06: SHA256 trong docs/PROMPT_ENGINEERING.md phải khớp file prompt thật."""

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "PROMPT_ENGINEERING.md"
PROMPTS = ROOT / "src" / "mra" / "ai" / "prompts"


def test_prompt_doc_hashes_match_prompt_files():
    row = re.compile(r"\| `src/mra/ai/prompts/([^`]+)` \| `([0-9a-f]{64})` \|")
    rows = dict(row.findall(DOC.read_text("utf-8")))
    files = {p.name: p for p in PROMPTS.iterdir() if p.suffix in (".md", ".json")}
    assert rows.keys() == files.keys(), "Chạy lại make export-prompts"
    for name, path in files.items():
        assert rows[name] == hashlib.sha256(path.read_bytes()).hexdigest(), (
            f"{name} đã đổi: chạy lại make export-prompts"
        )
