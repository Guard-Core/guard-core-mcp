---
name: guard-core
description: Use the Guard Core tools whenever the user asks about the Guard security ecosystem (fastapi-guard, guard-core, guard-agent, or any Guard adapter in Go, TypeScript, PHP, Rust or the JVM): validating configs, looking up settings, searching documentation, checking whether a request would be blocked, or choosing and wiring adapters.
---

Pick the tool by the question being asked:

- "Is my config valid" or "why is this setting doing nothing" gives the user's config object to validate_config. It catches unknown keys that pydantic silently ignores, type errors, deprecated fields, and construction-time warnings.
- "What does setting X do", "does a setting for Y exist", "what is the default for Z" go to config_fields.
- "Where is this documented" goes to search_docs; call get_doc with the returned package and path for the full page.
- "Would this request be blocked" goes to check_payload with the method, path, query, headers and body the user supplies. Report is_threat, the matching pattern, and threat_categories. Always state that check_payload runs the detection stage only: IP rules, rate limiting and user-agent checks can still block or allow a request that detection alone scored differently.
- Which package guards a Gin, Fastify, Laravel or Rocket app, and any cross-language survey, goes to ecosystem; follow up with adapter_setup for a chosen language and framework, or wire_agent for telemetry setup.
- Before quoting version-specific behavior, call versions and compare installed against docs_bundled_for. The hosted server runs the latest published releases, not the user's local versions, so say so whenever the user asks about their own installed version.

## Registry

<!-- registry:begin -->
Generated from `guard_core_mcp/ecosystem.py` by `scripts/sync_skill_registry.py`; do not edit by hand.

* guard-core-mcp 2.0.0
* conformance: python spec 5.0.0; go spec 4.1.0; typescript spec 4.1.0; php spec 4.1.0; rust spec 4.1.0; jvm spec 4.1.0
* python: engine `guard-core` 5.0.0 (published); agent `guard-agent` 4.0.0 (published); adapters `fastapi-guard` 9.0.0 (published), `flaskapi-guard` 5.0.0 (published), `djapi-guard` 6.0.0 (published), `tornadoapi-guard` 3.0.0 (published)
* go: engine `guard-core-go` 4.4.1 (tagged); agent `guard-agent-go` 3.2.4 (tagged); adapters `nethttp-guard` 1.5.0 (tagged), `gin-guard` 1.5.0 (tagged), `echo-guard` 2.0.0 (tagged), `fiber-guard` 1.5.0 (tagged)
* typescript: engine `@guardcore/core` 4.4.0 (published); agent `guardagent` 3.2.4 (published); adapters `@guardcore/express` 4.4.0 (published), `@guardcore/fastify` 4.4.0 (published), `@guardcore/hono` 4.4.0 (published), `@guardcore/nestjs` 4.4.0 (published)
* php: engine `guard-core-php` 4.4.0 (tagged); agent `guard-agent-php` 3.2.4 (tagged); adapters `psr15-guard` 1.6.1 (tagged), `laravel-guard` 1.6.0 (tagged), `symfony-guard` 1.6.0 (tagged), `slim-guard` 1.6.0 (tagged)
* rust: engine `guard-core-rs` 4.4.0 (published); agent `guard-agent-rs` 3.2.4 (published); adapters `tower-guard-rs` 2.0.0 (published), `axum-guard-rs` 2.0.0 (published), `actix-guard-rs` 2.0.0 (published), `rocket-guard-rs` 2.0.0 (published)
* jvm: engine `guard-core-jvm` 4.4.0 (published); agent `guard-agent-jvm` 3.2.4 (published); adapters `ktor-guard` 1.1.1 (published), `spring-boot-guard` 1.3.0 (published)
<!-- registry:end -->
