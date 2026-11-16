"""The shipped SKILL.md states the registry's versions, so it cannot drift again."""

from __future__ import annotations

import re
from pathlib import Path

from guard_core_mcp import __version__
from guard_core_mcp.ecosystem import REGISTRY

SKILL = (
    Path(__file__).resolve().parent.parent
    / "guard_core_mcp"
    / ".agents"
    / "skills"
    / "guard-core-mcp"
    / "SKILL.md"
).read_text(encoding="utf-8")

STATUS = r"(published|tagged|untagged)"
PACKAGES = sorted(
    {
        package
        for entry in REGISTRY.languages.values()
        for package in (
            entry.engine.package,
            entry.agent.package,
            *(adapter.package for adapter in entry.adapters),
        )
    },
    key=len,
    reverse=True,
)
CLAIM = re.compile(
    r"(?<![\w@/-])`?(" + "|".join(map(re.escape, PACKAGES)) + r")`?(?![\w-])"
    rf" (?:{STATUS} )?v?(\d+\.\d+\.\d+)(?: {STATUS})?"
)
EXPECTED = {
    package: (version, status)
    for entry in REGISTRY.languages.values()
    for package, version, status in (
        (entry.engine.package, entry.engine.version, entry.engine.release_status),
        (entry.agent.package, entry.agent.version, entry.agent.release_status),
        *(
            (adapter.package, adapter.version, adapter.release_status)
            for adapter in entry.adapters
        ),
    )
}


def _claims(text: str) -> list[tuple[str, str, str]]:
    return [
        (package, version, before or after)
        for package, before, version, after in CLAIM.findall(text)
    ]


def _stale_claims(text: str) -> list[str]:
    return [
        f"{package} {version} {status}".strip()
        + f" != registry {EXPECTED[package][0]} {EXPECTED[package][1]}"
        for package, version, status in _claims(text)
        if version != EXPECTED[package][0]
        or (status and status != EXPECTED[package][1])
    ]


def test_skill_states_every_engine_version_and_status_of_the_registry() -> None:
    assert _stale_claims(SKILL) == []
    claimed = {package for package, _, _ in _claims(SKILL)}
    assert {e.engine.package for e in REGISTRY.languages.values()} <= claimed


def test_the_claim_check_sees_a_stale_claim_before_the_correct_one() -> None:
    stale = "`guard-core-go` 0.1.0 tagged, then `guard-core-go` 4.4.1 tagged"
    assert _stale_claims(stale) == [
        "guard-core-go 0.1.0 tagged != registry 4.4.1 tagged"
    ]


def test_the_claim_check_sees_a_plain_text_stale_claim() -> None:
    assert _stale_claims("guard-core-rs 0.0.1 untagged") == [
        "guard-core-rs 0.0.1 untagged != registry 4.4.0 published"
    ]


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


JVM_PAGES = ("guard-core-jvm", "guard-agent-jvm", "ktor-guard", "spring-boot-guard")
_WORDS = {6: "six", 22: "twenty-two"}
