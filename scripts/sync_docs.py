import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPOSITORIES = {
    "fastapi-guard": "https://guard-core.github.io/fastapi-guard/latest/",
    "guard-core": "https://guard-core.github.io/guard-core/latest/",
    "guard-agent": "https://guard-core.github.io/guard-agent/latest/",
    "guard-core-ts": "https://rennf93.github.io/guard-core-ts/",
}

# Repos whose markdown lives deeper than docs/ (an Astro Starlight site keeps
# content under docs/src/content/docs); only that subtree gets vendored.
DOCS_SUBDIRS = {
    "guard-core-ts": "src/content/docs",
}

# Repos whose fixture corpus index gives the conformance counts the registry
# quotes; the counts are read at sync time, never typed into ecosystem.py.
CONFORMANCE_INDEXES = {
    "guard-core": "specs/fixtures/cases/index.json",
}

# Repos whose release tag v<version> is resolved at sync time, with the remote
# asked for it. The commit is what the registry quotes for that engine; it is
# never a working-tree HEAD, and a version with no tag stops the sync.
RELEASE_TAG_REMOTES = {
    "guard-core": "https://github.com/Guard-Core/guard-core.git",
}

PACKAGE_ROOT = Path(__file__).parent.parent / "guard_core_mcp"
DOCS_ROOT = PACKAGE_ROOT / "_docs"
VERSION_PATTERN = re.compile(r'^version\s*=\s*"([^"]+)"', re.MULTILINE)
MARKDOWN_PATTERNS = ("*.md", "*.mdx")

# The CI docs-drift job clones each repo as a sibling of this checkout
# (../<package>), while the local ecosystem checkout nests them under
# per-language directories next to this repo's parent; both layouts
# resolve, siblings first. Tuple elements are joined after "../", so
# they are relative to the checkout's parent directory.
NESTED_LAYOUT = {
    "fastapi-guard": ("..", "Python", "fastapi-guard"),
    "guard-core": ("..", "Python", "guard-core"),
    "guard-agent": ("..", "Python", "guard-agent"),
    "guard-core-ts": ("..", "Typescript", "guard-core-ts"),
}


def find_repository(package: str) -> Path:
    candidates = [Path("..") / package]
    nested = NESTED_LAYOUT.get(package)
    if nested is not None:
        candidates.append(Path("..").joinpath(*nested))
    for candidate in candidates:
        if (candidate / "docs").is_dir():
            return candidate
    raise SystemExit(
        f"{candidates[0]} not found; clone {package} next to this repo "
        "(or under its ecosystem language directory)"
    )


def read_version(repository: Path) -> str:
    pyproject = repository / "pyproject.toml"
    if pyproject.is_file():
        match = VERSION_PATTERN.search(pyproject.read_text())
        if match is None:
            raise SystemExit(f"no version found in {repository}/pyproject.toml")
        return match.group(1)
    package_json = repository / "package.json"
    if package_json.is_file():
        version = json.loads(package_json.read_text()).get("version")
        if version is None:
            raise SystemExit(f"no version found in {repository}/package.json")
        return str(version)
    raise SystemExit(f"no version source found in {repository}")


def read_conformance(repository: Path, index_path: str) -> dict[str, str]:
    index_file = repository / index_path
    if not index_file.is_file():
        raise SystemExit(f"{index_file} not found; the corpus index is the source")
    index = json.loads(index_file.read_text())
    suites = index["suites"]
    return {
        "conformance_cases": str(sum(suite["case_count"] for suite in suites.values())),
        "conformance_suites": str(len(suites)),
        "conformance_spec_version": str(index["spec_version"]),
    }


def read_release_commit(remote: str, version: str) -> str:
    tag = f"refs/tags/v{version}"
    peeled = f"{tag}^{{}}"
    result = subprocess.run(
        ["git", "ls-remote", remote, tag, peeled],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(f"git ls-remote {remote} failed: {result.stderr.strip()}")
    refs = {
        name: commit
        for commit, name in (line.split("\t") for line in result.stdout.splitlines())
    }
    commit = refs.get(peeled) or refs.get(tag)
    if commit is None:
        raise SystemExit(
            f"tag v{version} not found on {remote}; tag the release before syncing"
        )
    return commit


def sync(package: str, site_url: str) -> dict[str, str]:
    repository = find_repository(package)
    source = repository / "docs" / DOCS_SUBDIRS.get(package, "")
    if not source.is_dir():
        raise SystemExit(f"{source} not found; clone {package} next to this repo")

    destination = DOCS_ROOT / package
    shutil.rmtree(destination, ignore_errors=True)
    for pattern in MARKDOWN_PATTERNS:
        for markdown in sorted(source.rglob(pattern)):
            target = destination / markdown.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(markdown, target)

    return {"site_url": site_url, "version": read_version(repository)}


def read_bundled_release_commits() -> dict[str, str]:
    manifest_file = DOCS_ROOT / "manifest.json"
    if not manifest_file.is_file():
        return {}
    bundled = json.loads(manifest_file.read_text())
    return {
        package: bundled[package]["conformance_engine_commit"]
        for package in RELEASE_TAG_REMOTES
        if "conformance_engine_commit" in bundled.get(package, {})
    }


def main() -> None:
    check_drift = "--check-drift" in sys.argv[1:]
    # --check-drift is the drift check's entry only: it keeps the bundled release
    # commit instead of resolving a tag, so a bumped master with no tag yet is
    # not drift. The sync that writes the bundle always resolves the tag.
    release_commits = (
        read_bundled_release_commits()
        if check_drift
        else {
            package: read_release_commit(remote, read_version(find_repository(package)))
            for package, remote in RELEASE_TAG_REMOTES.items()
            if package in REPOSITORIES
        }
    )
    DOCS_ROOT.mkdir(parents=True, exist_ok=True)
    manifest = {
        package: sync(package, site_url) for package, site_url in REPOSITORIES.items()
    }
    for package, index_path in CONFORMANCE_INDEXES.items():
        if package in manifest:
            manifest[package].update(
                read_conformance(find_repository(package), index_path)
            )
    for package, commit in release_commits.items():
        manifest[package]["conformance_engine_commit"] = commit
    (DOCS_ROOT / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )
    print(f"vendored docs for {', '.join(manifest)}", file=sys.stderr)


if __name__ == "__main__":
    main()
