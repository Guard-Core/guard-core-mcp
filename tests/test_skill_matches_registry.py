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
ENGINE_CLAIM = re.compile(rf"`([^`]+)` (?:{STATUS} )?v?(\d+\.\d+\.\d+)(?: {STATUS})?")


def test_skill_states_every_engine_version_and_status_of_the_registry() -> None:
    claimed = {
        package: (version, before or after)
        for package, before, version, after in ENGINE_CLAIM.findall(SKILL)
    }
    expected = {
        entry.engine.package: (entry.engine.version, entry.engine.release_status)
        for entry in REGISTRY.languages.values()
    }

    assert claimed == expected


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


def test_skill_names_the_jvm_knowledge_pages() -> None:
    for page in JVM_PAGES:
        assert page in SKILL


JVM_PAGES = ("guard-core-jvm", "guard-agent-jvm", "ktor-guard", "spring-boot-guard")
_WORDS = {6: "six", 22: "twenty-two"}
