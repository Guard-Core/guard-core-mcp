"""Every version and release status a shipped SKILL.md states is in its generated block.

The block between the registry markers is rendered from ecosystem.py by
scripts/sync_skill_registry.py and must equal that rendering exactly. Outside the
block, no version-like token and no release-status word may appear unless the exact
phrase is allowlisted here with a reason.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

from guard_core_mcp.ecosystem import REGISTRY

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = ROOT / "scripts" / "sync_skill_registry.py"
_SPEC = importlib.util.spec_from_file_location("sync_skill_registry", SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)

MCP_SKILL_PATH = ROOT / "guard_core_mcp/.agents/skills/guard-core-mcp/SKILL.md"
PLUGIN_SKILL_PATH = ROOT / "plugin/skills/guard-core/SKILL.md"
SKILL_PATHS = [MCP_SKILL_PATH, PLUGIN_SKILL_PATH]
SKILL = MCP_SKILL_PATH.read_text(encoding="utf-8")

# Exact phrase -> reason; any other version or status token outside the block fails.
ALLOWED_PHRASES = {
    "`release_status: untagged`": "the registry field value the tools return",
    "untagged packages move fast": "names the registry's status class, no package",
    "`v1=` HMAC": "the signature prefix of the ingestion contract, not a version",
    "deprecated fields": "config fields the validator reports, not a package status",
    "latest published releases": "describes the hosted server, not a package",
}

BLOCK = re.compile(r"<!-- registry:begin -->.*?<!-- registry:end -->", re.DOTALL)
STATUS_WORDS = re.compile(
    r"\b(published|tagged|untagged|released|unreleased|stable|beta|alpha|"
    r"deprecated|yanked|preview)\b",
    re.IGNORECASE,
)
PACKAGES = sorted(
    {
        package
        for entry in REGISTRY.languages.values()
        for package in (
            entry.engine.package,
            entry.agent.package,
            *(adapter.package for adapter in entry.adapters),
            "guard-core-mcp",
        )
    },
    key=len,
    reverse=True,
)
NAME = "(?:" + "|".join(map(re.escape, PACKAGES)) + ")"
GAP = r"[^A-Za-z0-9\n]{0,8}"
VERSION_LIKE = [
    re.compile(r"\bv?\d+\.\d+(?:\.\d+)*"),
    re.compile(rf"{NAME}(?:-|{GAP})v?\d+", re.IGNORECASE),
    re.compile(rf"\bv?\d+{GAP}{NAME}", re.IGNORECASE),
    re.compile(r"\bversions?\s+v?\d+", re.IGNORECASE),
    re.compile(r"\bv\d+\b"),
]


def outside_block(text: str) -> str:
    return BLOCK.sub("", text)


def stray_tokens(text: str, allowed: dict[str, str] | None = None) -> list[str]:
    allowed = ALLOWED_PHRASES if allowed is None else allowed
    rest = outside_block(text)
    for phrase in allowed:
        rest = rest.replace(phrase, " ")
    found = [m.group(0) for pattern in VERSION_LIKE for m in pattern.finditer(rest)]
    return found + [m.group(0) for m in STATUS_WORDS.finditer(rest)]


def block_of(text: str) -> str:
    match = BLOCK.search(text)
    assert match is not None, "the registry markers are missing"
    return match.group(0)


@pytest.mark.parametrize("path", SKILL_PATHS, ids=lambda p: p.parent.name)
def test_the_block_equals_the_rendering_of_the_registry(path: Path) -> None:
    assert block_of(path.read_text(encoding="utf-8")) == script.render_block()


@pytest.mark.parametrize("path", SKILL_PATHS, ids=lambda p: p.parent.name)
def test_no_version_or_status_token_outside_the_block(path: Path) -> None:
    assert stray_tokens(path.read_text(encoding="utf-8")) == []


def test_every_allowed_phrase_has_a_reason_and_is_used() -> None:
    texts = [path.read_text(encoding="utf-8") for path in SKILL_PATHS]
    for phrase, reason in ALLOWED_PHRASES.items():
        assert reason.strip()
        assert any(phrase in outside_block(text) for text in texts), phrase


def test_the_script_check_passes_on_the_shipped_files() -> None:
    for path in SKILL_PATHS:
        text = path.read_text(encoding="utf-8")
        assert script.replace_block(text, script.render_block()) == text


def test_the_script_check_fails_on_a_stale_block() -> None:
    text = SKILL.replace("`guard-core-go` 4.4.1", "`guard-core-go` 0.1.0")
    assert script.replace_block(text, script.render_block()) != text


ESCAPES = {
    "version before the name": "0.1.0 of guard-core-go",
    "footnote": "A note.[^1]\n\n[^1]: guard-core-go was 0.1.0 once",
    "second version after the correct one": "guard-core-go 4.4.1 and 0.1.0",
    "no dot": "guard-core-go version 1",
    "no dot next to the name": "guard-core-go 1",
    "other status word": "guard-core-go is stable",
    "emphasis inside the name": "guard-core-**go** 0.1.0",
    "table cell": "| guard-core-go | 0.1.0 | tagged |",
    "hyphen joined": "guard-core-go-0.1",
    "v prefix": "guard-core-go v0",
}


@pytest.mark.parametrize("name", sorted(ESCAPES))
def test_every_escape_is_caught_with_the_token_named(name: str) -> None:
    text = SKILL + "\n\n" + ESCAPES[name]
    stray = stray_tokens(text)
    assert stray != [], name
    assert all(token.strip() for token in stray)


def test_the_token_is_named() -> None:
    assert "0.1.0" in stray_tokens("guard-core-go 4.4.1 and 0.1.0")
    assert "stable" in stray_tokens("guard-core-go is stable")


LEGITIMATE = {
    "guard-core-go needs Go 1.26": {"Go 1.26": "the Go toolchain from go.mod"},
    "fastapi-guard supports Python 3.10+": {
        "Python 3.10+": "the supported interpreter, from pyproject.toml"
    },
}


@pytest.mark.parametrize("sentence", sorted(LEGITIMATE))
def test_a_legitimate_sentence_is_red_until_allowlisted_with_a_reason(
    sentence: str,
) -> None:
    assert stray_tokens(sentence) != []
    allowed = LEGITIMATE[sentence]
    assert all(reason.strip() for reason in allowed.values())
    assert stray_tokens(sentence, allowed) == []


def test_the_skill_names_the_jvm_knowledge_pages_in_the_knowledge_sentence() -> None:
    match = re.search(r"The `_knowledge/` corpus[^\n]*?edit those directly\.", SKILL)
    assert match is not None
    for page in (
        "guard-core-jvm",
        "guard-agent-jvm",
        "ktor-guard",
        "spring-boot-guard",
    ):
        assert re.search(rf"(?<![\w-]){re.escape(page)}(?![\w-])", match.group(0))


def test_the_skill_counts_the_adapters_and_languages_of_the_registry() -> None:
    adapters = sum(len(entry.adapters) for entry in REGISTRY.languages.values())
    words = {6: "six", 22: "twenty-two"}

    assert f"{words[adapters]} adapters" in SKILL
    assert f"the {words[len(REGISTRY.languages)]} agents" in SKILL
