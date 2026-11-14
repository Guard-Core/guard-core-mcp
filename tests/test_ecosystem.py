from collections.abc import Iterator

from json_access import get, text

from guard_core_mcp import docs as docs_module
from guard_core_mcp import ecosystem as ecosystem_module
from guard_core_mcp.ecosystem import (
    PYTHON_FAMILY_VERSIONS,
    REGISTRY,
    AdapterInfo,
    LanguageEntry,
    adapter_setup,
    ecosystem,
    wire_agent,
)

EXPECTED_LANGUAGES = {"python", "go", "typescript", "php", "rust"}

SNIPPET_API_NAMES = {
    "nethttp-guard": "nethttp.New(engine)",
    "gin-guard": "guardgin.New(engine)",
    "echo-guard": "guardecho.New(engine)",
    "fiber-guard": "guardfiber.New(engine)",
    "@guardcore/express": "createSecurityMiddleware",
    "@guardcore/fastify": "guardPlugin",
    "@guardcore/hono": "createGuardMiddleware",
    "@guardcore/nestjs": "GuardModule.forRoot",
    "psr15-guard": "GuardMiddleware($engine, $factory, $factory)",
    "laravel-guard": "GuardMiddleware::class",
    "symfony-guard": "new GuardMiddleware(",
    "slim-guard": "SlimGuard::forApp($app",
    "tower-guard-rs": "GuardLayer::new(",
    "axum-guard-rs": "with_guard(",
    "actix-guard-rs": "GuardTransform::new(",
    "rocket-guard-rs": "GuardFairing::new(",
    "fastapi-guard": "app.add_middleware(SecurityMiddleware, config=config)",
    "flaskapi-guard": "FlaskAPIGuard(app, config=config)",
    "djapi-guard": "GUARD_SECURITY_CONFIG",
    "tornadoapi-guard": "SecurityMiddleware(config=config)",
}

AGENT_SNIPPET_NAMES = {
    "go": "agent.SendEvent(ctx, guardagent.SecurityEvent{",
    "typescript": "new GuardAgent({",
    "php": "AgentConfigResolver::resolve([",
    "rust": "AgentConfig::new(",
    "python": "agent_api_key=api_key",
}


def every_adapter() -> Iterator[tuple[LanguageEntry, AdapterInfo]]:
    for entry in REGISTRY.languages.values():
        for adapter in entry.adapters:
            yield entry, adapter


def test_registry_covers_every_language_with_engine_adapters_and_agent() -> None:
    assert set(REGISTRY.languages) == EXPECTED_LANGUAGES
    for entry in REGISTRY.languages.values():
        assert entry.engine.package
        assert entry.agent.package
        assert len(entry.adapters) == 4


def test_every_package_declares_a_known_release_status() -> None:
    for entry in REGISTRY.languages.values():
        assert entry.engine.release_status in {"published", "tagged", "untagged"}
        assert entry.agent.release_status in {"published", "tagged", "untagged"}
        for _, adapter in every_adapter():
            assert adapter.release_status in {"published", "tagged", "untagged"}


def test_registry_maps_every_adapter_to_a_python_counterpart() -> None:
    for _entry, adapter in every_adapter():
        assert adapter.python_counterpart in {
            "fastapi-guard",
            "flaskapi-guard",
            "djapi-guard",
            "tornadoapi-guard",
            adapter.package,
        }
        assert adapter.counterpart_rationale
        assert adapter.role


def test_registry_records_the_go_engine_facts() -> None:
    go = REGISTRY.languages["go"]

    assert go.engine.package == "guard-core-go"
    assert go.engine.version == "4.4.1"
    assert go.engine.release_status == "tagged"
    assert go.engine.install == "go get github.com/rennf93/guard-core-go/v4@v4.4.1"
    assert "375 cases" in go.engine.conformance

    assert {adapter.package for adapter in go.adapters} == {
        "nethttp-guard",
        "gin-guard",
        "echo-guard",
        "fiber-guard",
    }
    versions = {adapter.package: adapter.version for adapter in go.adapters}
    assert versions == {
        "nethttp-guard": "1.5.0",
        "gin-guard": "1.5.0",
        "echo-guard": "2.0.0",
        "fiber-guard": "1.5.0",
    }
    for adapter in go.adapters:
        assert adapter.release_status == "tagged"
        assert f"@v{adapter.version}" in adapter.install
        assert "guard-core-go/v4@v4.4." in adapter.install
        assert "guard-core-go/v4/guardcore" in adapter.snippet

    assert go.agent.package == "guard-agent-go"
    assert go.agent.version == "3.2.4"
    assert go.agent.release_status == "tagged"
    assert go.agent.install == "go get github.com/rennf93/guard-agent-go/v3@v3.2.4"


def test_registry_records_the_typescript_engine_facts() -> None:
    ts = REGISTRY.languages["typescript"]

    assert ts.engine.package == "@guardcore/core"
    assert ts.engine.version == "4.4.0"
    assert ts.engine.release_status == "published"

    assert {adapter.package for adapter in ts.adapters} == {
        "@guardcore/express",
        "@guardcore/fastify",
        "@guardcore/hono",
        "@guardcore/nestjs",
    }
    for adapter in ts.adapters:
        assert adapter.version == "4.4.0"
        assert adapter.release_status == "published"
        assert adapter.install.startswith("npm install @guardcore/core")

    assert ts.agent.package == "guardagent"
    assert ts.agent.version == "3.2.4"
    assert ts.agent.release_status == "published"


def test_registry_records_the_php_engine_facts() -> None:
    php = REGISTRY.languages["php"]

    assert php.engine.package == "guard-core-php"
    assert php.engine.version == "4.4.0"
    assert php.engine.release_status == "tagged"
    assert "bin/conformance.php" in php.engine.conformance

    assert {adapter.package for adapter in php.adapters} == {
        "psr15-guard",
        "laravel-guard",
        "symfony-guard",
        "slim-guard",
    }
    versions = {adapter.package: adapter.version for adapter in php.adapters}
    assert versions == {
        "psr15-guard": "1.6.1",
        "laravel-guard": "1.6.0",
        "symfony-guard": "1.6.0",
        "slim-guard": "1.6.0",
    }
    for adapter in php.adapters:
        assert adapter.release_status == "tagged"
        assert adapter.install == f"composer require rennf93/{adapter.package}"

    assert php.agent.package == "guard-agent-php"
    assert php.agent.version == "3.2.4"
    assert php.agent.release_status == "tagged"


def test_registry_records_the_rust_engine_facts() -> None:
    rust = REGISTRY.languages["rust"]

    assert rust.engine.package == "guard-core-rs"
    assert rust.engine.version == "4.4.0"
    assert rust.engine.release_status == "published"
    assert "guard-core-engine" in rust.engine.install
    assert "193 cases" in rust.engine.conformance

    assert {adapter.package for adapter in rust.adapters} == {
        "tower-guard-rs",
        "axum-guard-rs",
        "actix-guard-rs",
        "rocket-guard-rs",
    }
    for adapter in rust.adapters:
        assert adapter.version == "2.0.0"
        assert adapter.release_status == "published"
        assert '"2.0.0"' in adapter.install

    assert rust.agent.package == "guard-agent-rs"
    assert rust.agent.version == "3.2.4"
    assert rust.agent.release_status == "published"


def test_registry_records_the_python_engine_facts() -> None:
    python = REGISTRY.languages["python"]

    assert python.engine.package == "guard-core"
    assert python.engine.version == PYTHON_FAMILY_VERSIONS["guard-core"]
    assert python.engine.release_status == "published"

    versions = {adapter.package: adapter.version for adapter in python.adapters}
    assert versions == {
        package: PYTHON_FAMILY_VERSIONS[package]
        for package in (
            "fastapi-guard",
            "flaskapi-guard",
            "djapi-guard",
            "tornadoapi-guard",
        )
    }

    assert python.agent.package == "guard-agent"
    assert python.agent.version == PYTHON_FAMILY_VERSIONS["guard-agent"]
    assert python.agent.release_status == "published"


def test_conformance_is_per_engine() -> None:
    conformance = REGISTRY.conformance
    synced = docs_module.manifest()["guard-core"]

    assert set(conformance.engines) == {"python", "go", "typescript", "php", "rust"}
    python = conformance.engines["python"]
    assert python.spec_version == synced["conformance_spec_version"]
    assert python.cases == int(synced["conformance_cases"])
    assert python.suites == int(synced["conformance_suites"])
    for port in ("go", "typescript", "php", "rust"):
        vendored = conformance.engines[port]
        assert vendored.spec_version == "4.1.0"
        assert vendored.cases == 375
        assert vendored.suites == 21
        assert vendored.engine_commit == "37b6a132b7df974f0ea014f3100fd90a76e1ebc5"
        assert "xss 22" in vendored.corpus
        assert "ip_control 12" in vendored.corpus
    assert "redis_interop" in conformance.interop
    assert conformance.reference.startswith("guard-core (Python)")


def test_no_sentence_says_every_engine_vendors_the_same_corpus() -> None:
    texts = list(_every_string(ecosystem()))

    assert not [t for t in texts if "every engine vendors" in t]
    assert not [t for t in texts if "every engine is tested against" in t]


def _every_string(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _every_string(item)
    elif isinstance(value, list):
        for item in value:
            yield from _every_string(item)


def test_saas_block_documents_the_ingestion_contract() -> None:
    saas = REGISTRY.saas

    assert saas.base_url == "https://api.guard-core.com"
    assert {
        "POST /api/v1/events",
        "POST /api/v1/metrics",
        "POST /api/v1/status",
    } <= set(saas.endpoints)
    assert saas.headers["X-API-Key"] == "required"
    assert "UNCOMPRESSED" in saas.headers["X-Payload-Signature"]
    assert "uncompressed" in saas.signing
    assert "262144" in saas.limits["max_decompressed_bytes"]
    assert "partial failure" in saas.response_semantics["200"]
    assert "Retry-After" in saas.response_semantics["429"]
    assert "permanent" in saas.response_semantics["400/404/422"]
    assert any("before 3.0.2" in quirk for quirk in saas.known_quirks)


def test_every_adapter_snippet_carries_its_verified_api_name() -> None:
    for _, adapter in every_adapter():
        assert SNIPPET_API_NAMES[adapter.package] in adapter.snippet
        assert adapter.snippet_language


def test_every_agent_snippet_carries_its_verified_api_name() -> None:
    for entry in REGISTRY.languages.values():
        assert AGENT_SNIPPET_NAMES[entry.language] in entry.agent.snippet
        assert entry.agent.semantics
        assert entry.agent.integration


def test_ecosystem_returns_the_registry_dump() -> None:
    assert ecosystem() == REGISTRY.model_dump()


def test_adapter_setup_returns_the_adapter_and_its_engine() -> None:
    result = adapter_setup("go", "gin")

    assert get(result, "adapter", "package") == "gin-guard"
    assert get(result, "adapter", "framework") == "gin"
    assert get(result, "engine", "package") == "guard-core-go"
    assert "guard-core-go/v4@v4.4.1" in text(get(result, "engine", "install"))


def test_adapter_setup_accepts_the_adapter_package_name() -> None:
    result = adapter_setup("typescript", "@guardcore/express")

    assert get(result, "adapter", "package") == "@guardcore/express"


def test_adapter_setup_tolerates_case_and_whitespace() -> None:
    assert (
        get(adapter_setup(" PHP ", "LARAVEL "), "adapter", "package") == "laravel-guard"
    )


def test_adapter_setup_reports_an_unknown_language() -> None:
    result = adapter_setup("haskell", "axum")

    assert "unknown language 'haskell'" in text(get(result, "error"))
    assert "python" in text(get(result, "error"))


def test_adapter_setup_reports_an_unknown_framework() -> None:
    result = adapter_setup("go", "fastapi")

    assert "unknown framework 'fastapi'" in text(get(result, "error"))
    assert "nethttp" in text(get(result, "error"))


def test_wire_agent_returns_the_agent_and_the_ingestion_contract() -> None:
    result = wire_agent("go")

    assert result["language"] == "go"
    assert get(result, "agent", "package") == "guard-agent-go"
    assert get(result, "ingestion", "base_url") == "https://api.guard-core.com"
    assert result["framework_note"] == REGISTRY.languages["go"].agent.integration


def test_wire_agent_with_a_framework_names_the_adapter() -> None:
    result = wire_agent("go", "fiber")

    assert "fiber" in text(get(result, "framework_note"))


def test_wire_agent_for_python_points_at_the_bundled_doc_page() -> None:
    result = wire_agent("python", "fastapi")

    assert "adapters/fastapi.md" in text(get(result, "framework_note"))
    assert "get_doc" in text(get(result, "framework_note"))


def test_wire_agent_reports_an_unknown_language() -> None:
    assert "unknown language 'elixir'" in text(get(wire_agent("elixir"), "error"))


def test_wire_agent_reports_an_unknown_framework() -> None:
    result = wire_agent("rust", "rocket2")

    assert "unknown framework 'rocket2'" in text(get(result, "error"))
    assert "tower" in text(get(result, "error"))


def test_ecosystem_module_exposes_the_registry_for_the_server() -> None:
    assert ecosystem_module.REGISTRY is REGISTRY


def test_the_python_reference_conformance_text_carries_the_synced_corpus_counts() -> (
    None
):
    synced = docs_module.manifest()["guard-core"]
    cases = synced.get("conformance_cases")
    suites = synced.get("conformance_suites")
    spec = synced.get("conformance_spec_version")

    assert cases is not None
    assert suites is not None
    assert spec is not None
    conformance = REGISTRY.languages["python"].engine.conformance
    assert f"spec-{spec} fixture corpus ({cases} cases across {suites} suites)" in (
        conformance
    )
    assert "375" not in conformance
