"""Render the registry block of each shipped SKILL.md from ecosystem.py.

`--check` fails when a block differs from the rendering; without it the blocks
are rewritten. Every version and release status a SKILL.md states lives in that
block, so the file cannot drift from the registry.
"""

import sys
from pathlib import Path

from guard_core_mcp import __version__
from guard_core_mcp.ecosystem import REGISTRY, LanguageEntry

ROOT = Path(__file__).resolve().parent.parent
SKILL_PATHS = (
    ROOT / "guard_core_mcp" / ".agents" / "skills" / "guard-core-mcp" / "SKILL.md",
    ROOT / "plugin" / "skills" / "guard-core" / "SKILL.md",
)
BEGIN = "<!-- registry:begin -->"
END = "<!-- registry:end -->"


def _language_line(entry: LanguageEntry) -> str:
    engine = entry.engine
    agent = entry.agent
    adapters = ", ".join(
        f"`{adapter.package}` {adapter.version} ({adapter.release_status})"
        for adapter in entry.adapters
    )
    return (
        f"* {entry.language}: engine `{engine.package}` {engine.version} "
        f"({engine.release_status}); agent `{agent.package}` {agent.version} "
        f"({agent.release_status}); adapters {adapters}"
    )


def render_block() -> str:
    specs = "; ".join(
        f"{language} spec {info.spec_version}"
        for language, info in REGISTRY.conformance.engines.items()
    )
    lines = [
        BEGIN,
        "Generated from `guard_core_mcp/ecosystem.py` by "
        "`scripts/sync_skill_registry.py`; do not edit by hand.",
        "",
        f"* guard-core-mcp {__version__}",
        f"* conformance: {specs}",
        *(_language_line(entry) for entry in REGISTRY.languages.values()),
        END,
    ]
    return "\n".join(lines)


def replace_block(text: str, block: str) -> str:
    start = text.find(BEGIN)
    end = text.find(END)
    if start == -1 or end == -1 or end < start:
        raise SystemExit(f"registry markers missing: {BEGIN} ... {END}")
    return text[:start] + block + text[end + len(END) :]


def main() -> None:
    check = "--check" in sys.argv[1:]
    block = render_block()
    stale = []
    for path in SKILL_PATHS:
        text = path.read_text(encoding="utf-8")
        updated = replace_block(text, block)
        if updated != text:
            stale.append(path.relative_to(ROOT))
            if not check:
                path.write_text(updated, encoding="utf-8")
    if check and stale:
        names = ", ".join(map(str, stale))
        raise SystemExit(
            f"registry block is stale in {names}: run scripts/sync_skill_registry.py"
        )


if __name__ == "__main__":
    main()
