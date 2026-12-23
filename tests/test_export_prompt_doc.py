"""DOC-06: SHA256 trong docs/PROMPT_ENGINEERING.md phải khớp file prompt thật."""

import hashlib
import re
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from mra.ai import guardrails, owner_summary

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


def test_both_docs_print_the_guardrail_regexes_in_the_code():
    generated = DOC.read_text("utf-8")
    names = re.findall(r"^(_[A-Z_]+) = ", generated, re.MULTILINE)
    names.remove("_PEOPLE")  # của owner_summary
    assert {"_EXECUTED", "_CLAIM", "_NO_CLAIM", "_CODE", "_APPROVERS"} <= set(names)
    for text in (generated, (DOC.parent / "en" / DOC.name).read_text("utf-8")):
        for name in names:
            assert f"\n{name} = {getattr(guardrails, name).pattern}\n" in text, name


def test_generator_prints_owner_summary_call_and_sample_note():
    spec = spec_from_file_location("export_prompt_doc", ROOT / "tools" / "export_prompt_doc.py")
    tool = module_from_spec(spec)
    spec.loader.exec_module(tool)
    text = tool.render()
    part = text[text.index("## 10. ") :]
    assert f"| `effort` | `{owner_summary.EFFORT}` |" in part
    assert f"| `max_tokens` | {owner_summary.MAX_TOKENS} " in part
    for name in (*owner_summary.OwnerSummary.model_fields, "refund_proposed_vnd"):
        assert name in part
    for code in ("S1", "S2", "S3", "S4", "S5", "S6"):
        assert f"| {code} | " in part
    assert "SAMPLE-02 chỉ để minh họa" in text
