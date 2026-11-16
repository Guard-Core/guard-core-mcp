"""The shipped SKILL.md files state the registry's versions, so they cannot drift again.

Every occurrence of a registry package name (any case) is followed to the nearest
version-like token before the next package name or the end of its paragraph, after
any separator, and that token must equal the registry's version.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from guard_core_mcp import __version__
from guard_core_mcp.ecosystem import REGISTRY

ROOT = Path(__file__).resolve().parent.parent
MCP_SKILL_PATH = ROOT / "guard_core_mcp/.agents/skills/guard-core-mcp/SKILL.md"
PLUGIN_SKILL_PATH = ROOT / "plugin/skills/guard-core/SKILL.md"
SKILL = MCP_SKILL_PATH.read_text(encoding="utf-8")

# (package, token, reason): a number after a package name that is not its version.
ALLOWED_NON_VERSIONS: set[tuple[str, str, str]] = set()

STATUS_WORD = re.compile(r"\b(published|tagged|untagged)\b", re.IGNORECASE)
VERSION_TOKEN = re.compile(r"(?<![\w.])v?\d+(?:\.\d+){1,2}(?![\w])")


def _all_packages() -> dict[str, tuple[str, str]]:
    found: dict[str, tuple[str, str]] = {}
    for entry in REGISTRY.languages.values():
        found[entry.engine.package.lower()] = (
            entry.engine.version,
            entry.engine.release_status,
        )
        found[entry.agent.package.lower()] = (
            entry.agent.version,
            entry.agent.release_status,
        )
        for adapter in entry.adapters:
            found[adapter.package.lower()] = (adapter.version, adapter.release_status)
    return found


EXPECTED = _all_packages()
NAME = re.compile(
    r"(?<![\w@-])("
    + "|".join(map(re.escape, sorted(EXPECTED, key=len, reverse=True)))
    + r")(?!-?[A-Za-z_])(?!/)",
    re.IGNORECASE,
)


def _stale_claims(text: str) -> list[str]:
    stale: list[str] = []
    for paragraph in re.split(r"\n\s*\n", text):
        matches = list(NAME.finditer(paragraph))
        for index, match in enumerate(matches):
            end = matches[index + 1].start() if index + 1 < len(matches) else None
            window = paragraph[match.end() : end]
            package = match.group(1).lower()
            version, status = EXPECTED[package]
            token = VERSION_TOKEN.search(window)
            if token is not None:
                claimed = token.group(0)
                allowed = any(
                    (package, claimed) == (name, number)
                    for name, number, _reason in ALLOWED_NON_VERSIONS
                )
                if claimed.removeprefix("v") != version and not allowed:
                    stale.append(f"{package} {claimed} != registry {version}")
            word = STATUS_WORD.search(window)
            if word is not None and word.group(1).lower() != status:
                stale.append(f"{package} {word.group(1)} != registry {status}")
    return stale


def test_every_allowed_non_version_number_has_a_reason() -> None:
    assert all(reason.strip() for _, _, reason in ALLOWED_NON_VERSIONS)


@pytest.mark.parametrize(
    "path", [MCP_SKILL_PATH, PLUGIN_SKILL_PATH], ids=lambda p: p.name
)
def test_every_skill_claim_about_a_package_equals_the_registry(path: Path) -> None:
    assert path.is_file()
    assert _stale_claims(path.read_text(encoding="utf-8")) == []


def test_the_mcp_skill_still_names_every_engine_with_its_version() -> None:
    for entry in REGISTRY.languages.values():
        assert f"`{entry.engine.package}` {entry.engine.version}" in SKILL


STALE_FORMS = [
    "`guard-core-go` 0.1.0 tagged, then `guard-core-go` 4.4.1 tagged",
    "guard-core-rs 0.0.1 untagged",
    "| guard-core-go | 0.1.0 | tagged |",
    "| `guard-core-go` | `0.1.0` | tagged |",
    "[guard-core-go](https://example.org) 0.1.0",
    "Guard-Core-Go 0.1.0",
    "guard-core-go  0.1.0",
    "guard-core-go: 0.1.0",
    "guard-core-go@0.1.0",
    "guard-core-go==0.1.0",
    "guard-core-go (0.1.0)",
    "guard-core-go\n0.1.0",
    "guard-core-go-0.1.0",
    "guard-core-go 0.1",
    "guard-core-go v0.1.0",
]


@pytest.mark.parametrize("form", STALE_FORMS)
def test_the_claim_check_sees_every_stale_form(form: str) -> None:
    assert _stale_claims(form) != []


def test_the_claim_check_names_the_stale_value() -> None:
    assert _stale_claims("guard-core-go: 0.1.0") == [
        "guard-core-go 0.1.0 != registry 4.4.1"
    ]


def test_the_claim_check_accepts_the_registry_value_in_every_shape() -> None:
    assert (
        _stale_claims("| guard-core-go | 4.4.1 | tagged |\nGuard-Core-Go  v4.4.1") == []
    )


def test_skill_states_the_current_package_version() -> None:
    assert f"Current as of guard-core-mcp {__version__}." in SKILL


def test_skill_states_the_conformance_spec_of_every_engine() -> None:
    for language, info in REGISTRY.conformance.engines.items():
        joiner = " " if language == "python" else "-"
        spec = f"spec{joiner}{info.spec_version}"
        assert spec in SKILL, f"{language}: SKILL.md lacks {spec}"


def test_skill_counts_the_adapters_and_agents_of_the_registry() -> None:
    adapters = sum(len(entry.adapters) for entry in REGISTRY.languages.values())

    assert f"{_WORDS[adapters]} adapters" in SKILL
    assert f"the {_WORDS[len(REGISTRY.languages)]} agents" in SKILL


KNOWLEDGE_SENTENCE = re.compile(r"The `_knowledge/` corpus[^\n]*?edit those directly\.")
JVM_PAGES = ("guard-core-jvm", "guard-agent-jvm", "ktor-guard", "spring-boot-guard")
_WORDS = {6: "six", 22: "twenty-two"}


def _missing_jvm_pages(text: str) -> list[str]:
    match = KNOWLEDGE_SENTENCE.search(text)
    assert match is not None, "SKILL.md lost its _knowledge/ sentence"
    return [
        page
        for page in JVM_PAGES
        if not re.search(rf"(?<![\w-]){re.escape(page)}(?![\w-])", match.group(0))
    ]


def test_skill_names_the_jvm_knowledge_pages_in_the_knowledge_sentence() -> None:
    assert _missing_jvm_pages(SKILL) == []


def test_the_page_check_sees_a_renamed_page_inside_the_sentence() -> None:
    sentence = KNOWLEDGE_SENTENCE.search(SKILL)
    assert sentence is not None
    renamed = SKILL.replace(
        sentence.group(0), sentence.group(0).replace("ktor-guard", "kt-guard")
    )
    assert _missing_jvm_pages(renamed) == ["ktor-guard"]
