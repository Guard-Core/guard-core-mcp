from pathlib import Path

import pytest
from json_access import arr, get, text

from guard_core_mcp.docs import get_doc, knowledge_manifest, search_docs
from guard_core_mcp.ecosystem import REGISTRY

KNOWLEDGE_ROOT = (
    Path(__file__).resolve().parent.parent / "guard_core_mcp" / "_knowledge"
)


def test_search_finds_a_page_and_cites_its_url() -> None:
    results = search_docs("rate limiting")["results"]

    assert results
    assert text(get(results, 0, "url")).startswith(
        ("https://guard-core.github.io/", "https://rennf93.github.io/")
    )
    assert text(get(results, 0, "path")).endswith(".md")
    assert get(results, 0, "snippet")


def test_search_can_be_scoped_to_one_package() -> None:
    results = arr(search_docs("detection", package="guard-core")["results"])

    assert {get(result, "package") for result in results} == {"guard-core"}


def test_search_respects_the_limit() -> None:
    assert len(arr(search_docs("the", limit=3)["results"])) <= 3


def test_index_pages_collapse_to_their_directory_url() -> None:
    from guard_core_mcp.docs import document_url

    assert (
        document_url("guard-core", "index.md")
        == "https://guard-core.github.io/guard-core/latest/"
    )
    assert document_url("guard-core", "api/models.md") == (
        "https://guard-core.github.io/guard-core/latest/api/models/"
    )


def test_get_doc_returns_the_page_text() -> None:
    result = get_doc("guard-core", "index.md")

    assert text(get(result, "content")).strip()
    assert result["url"] == "https://guard-core.github.io/guard-core/latest/"


def test_get_doc_rejects_path_traversal() -> None:
    assert get_doc("guard-core", "../../../etc/passwd")["error"] == "unknown doc path"


def test_get_doc_rejects_an_unknown_package() -> None:
    assert get_doc("django-guard", "index.md")["error"] == "unknown doc path"


def test_search_covers_the_knowledge_corpus() -> None:
    results = arr(search_docs("INGEST_MAX_PAYLOAD_BYTES")["results"])

    assert any(get(result, "package") == "guard-core-app" for result in results)
    app_result = next(
        result for result in results if get(result, "package") == "guard-core-app"
    )
    assert get(app_result, "url") == "https://github.com/Guard-Core/guard-core-app"


def test_search_can_be_scoped_to_one_knowledge_package() -> None:
    results = arr(search_docs("spec_version", package="guard-core-go")["results"])

    assert results
    assert {get(result, "package") for result in results} == {"guard-core-go"}


def test_search_for_an_unknown_package_silently_matches_nothing() -> None:
    assert search_docs("rate limiting", package="django-guard")["results"] == []


def test_get_doc_returns_a_knowledge_page() -> None:
    result = get_doc("guard-core-app", "index.md")

    assert "ingestion contract" in text(get(result, "content"))
    assert result["url"] == "https://github.com/Guard-Core/guard-core-app"
    assert result["package"] == "guard-core-app"


def test_get_doc_rejects_path_traversal_in_knowledge() -> None:
    assert get_doc("guard-core-app", "../../_docs/manifest.json")["error"] == (
        "unknown doc path"
    )


def test_knowledge_manifest_covers_every_handwritten_repo() -> None:
    expected = {
        "guard-core-app",
        "guard-core-go",
        "guard-core-php",
        "guard-core-rs",
        "guard-agent-go",
        "guard-agent-php",
        "guard-agent-rs",
        "guard-agent-ts",
        "guard-core-jvm",
        "guard-agent-jvm",
        "ktor-guard",
        "spring-boot-guard",
    }

    manifest = knowledge_manifest()

    assert set(manifest) == expected
    for name, entry in manifest.items():
        assert entry["site_url"].startswith("https://github.com/")
        assert entry["version"]
        assert (KNOWLEDGE_ROOT / name / "index.md").is_file()


JVM_PAGES = {
    "guard-core-jvm": "com.guard-core:guard-core:",
    "guard-agent-jvm": "com.guard-core:guard-agent-jvm:",
    "ktor-guard": "com.guard-core:ktor-guard:",
    "spring-boot-guard": "com.guard-core:spring-boot-guard:",
}


@pytest.mark.parametrize("page", sorted(JVM_PAGES))
def test_each_jvm_page_installs_the_registry_version(page: str) -> None:
    jvm = REGISTRY.languages["jvm"]
    versions = {
        jvm.engine.package: jvm.engine.version,
        jvm.agent.package: jvm.agent.version,
        **{adapter.package: adapter.version for adapter in jvm.adapters},
    }
    version = versions[page]
    content = text(get(get_doc(page, "index.md"), "content"))

    assert f'implementation("{JVM_PAGES[page]}{version}")' in content
    assert knowledge_manifest()[page]["version"] == version
