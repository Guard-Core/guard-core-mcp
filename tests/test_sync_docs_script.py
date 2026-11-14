import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT_PATH = Path(__file__).parent.parent / "scripts" / "sync_docs.py"
_SPEC = importlib.util.spec_from_file_location("sync_docs", SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
sync_docs = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(sync_docs)


def test_read_version_reads_the_pyproject_version(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "9.9.9"\n')

    assert sync_docs.read_version(tmp_path) == "9.9.9"


def test_read_version_raises_when_no_version_line_matches(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "no-version"\n')

    with pytest.raises(SystemExit, match="no version found"):
        sync_docs.read_version(tmp_path)


def test_read_version_reads_the_package_json_version(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text('{"name": "pkg", "version": "1.0.0"}\n')

    assert sync_docs.read_version(tmp_path) == "1.0.0"


def test_read_version_raises_when_the_package_json_has_no_version(
    tmp_path: Path,
) -> None:
    (tmp_path / "package.json").write_text('{"name": "pkg", "private": true}\n')

    with pytest.raises(SystemExit, match="no version found"):
        sync_docs.read_version(tmp_path)


def test_read_version_raises_when_no_version_source_exists(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="no version source found"):
        sync_docs.read_version(tmp_path)


def test_sync_raises_when_sibling_docs_directory_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    (tmp_path / "example-package").mkdir()
    monkeypatch.chdir(workdir)

    with pytest.raises(SystemExit, match="not found"):
        sync_docs.sync("example-package", "https://example.invalid/")


def test_sync_resolves_the_nested_ecosystem_layout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    repository = tmp_path / "Python" / "nested-package"
    docs = repository / "docs"
    docs.mkdir(parents=True)
    (docs / "index.md").write_text("# Nested\n")
    (repository / "pyproject.toml").write_text('version = "3.2.1"\n')
    monkeypatch.chdir(workdir)
    monkeypatch.setattr(sync_docs, "DOCS_ROOT", tmp_path / "_docs")
    monkeypatch.setattr(
        sync_docs,
        "NESTED_LAYOUT",
        {"nested-package": ("Python", "nested-package")},
    )

    entry = sync_docs.sync("nested-package", "https://example.invalid/")

    assert entry == {"site_url": "https://example.invalid/", "version": "3.2.1"}
    destination = tmp_path / "_docs" / "nested-package"
    assert (destination / "index.md").read_text() == "# Nested\n"


def test_sibling_layout_wins_over_the_nested_layout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    sibling_docs = tmp_path / "nested-package" / "docs"
    sibling_docs.mkdir(parents=True)
    (sibling_docs / "index.md").write_text("# Sibling\n")
    (tmp_path / "nested-package" / "pyproject.toml").write_text('version = "1.0.0"\n')
    nested_docs = tmp_path / "Python" / "nested-package" / "docs"
    nested_docs.mkdir(parents=True)
    (nested_docs / "index.md").write_text("# Nested\n")
    (tmp_path / "Python" / "nested-package" / "pyproject.toml").write_text(
        'version = "2.0.0"\n'
    )
    monkeypatch.chdir(workdir)
    monkeypatch.setattr(sync_docs, "DOCS_ROOT", tmp_path / "_docs")
    monkeypatch.setattr(
        sync_docs,
        "NESTED_LAYOUT",
        {"nested-package": ("Python", "nested-package")},
    )

    entry = sync_docs.sync("nested-package", "https://example.invalid/")

    assert entry == {"site_url": "https://example.invalid/", "version": "1.0.0"}
    destination = tmp_path / "_docs" / "nested-package"
    assert (destination / "index.md").read_text() == "# Sibling\n"


def test_sync_copies_markdown_and_mirrors_directory_structure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    repository = tmp_path / "example-package"
    docs = repository / "docs"
    (docs / "nested").mkdir(parents=True)
    (docs / "index.md").write_text("# Index\n")
    (docs / "nested" / "page.md").write_text("# Page\n")
    (docs / "nested" / "landing.mdx").write_text("# Landing\n")
    (docs / "nested" / "image.png").write_bytes(b"not markdown")
    (repository / "pyproject.toml").write_text('version = "1.2.3"\n')
    monkeypatch.chdir(workdir)
    monkeypatch.setattr(sync_docs, "DOCS_ROOT", tmp_path / "_docs")

    entry = sync_docs.sync("example-package", "https://example.invalid/")

    destination = tmp_path / "_docs" / "example-package"
    assert entry == {"site_url": "https://example.invalid/", "version": "1.2.3"}
    assert (destination / "index.md").read_text() == "# Index\n"
    assert (destination / "nested" / "page.md").read_text() == "# Page\n"
    assert (destination / "nested" / "landing.mdx").read_text() == "# Landing\n"
    assert not (destination / "nested" / "image.png").exists()


def test_sync_uses_the_configured_docs_subdir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    repository = tmp_path / "starlight-package"
    content = repository / "docs" / "src" / "content"
    content.mkdir(parents=True)
    (content / "index.md").write_text("# Index\n")
    (repository / "docs" / "README.md").write_text("# Chrome\n")
    (repository / "package.json").write_text('{"version": "2.0.0"}\n')
    monkeypatch.chdir(workdir)
    monkeypatch.setattr(sync_docs, "DOCS_ROOT", tmp_path / "_docs")
    monkeypatch.setattr(sync_docs, "DOCS_SUBDIRS", {"starlight-package": "src/content"})

    entry = sync_docs.sync("starlight-package", "https://example.invalid/")

    destination = tmp_path / "_docs" / "starlight-package"
    assert entry == {"site_url": "https://example.invalid/", "version": "2.0.0"}
    assert (destination / "index.md").read_text() == "# Index\n"
    assert not (destination / "README.md").exists()


def test_sync_is_idempotent_and_drops_files_removed_from_the_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    repository = tmp_path / "example-package"
    docs = repository / "docs"
    docs.mkdir(parents=True)
    (docs / "index.md").write_text("# Index\n")
    (docs / "stale.md").write_text("# Stale\n")
    (repository / "pyproject.toml").write_text('version = "1.2.3"\n')
    monkeypatch.chdir(workdir)
    monkeypatch.setattr(sync_docs, "DOCS_ROOT", tmp_path / "_docs")
    destination = tmp_path / "_docs" / "example-package"

    sync_docs.sync("example-package", "https://example.invalid/")
    first_run = {
        path.relative_to(destination): path.read_bytes()
        for path in destination.rglob("*.md")
    }

    sync_docs.sync("example-package", "https://example.invalid/")
    second_run = {
        path.relative_to(destination): path.read_bytes()
        for path in destination.rglob("*.md")
    }
    assert second_run == first_run

    (docs / "stale.md").unlink()
    sync_docs.sync("example-package", "https://example.invalid/")

    assert {path.name for path in destination.rglob("*.md")} == {"index.md"}


def test_main_writes_manifest_and_vendors_markdown_for_every_repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    for package in ("alpha", "beta"):
        docs = tmp_path / package / "docs"
        docs.mkdir(parents=True)
        (docs / "index.md").write_text(f"# {package}\n")
        (tmp_path / package / "pyproject.toml").write_text('version = "1.0.0"\n')
    monkeypatch.chdir(workdir)
    monkeypatch.setattr(sync_docs, "DOCS_ROOT", tmp_path / "_docs")
    monkeypatch.setattr(
        sync_docs,
        "REPOSITORIES",
        {
            "alpha": "https://alpha.example.invalid/",
            "beta": "https://beta.example.invalid/",
        },
    )

    sync_docs.main()

    manifest = json.loads((tmp_path / "_docs" / "manifest.json").read_text())
    assert manifest == {
        "alpha": {"site_url": "https://alpha.example.invalid/", "version": "1.0.0"},
        "beta": {"site_url": "https://beta.example.invalid/", "version": "1.0.0"},
    }
    assert (tmp_path / "_docs" / "alpha" / "index.md").read_text() == "# alpha\n"
    assert (tmp_path / "_docs" / "beta" / "index.md").read_text() == "# beta\n"


def _write_corpus_index(repository: Path) -> None:
    index = repository / "specs" / "fixtures" / "cases" / "index.json"
    index.parent.mkdir(parents=True)
    index.write_text(
        json.dumps(
            {
                "spec_version": "9.8.7",
                "suites": {
                    "xss": {"case_count": 22, "kind": "detect"},
                    "sqli": {"case_count": 39, "kind": "detect"},
                    "event_stream": {"case_count": 57, "kind": "events"},
                },
            }
        )
    )


def test_read_conformance_counts_the_cases_and_suites_of_the_corpus_index(
    tmp_path: Path,
) -> None:
    _write_corpus_index(tmp_path)

    assert sync_docs.read_conformance(tmp_path, "specs/fixtures/cases/index.json") == {
        "conformance_cases": "118",
        "conformance_suites": "3",
        "conformance_spec_version": "9.8.7",
    }


def test_read_conformance_raises_when_the_corpus_index_is_missing(
    tmp_path: Path,
) -> None:
    with pytest.raises(SystemExit, match="corpus index is the source"):
        sync_docs.read_conformance(tmp_path, "specs/fixtures/cases/index.json")


def test_main_writes_the_corpus_counts_into_the_manifest_of_the_engine_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    for package in ("guard-core", "beta"):
        docs = tmp_path / package / "docs"
        docs.mkdir(parents=True)
        (docs / "index.md").write_text(f"# {package}\n")
        (tmp_path / package / "pyproject.toml").write_text('version = "1.0.0"\n')
    _write_corpus_index(tmp_path / "guard-core")
    _stub_ls_remote(monkeypatch, f"{COMMIT}\trefs/tags/v1.0.0\n")
    monkeypatch.chdir(workdir)
    monkeypatch.setattr(sync_docs, "DOCS_ROOT", tmp_path / "_docs")
    monkeypatch.setattr(
        sync_docs,
        "REPOSITORIES",
        {
            "guard-core": "https://engine.example.invalid/",
            "beta": "https://beta.example.invalid/",
        },
    )

    sync_docs.main()

    manifest = json.loads((tmp_path / "_docs" / "manifest.json").read_text())
    assert manifest["guard-core"] == {
        "site_url": "https://engine.example.invalid/",
        "version": "1.0.0",
        "conformance_engine_commit": COMMIT,
        "conformance_cases": "118",
        "conformance_suites": "3",
        "conformance_spec_version": "9.8.7",
    }
    assert manifest["beta"] == {
        "site_url": "https://beta.example.invalid/",
        "version": "1.0.0",
    }


COMMIT = "0123456789abcdef0123456789abcdef01234567"
TAG_OBJECT = "fedcba9876543210fedcba9876543210fedcba98"


def _stub_ls_remote(
    monkeypatch: pytest.MonkeyPatch, stdout: str, returncode: int = 0
) -> list[list[str]]:
    calls: list[list[str]] = []

    def fake_run(
        command: list[str], **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(command, returncode, stdout, "no route")

    monkeypatch.setattr(subprocess, "run", fake_run)
    return calls


def test_read_release_commit_returns_the_commit_the_annotated_tag_peels_to(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _stub_ls_remote(
        monkeypatch,
        f"{TAG_OBJECT}\trefs/tags/v5.0.0\n{COMMIT}\trefs/tags/v5.0.0^{{}}\n",
    )

    assert sync_docs.read_release_commit("https://example.invalid/r.git", "5.0.0") == (
        COMMIT
    )
    assert calls == [
        [
            "git",
            "ls-remote",
            "https://example.invalid/r.git",
            "refs/tags/v5.0.0",
            "refs/tags/v5.0.0^{}",
        ]
    ]


def test_read_release_commit_returns_the_commit_of_a_lightweight_tag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub_ls_remote(monkeypatch, f"{COMMIT}\trefs/tags/v5.0.0\n")

    assert sync_docs.read_release_commit("https://example.invalid/r.git", "5.0.0") == (
        COMMIT
    )


def test_read_release_commit_refuses_a_missing_tag_and_names_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub_ls_remote(monkeypatch, "")

    with pytest.raises(SystemExit, match="tag v5.0.0 not found"):
        sync_docs.read_release_commit("https://example.invalid/r.git", "5.0.0")


def test_read_release_commit_refuses_when_ls_remote_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub_ls_remote(monkeypatch, "", returncode=128)

    with pytest.raises(SystemExit, match="ls-remote .* failed: no route"):
        sync_docs.read_release_commit("https://example.invalid/r.git", "5.0.0")


def test_main_writes_nothing_when_the_engine_release_tag_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    docs = tmp_path / "guard-core" / "docs"
    docs.mkdir(parents=True)
    (docs / "index.md").write_text("# guard-core\n")
    (tmp_path / "guard-core" / "pyproject.toml").write_text('version = "5.0.0"\n')
    _write_corpus_index(tmp_path / "guard-core")
    _stub_ls_remote(monkeypatch, "")
    monkeypatch.chdir(workdir)
    monkeypatch.setattr(sync_docs, "DOCS_ROOT", tmp_path / "_docs")
    monkeypatch.setattr(
        sync_docs, "REPOSITORIES", {"guard-core": "https://engine.example.invalid/"}
    )

    with pytest.raises(SystemExit, match="tag v5.0.0 not found"):
        sync_docs.main()

    assert not (tmp_path / "_docs").exists()


def _engine_checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    docs = tmp_path / "guard-core" / "docs"
    docs.mkdir(parents=True)
    (docs / "index.md").write_text("# guard-core\n")
    (tmp_path / "guard-core" / "pyproject.toml").write_text('version = "5.0.0"\n')
    _write_corpus_index(tmp_path / "guard-core")
    monkeypatch.chdir(workdir)
    monkeypatch.setattr(sync_docs, "DOCS_ROOT", tmp_path / "_docs")
    monkeypatch.setattr(
        sync_docs, "REPOSITORIES", {"guard-core": "https://engine.example.invalid/"}
    )
    return tmp_path / "_docs" / "manifest.json"


def test_the_drift_check_passes_on_a_bumped_master_with_no_release_tag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest_file = _engine_checkout(tmp_path, monkeypatch)
    calls = _stub_ls_remote(monkeypatch, "")
    monkeypatch.setattr(sys, "argv", ["sync_docs.py", "--check-drift"])
    sync_docs.main()

    assert calls == []
    assert (
        "conformance_engine_commit"
        not in json.loads(manifest_file.read_text())["guard-core"]
    )


def test_a_commit_written_by_the_real_sync_is_not_drift(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest_file = _engine_checkout(tmp_path, monkeypatch)
    _stub_ls_remote(monkeypatch, f"{COMMIT}\trefs/tags/v5.0.0\n")
    monkeypatch.setattr(sys, "argv", ["sync_docs.py"])
    sync_docs.main()
    written = manifest_file.read_bytes()
    calls = _stub_ls_remote(monkeypatch, "")
    monkeypatch.setattr(sys, "argv", ["sync_docs.py", "--check-drift"])
    sync_docs.main()

    assert calls == []
    assert manifest_file.read_bytes() == written
    assert json.loads(written)["guard-core"]["conformance_engine_commit"] == COMMIT


def test_only_the_drift_entries_pass_the_drift_flag() -> None:
    root = SCRIPT_PATH.parent.parent
    makefile = (root / "Makefile").read_text()
    drift_target = makefile.split("check-docs-drift:", 1)[1].split("\n\n", 1)[0]
    sync_target = makefile.split("sync-docs:", 1)[1].split("\n\n", 1)[0]
    ci_step = (
        (root / ".github" / "workflows" / "ci.yml")
        .read_text()
        .split("Check vendored docs are current", 1)[1]
    )

    assert "sync_docs.py --check-drift" in drift_target
    assert "--check-drift" not in sync_target
    assert "sync_docs.py --check-drift" in ci_step
