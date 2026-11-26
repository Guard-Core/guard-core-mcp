---

title: Release Notes - Guard Core MCP
description: Release notes for Guard Core MCP, detailing new features, improvements, and bug fixes
keywords: release notes, guard core mcp, mcp server, model context protocol
---

Release Notes
=============

___

Unreleased
----------

- **Fixed** - **The vendored fastapi-guard, guard-core and guard-agent pages are re-synced from the 5.0.0 candidates.** The bundled `fastapi-guard/api/ipinfo-manager.md` still showed the pre-5.0.0 geo example that raises `GeoDatabaseLoadError` against guard-core 5.0.0, so `tests/test_markdown_python_blocks.py` failed. `scripts/sync_docs.py --check-drift` re-vendored 15 changed and 1 new fastapi-guard page, 11 guard-core pages and 3 guard-agent pages, and the `ecosystem` tool now reports the 923 cases across 29 suites of the current guard-core corpus index. The guard-core-ts pages are unchanged.
- **Added** - **The hosted server refuses the access tokens of an ended grant (release note, behavior change).** When `GUARD_CORE_MCP_REVOCATIONS_URL` and `GUARD_CORE_MCP_REVOCATIONS_TOKEN` are both set, a background task polls that endpoint every `GUARD_CORE_MCP_REVOCATIONS_INTERVAL` seconds (default 30, minimum 5) for the list of ended grants and replaces its in-memory list when an answer passes the schema check. A token whose subject and client (or whose subject alone, for a deleted account) is listed with `iat <= revoked_at` is refused with the existing 401 and `WWW-Authenticate` header, so a disconnected client's or deleted account's tokens stop working within the interval instead of at their `exp`. The list holds only SHA-256 hashes, and the request path does one dict lookup and two hashes and no network call. A failed poll (connection error, non-200, bad JSON, wrong schema) keeps the last good list, logs one line at the first failure of an outage and one at recovery. Each poll has a total budget of 10 seconds for connect, headers and body together; a poll that runs out of it counts as a failed poll. With either variable unset, polling is off (one line at start) and tokens are verified as before. A token without `iat` or `client_id` is now refused; the guard-core SaaS sets both. The mcprush header path is unchanged.
- **Added** - **The hand-written knowledge corpus covers the JVM family.** `search_docs` and `get_doc` now serve one page each for guard-core-jvm, guard-agent-jvm, ktor-guard and spring-boot-guard (Maven coordinates and versions from the Gradle files, install snippets from the READMEs, configuration names from the code), and `versions` lists them under `knowledge_bundled_for`. The bundled `SKILL.md` states the registry's engine versions, release status and conformance specs, and the versions and release statuses in both shipped `SKILL.md` files live in a block generated from `ecosystem.py` by `scripts/sync_skill_registry.py`, checked by the docs workflow and by a test. The unknown-language error of `adapter_setup` and `wire_agent` now names the `java` and `kotlin` aliases of `jvm`, and the unknown-framework error names the package names it also accepts.
- **Added** - **The `ecosystem`, `adapter_setup` and `wire_agent` tools cover the JVM family (release note, behavior change).** `language="jvm"` now answers with guard-core-jvm 4.4.0 (the `guard-core` facade and the `guard-core-engine` artifact on Maven Central), the ktor-guard 1.1.1 and spring-boot-guard 1.3.0 adapters with their README snippets, and guard-agent-jvm 3.2.4. The versions are the ones Maven Central lists. The `conformance` block gains a `jvm` entry with the spec-4.1.0 corpus the port vendors (375 cases across 21 suites), and the `ecosystem` result holds six languages. The JVM family has two adapters, not four. The `language` argument of `adapter_setup` and `wire_agent` also accepts `java` and `kotlin` as `jvm`.
- **Changed** - **The Python reference's `engine_commit` in the `ecosystem` conformance block is the commit of the release tag `v<version>`.** `scripts/sync_docs.py` resolves the tag with a read-only `git ls-remote` against the guard-core remote at sync time and writes the commit into `manifest.json` as `conformance_engine_commit`. It stops with an error that names the tag when the tag does not exist, so a working tree head is never recorded. Until the tag exists the field stays null. The docs drift check (`make check-docs-drift` and the CI `docs-drift` step) runs `scripts/sync_docs.py --check-drift`, which does not resolve the tag and keeps the bundled commit, so a bumped master with no tag yet is not drift.
- **Changed** - **The `ecosystem` tool reports conformance per engine (release note, behavior change).** The `conformance` block no longer says every engine vendors the spec-4.1.0 corpus. It now holds `engines`, keyed by language, each with `spec_version`, `cases`, `suites`, `engine_commit` and `corpus`: Python's counts (spec 5.0.0, read from the synced corpus index) and the Go, TypeScript, PHP and Rust ports, which still vendor spec 4.1.0 (375 cases across 21 suites). The top-level `spec_version`, `cases`, `suites`, `engine_commit` and `corpus` fields moved into those entries.
- **Fixed** - **The `ecosystem` tool quotes the Python reference engine's conformance counts from the synced corpus index.** The text said "375 cases across 21 suites" for the reference implementation, a number that no code read from anywhere. `scripts/sync_docs.py` now reads `specs/fixtures/cases/index.json` of the sibling guard-core checkout and writes the case count, suite count and spec version into the bundled `manifest.json`, and the registry builds that sentence from there, so a re-sync keeps it true. The ports' entries still describe the frozen spec-4.1.0 corpus they vendor.
- **Fixed** - **The hosted image's base is `python:3.14-slim` digest 9aaa474097d0 and its runtime stage upgrades only `zlib1g`.** The older base carried `apt` 3.0.3 (CVE-2026-109518) and `zlib1g` `+b1` (CVE-2026-76844, CVE-2026-85091, CVE-2026-27171); the new digest fixes apt and the runtime stage runs `apt-get install --only-upgrade zlib1g`, then fails the build unless the installed version is at least `1:1.3.dfsg+really1.3.1-1+deb13u1`. Drop the line once the base ships that version.
- **Fixed** - **The `hosted` extra's `guard-core` floor is `>=5.0.0,<6`.** The hosted server runs against the guard-core 5.0.0 engine, so the extra no longer admits 4.4.x. The lock follows the floor once guard-core 5.0.0 is published.

- **Fixed** - **The published `ghcr.io/guard-core/guard-core-mcp` image carries no fixable advisory.** `Dockerfile.hosted` is now two stages: the builder holds uv and runs `uv sync --locked`, and the runtime stage copies only the application and its virtualenv, so the image no longer ships `uv` and `uvx` (rustls 0.23.45) or pip with the `certifi`, `msgpack`, `setuptools` and `urllib3` it vendored (nothing at runtime installs a package). The 14 advisories the published image carried (rustls, setuptools, urllib3, msgpack, certifi, opentelemetry-api) are gone from the rebuilt image: Trivy 0.74.0 reports 0 fixable advisories, none suppressed. The base images are pinned by digest, Dependabot now watches them weekly with the same 7-day cooldown, and `docksec.yml` starts the built image, initializes it and lists its nine tools over both streamable-http (with a signed bearer token) and stdio (`.github/scripts/smoke_image.py`).

- **Fixed** - **Every shipped dependency declares a lower bound with no known advisory.** The declared floors are now `cryptography>=50.0.0`, `pydantic>=2.12.0`, `pyjwt[crypto]>=2.15.0`, `starlette>=1.3.1` (the first release with no advisory; it was `>=0.35.0`) and `uvicorn>=0.30.0`, and the `hosted` extra declares `fastapi-guard>=8.1.2`, `guard-agent>=3.2.4` and `guard-core>=4.4.0` (none had a lower bound; the security-relevant ones are the first releases with no advisory). An install pinned below `cryptography` 50.0.0, `pyjwt` 2.15.0 or `starlette` 1.3.1 must move up: those releases carry open advisories. The suite passes with every direct dependency at its floor (Starlette 1.3.1, anyio 4.14.2, the last release before 4.15.0 turns `anyio.abc.BlockingPortal` into a deprecated alias that Starlette's test client touches) on Python 3.10 and 3.11.

- **Fixed** - **Dependency floor and lock moved past every known advisory.** The declared floor is now `mcp>=2.2.0` (was `>=2`), the first release with no advisory against it. The lock moves `nltk` to 3.10.4 and `virtualenv` to 21.14.13. A new CVE gate (`cve-scan.yml`, run on every pull request, push, daily and before a release) fails on any open advisory in the lock, in the declared dependency floors and in the published image, and every workflow action and tool install is pinned to a commit or version.

- **Fixed** - **The vendored fastapi-guard, guard-core and guard-agent pages show the plain `SecurityConfig.model_dump_json()` and `model_json_schema()` calls, the `TransportProtocol.get_stats` example, and the measured performance numbers again.** The corpus is re-synced from the fixed pages (`scripts/sync_docs.py`): `SecurityConfig` now dumps to JSON and describes itself with a JSON schema, `TransportProtocol` declares `get_stats` and the example matches, and the latency, memory, import, ban store and multipart upload numbers are the ones measured on guard-core 5.0.0 with the command next to each.

- **Fixed** - **The vendored docs corpus is re-synced with the fixed fastapi-guard, guard-core and guard-agent pages, and a test keeps every Python block true.** `tests/test_markdown_python_blocks.py` parses every Python block of the README, `docs/` and the vendored docs, runs the blocks of each file one after another in a sandbox with no network (under one running event loop for a page that awaits), and checks every guard-core, fastapi-guard, guard-agent and guard-core-mcp import, call, keyword and attribute against the installed objects, plus the signature and model listings and every default the pages state for `SecurityConfig`. The mirrored pages were fixed upstream (the `docs/tools.md` listings of this server were already valid) and re-vendored with `scripts/sync_docs.py`: examples that the 5.0.0 engine rejects (keywords that do not exist, country decorators and return monitors without their geo source and response body scanning, patterns the ReDoS validator refuses), the 18-check pipeline catalogue, the detection engine and telemetry constants, and the stale defaults are corrected in the corpus that `search_docs` and `get_doc` serve.

- **Fixed** - The Python agent snippet served by `adapter_setup` and `wire_agent` no longer ends in an undefined return annotation or calls `SecurityMiddleware.configure_cors`, which fastapi-guard removed, and a test now executes every served Python snippet.

- **Added** - **`validate_config` returns each guard-core problem with its machine-readable kind.** A new `construction_problems` list pairs every construction warning with the `kinds` guard-core attaches to its log record (each a `kind` and a `subject`), so a client can branch on `config.unknown_field` or `trusted_proxies.prefix_zero` instead of parsing the message. `construction_warnings` is unchanged (release note, behavior change).

- **Fixed** - **The ecosystem registry lists the Python family at its 5.0.0 release versions.** `ecosystem`, `adapter_setup` and `wire_agent` answered with guard-core 4.4.0, guard-agent 3.2.4 and fastapi-guard 8.1.2; they now report guard-core 5.0.0, fastapi-guard 9.0.0, flaskapi-guard 5.0.0, djapi-guard 6.0.0, tornadoapi-guard 3.0.0 and guard-agent 4.0.0, read from one table in `guard_core_mcp/ecosystem.py` that the tests and the documented `versions` example are checked against. The other languages stay at their published versions (release note, behavior change).

- **Fixed** - **`check_payload` no longer makes guard-core log a body-reader warning on every call.** The synthetic request now declares `read_body_prefix_until_idle`, so guard-core stops warning that the request has no bounded body reader.

- **Fixed** - **`plugin/plugin.json` carries the package version.** It said 0.1.0 while the package was 2.0.0; `make bump-version` now keeps it in step and a test fails when they differ. The package import of the three Guard libraries uses one loader per package with a literal module name, so the semgrep suppression comment is gone.

___

v1.7.1 (2026-10-29)
-------------------

validate_config on guard-core 5.0.0, hardened images and patched dependencies (v1.7.1)
--------------------------------------------------------------------------------------

- **Fixed** - `validate_config` and its tests now hold on guard-core 4.4.0 and 5.0.0. 5.0.0 logs one notice for the changed defaults a configuration leaves unset (`ban_on_hostile_signals`, `fail_on_misconfiguration`, `rate_limit` and the Redis connection fields, among others), and `validate_config` reports it under `construction_warnings`. The notice is informational and not a misconfiguration: `valid` stays true. Its restore values bring back the pre-5.0.0 behavior and are for a user who wants that, and setting the listed fields explicitly acknowledges the notice and silences it. The tool description and the tools page say so.
- **Fixed** - The hosted bearer check no longer blocks the event loop on a JWKS fetch: a token whose signing key is not in the cached key set is verified on a worker thread, and after a miss an unknown `kid` is not refetched for 30 seconds, so a burst of tokens with random key ids cannot stall the server or hammer the issuer's JWKS endpoint. A token with a cached key is verified as before.
- **Fixed** - The served Python agent snippet (`wire_agent` for Python) no longer calls `SecurityMiddleware.configure_cors(app, security_config)`, which fastapi-guard 6.0.0 removed, so pasting it raised `AttributeError`. The middleware applies CORS from the configuration (`enable_cors`), as the fastapi-guard 6.0.0 release notes document. A test now executes every served Python snippet.
- **Fixed** - The served TypeScript agent snippet (`wire_agent` for TypeScript, and the guard-agent-ts knowledge page) builds the agent with `new GuardAgent({...})`, because guardagent 3.2.4 exports `AgentConfig` as a type only and `AgentConfig.create(...)` fails at runtime, and its event carries the fields the agent requires (`timestamp`, `eventType`, `ipAddress`) instead of an unrecognised `kind` and `payload` pair that the agent dropped. The served PHP agent snippet sets the `timestamp` guard-agent-php 3.2.4 requires, since an event without one was dropped.
- **Fixed** - The guard-core-app knowledge page no longer says the Python agent signs after compression without qualification: that defect existed in guard-agent 3.0.0 and 3.0.1 and is fixed as of 3.0.2, where the transport signs the uncompressed body, so the page now says so and advises pinning 3.0.2 or newer before requiring signed payloads.
- **Fixed** - The guard-core-app knowledge page now names the per-route rate limits of the telemetry router (120 requests per 60 s on `/events` and `/events/encrypted`, 60 on `/metrics`, 30 on `POST /status`) next to its ingestion token buckets.
- **Fixed** - The ecosystem registry and the hand-written knowledge corpus are re-synced to the shipped 4.4 engines and 3.2.4 agents (#105, #106).
- **Fixed** - The hosted image builds on Python 3.14 (#107), runs as a non-root user and is scanned in CI (#102, #103), and the compose test path imports the package and finds its scripts (#101).
- **Fixed** - The docs workflow runs on Python 3.14 (#92) and the Context7 library refresh uses its new id (#89).
- **Changed** - Dependencies with published advisories or newer patch releases move: aiohttp 3.14.4, nltk 3.10.4, certifi 2026.10.19, virtualenv, opentelemetry-api and filelock 4.2.1 (#90, #98, #108, #109, #112, #113). The dev tools that need filelock 4.2.1 run on Python 3.11; the test matrix still covers 3.10 to 3.14.
- **Changed** - The vendored docs are re-synced after the guard-core-ts API page refresh (#97).
- **Docs** - Governance, maintainers and support files (#94), one MCPRush badge next to the Glama card (#91, #93), the issue template points at #dev-python (#95), and CLAUDE.md and AGENTS.md follow the ecosystem registry (#104).
- **CI** - The workflows get a read-only default token and a same-repo check on the registry publish (#100), CodeQL scans the workflows and every language in one job (#96), and dependabot runs every update on Monday 02:00 UTC with the action updates grouped into one weekly PR (#111, #114, #115).

___

v1.7.0 (2026-10-18)
-------------------

Server card from the running version, Context7 refresh and directory badges (v1.7.0)
------------------------------------------------------------------------------------

- **Added** - Hosted mode serves `/.well-known/mcp/server-card.json` itself, with `serverInfo.version` taken from the running package, so the card no longer goes stale between releases (#87).
- **Added** - Every published release asks Context7 to re-index the server's docs; the job needs the `CONTEXT7_API_KEY` repository secret and skips with a notice without it (#87).
- **Changed** - Unauthenticated POSTs to `/.well-known/oauth-protected-resource` and the server card now get a 401 instead of passing the auth middleware (#87).
- **Changed** - The vendored docs and the lockfile move to fastapi-guard 8.1.2, so the hosted tools and the docs answer from the same release (#87).
- **Fixed** - The MCP Registry publish runs only after the version is on PyPI, since the registry validates the PyPI package (#81).
- **Docs** - The README carries a badge for every directory the server is listed on (Smithery, the MCP Registry, Context7, MCPRush, the ChatGPT app, AI Agents Listing) and a single Glama card, with no underlined gaps between badges (#83, #84, #85, #86).

___

v1.6.0 (2026-10-16)
-------------------

Clearer tool definitions, patched dependencies and the Guard 4.4.0 family (v1.6.0)
----------------------------------------------------------------------------------

- **Changed** - Tool definitions are clearer for MCP clients and registries (descriptions and parameter documentation), with registry metadata in server.json, PyPI keywords, Glama badges and the glama.json server claim (#75, #77).
- **Changed** - The lockfile moves the Guard libraries to guard-core 4.4.0, fastapi-guard 8.1.1 and guard-agent 3.2.4, the 2026-10-15 lockstep release, so the tools answer from the current API surface when the server runs in its own environment.
- **Fixed** - Dependencies with published advisories move to patched versions: urllib3, pyjwt, virtualenv and multidict (#74).
- **Changed** - `make bump-version` keeps server.json in step with the package version (#69), and the registry record points at the PyPI package (#67, #68).
- **Docs** - The docs site_url drops /latest/ so canonical URLs resolve (#72).

___

v1.5.0 (2026-10-11)
-------------------

McPrush proxy credential for hosted mode
----------------------------------------

- **Added** - `MCPRUSH_TOKEN`: hosted mode accepts a matching `x-mcprush-token` header as an alternative to the OAuth bearer, so the mcprush marketplace proxy passes its endpoint check (401 anonymous, 200 with the header); unset keeps pure OAuth behavior.

___

v1.4.5 (2026-10-08)
-------------------

TITLE (v1.4.5)
--------------

CONTENT

___

v1.4.4 (2026-10-08)
-------------------

TITLE (v1.4.4)
--------------

CONTENT

___

v1.4.3 (2026-10-08)
-------------------

Guard-Core org migration
------------------------

Metadata release: PyPI project URLs, the docs canonical domain, and all repository links moved to the Guard-Core org. No code changes.

___

v1.4.2 (2026-10-07)
-------------------

The org-move docs refresh: the vendored documentation and its sources follow the Python family to the Guard-Core org (v1.4.2)
----------------------------------------------------------------------------------------------------------------------------

- **Changed** - The vendored `_docs` and its sync sources point at the Guard-Core org: `scripts/sync_docs.py` and the manifest now read the moved repos' Pages sites at `guard-core.github.io` (guard-core 4.3.1, guard-agent 3.2.1, fastapi-guard 8.0.2), with `guard-core-ts` staying on the legacy namespace until it transfers (#44, #45).
- **Changed** - CI publishes to PyPI via OIDC trusted publishing (`pypa/gh-action-pypi-publish`, `environment: pypi`) instead of twine tokens, matching the PyPI trusted-publisher configuration; the release job now runs in the `pypi` environment.
- **Fixed** - The `guard-core-ts` clone URL in CI keeps pointing at `rennf93/guard-core-ts` until the TypeScript wave moves, unbreaking the docs-drift gate.

___

v1.4.1 (2026-10-07)
-------------------

The plugin polish release: the hosted Docker image build fix, the official plugin icon set, and the CI action bumps (v1.4.1)
---------------------------------------------------------------------------------------------------------------------------

- **Fixed** - The hosted Docker image installs the package only after its source is present, unbreaking the image build that reached for the package before the sources landed (cbd97c4).
- **Changed** - The plugin package ships the official Guard Core logo instead of the placeholder, plus a 256px palette-optimized composer icon for the ChatGPT directory (d0d9d9f, 335e755).
- **Changed** - The vendored `_docs` re-sync with the upstream repos (guard-core 4.3.1, guard-agent 3.2.1, fastapi-guard 8.0.2, guard-core-ts 4.3.1) via `scripts/sync_docs.py`, so the served documentation reflects the current family releases.
- **Changed** - CI action bumps: docker/build-push-action 6 -> 7, docker/setup-buildx-action 3 -> 4, docker/login-action 3 -> 4, github/codeql-action 4.38.1 -> 4.38.2 (#38, #39, #40, #41).

___

v1.4.0 (2026-10-02)
-------------------

Guard Core for ChatGPT: the hosted plugin release (v1.4.0)
----------------------------------------------------------

- **Added** - Hosted streamable-http serving of the same nine tools: `guard_core_mcp/hosting.py` wraps the MCP app in a pure-ASGI RS256 bearer-auth middleware (PyJWKClient URL mode, or an inline JWKS for tests and air-gapped runs), serves the RFC 9728 protected-resource metadata with a discovery hint on every 401, and adds CORS; the new `guard-core-mcp-http` entry point runs it under uvicorn configured by the `GUARD_CORE_MCP_*` environment variables.
- **Added** - The `hosted` extra installs guard-core, fastapi-guard and guard-agent, so the hosted `versions`, `validate_config` and `check_payload` answers run the lockfile-pinned latest releases; `Dockerfile.hosted` packages it as a non-root container and the `release-docker` workflow publishes `ghcr.io/rennf93/guard-core-mcp` images on release.
- **Added** - `plugin/` packages the ChatGPT directory submission: `plugin.json` with the `com.openai` presentation metadata (privacy policy, terms, brand color, default prompts), `mcp.json` pointing at `https://mcp.guard-core.com/mcp`, a `skills/guard-core/SKILL.md` tool-selection skill, and generated icon assets.
- **Added** - `docs/chatgpt-plugin.md` documents the architecture (ChatGPT signs in with a guard-core account through the api.guard-core.com OAuth 2.1 authorization server, then talks to the resource server at mcp.guard-core.com), the developer-mode test loop, local development against a local API, and the pre-submission checklist; the e2e suite drives the real HTTP server with throwaway RSA keys, including a full initialize/list/call session.

___

v1.3.0 (2026-09-27)
-------------------

The parity train closeout: the registry reflects the shipped 4.2.0/3.1.0 ecosystem (v1.3.0)
--------------------------------------------------------------------------------------------

- **Changed** - The `ecosystem` registry records the released 4.2.0 parity train for every engine: guard-core 4.2.0 (PyPI, head `45b16088` recorded in the conformance block), guard-core-go v4.2.0 (tag `fdf15562`, Go module proxy), guard-core-php 4.2.0 (Packagist, head `388d4d1e`), @guardcore/core 4.2.0 (all five npm packages, head `72348cb4`), and guard-core-rs/guard-core-engine 4.2.0 (crates.io, head `84ba8907`).
- **Changed** - The conformance block tracks the 4.2.0 corpus truthfully: spec 4.1.0, 219 cases across 17 suites (the 12 detect suites, 184 cases, plus the 5 new pipeline suites - ip_control 12, rate_limits 5, detection_response 8, headers_cors 7, behavior_rules 3), and the interop line moves from 82/82 to 106/106 (the exempt_ips phases included).
- **Changed** - Every adapter pin moves to its released 1.2.0/4.2.0 version: the Go adapters (nethttp-guard, gin-guard, echo-guard, fiber-guard) v1.2.0 over guard-core-go v4.2.0, the PHP adapters v1.2.0 over guard-core-php ^4.2.0, the Rust adapters 1.2.0 over guard-core-engine 4.2.0 on crates.io, and the TypeScript packages (@guardcore/express, fastify, hono, nestjs) 4.2.0. The Python adapters are unchanged (fastapi-guard 8.0.2, flaskapi-guard 4.3.2, djapi-guard 4.3.2, tornadoapi-guard 1.0.0).
- **Changed** - The telemetry agent pins move to 3.1.0 across all five languages (guard-agent on PyPI, guardagent on npm, guard-agent-go, guard-agent-php on Packagist, guard-agent-rs on crates.io); the semantics lines record the 3.1.0 agent feature-parity surface (dynamic-rules polling with local rate limiters and auto-ban, sensitive-header redaction, optional AES-256-GCM encrypted ingest) and the pre-3.0.2 compressed-signature quirk note is kept.
- **Changed** - The guard-core-rs registry and knowledge entries carry the honest known gaps (behavior-rule storage is in-memory only with no Redis-backed distributed mode, and the route ip_blacklist-before-ip_whitelist evaluation order diverges from the reference), both documented in the port's docs/configuration.md.
- **Changed** - The hand-written `_knowledge` corpus re-syncs to those releases (guard-core-go/php/rs 4.2.0 with the spec-4.1.0 corpus, the four agents at 3.1.0) and the vendored `_docs` re-syncs to guard-core 4.2.0, guard-agent 3.1.0, fastapi-guard 8.0.2 and guard-core-ts 4.2.0 via `scripts/sync_docs.py`.
- **Changed** - `uv.lock` moves guard-core to 4.2.0 and guard-agent to 3.1.0; version 1.3.0 closes out the 4.2.0/3.1.0 parity release train this server documents.

___

v1.2.0 (2026-09-26)
-------------------

Full-ecosystem refresh to the guard-core 4.1.0 train (v1.2.0)
-------------------------------------------------------------

- **Changed** - The `ecosystem` registry records the released 4.1.0 train for every engine: guard-core 4.1.0 (PyPI, engine commit `0122af02` in the conformance block), guard-core-go v4.1.0 (module path `github.com/rennf93/guard-core-go/v4`, Go module proxy verified), guard-core-php v4.1.0 (now on Packagist, so the VCS repository workaround is gone), @guardcore/core 4.1.0, and guard-core-rs/guard-core-engine 4.1.0 (crates.io).
- **Changed** - Every adapter pin moves to its released version: fastapi-guard 8.0.2, flaskapi-guard 4.3.2, djapi-guard 4.3.2 (the PyPI name is `djapi-guard`; the registry had carried the non-existent `djangoapi-guard`), tornadoapi-guard unchanged at 1.0.0, the Go adapters (nethttp-guard, gin-guard, echo-guard, fiber-guard) v1.1.0, the PHP adapters (psr15-guard, laravel-guard, symfony-guard, slim-guard) v1.1.0, the Rust adapters (tower-guard-rs, axum-guard-rs, actix-guard-rs, rocket-guard-rs) 1.1.0 on crates.io, and the TypeScript packages (@guardcore/express, fastify, hono, nestjs) 4.1.0.
- **Changed** - The telemetry agent pins move to 3.0.2 across all five languages: guard-agent (PyPI), guardagent (npm), guard-agent-go (tagged v3.0.2, module path `/v3`), guard-agent-php (Packagist) and guard-agent-rs (crates.io). The saas `known_quirks` entry now says the Python compressed-signature defect is fixed as of guard-agent 3.0.2 (releases before 3.0.2 signed the compressed wire bytes), and the agent notes point operators at pinning >=3.0.2 before enabling `require_signed_payloads`.
- **Changed** - The hand-written `_knowledge` corpus re-syncs its install lines, tags and registry states to those releases (guard-core-go `/v4` module path and spec-4.0.3 corpus, guard-core-php on Packagist, guard-core-rs crates.io publication with the facade re-exporting `detect`/`compiler`, the four agents' 3.0.2 tags, guard-core-app 2026.09.24).
- **Changed** - `scripts/sync_docs.py` resolves each vendored repo under both layouts: the CI sibling clones (`../<package>`) and the local ecosystem checkout nested under per-language directories, siblings winning; the vendored `_docs` re-syncs to guard-core 4.1.0, fastapi-guard 8.0.2, guard-agent 3.0.2 and guard-core-ts 4.1.0.
- **Changed** - `uv.lock` moves guard-core to 4.1.0, fastapi-guard to 8.0.2 and guard-agent to 3.0.2; version 1.2.0 marks the full-ecosystem 4.1.0 refresh this server documents.

___

v1.1.1 (2026-09-23)
-------------------

Full Guard ecosystem coverage across five languages, re-synced to guard-core 4.0.4 and guard-agent 3.0.1 (v1.1.1)
------------------------------------------------------------------------------------------------------------------

- **Added** - The `ecosystem` tool returns the full registry matrix: five languages (python, go, typescript, php, rust), each with its engine package (install command, version, release status, conformance status), four framework adapters with quick-start snippets verified verbatim against the sibling repos' READMEs and a mapping to the Python adapter they mirror, and the telemetry agent with its delivery semantics; the `saas` block documents the guard-core-app ingestion contract (endpoints, headers, uncompressed-body HMAC signing, the 262144-byte decompressed limit, and the 200/429/413/400/404/422 response semantics).
- **Added** - The `adapter_setup(language, framework)` tool returns the install command and a verified minimal middleware integration for one adapter of one language, plus the engine install and conformance status it depends on.
- **Added** - The `wire_agent(language, framework=None)` tool returns how to set up the telemetry agent for a language: package, install, release status, quick-start snippet, buffer/flush/overflow/retry semantics, adapter integration notes, and the full ingestion contract; the python framework variants point at the bundled guard-agent doc pages, and it surfaces the known guard-agent compressed-signature quirk.
- **Added** - A hand-written knowledge corpus under `guard_core_mcp/_knowledge/`: one entry each for guard-core-go, guard-core-php, guard-core-rs, guard-agent-go, guard-agent-ts, guard-agent-rs, guard-agent-php and the guard-core-app ingestion contract, covering install, setup, semantics and footguns verified against each repo; `search_docs` and `get_doc` search and cite it, and `versions` reports it under `knowledge_bundled_for`.
- **Changed** - The bundled docs corpus gains guard-core-ts 1.0.0 (the Astro Starlight site, 104 pages); `scripts/sync_docs.py` now also reads package.json versions, vendors .mdx alongside .md, and supports per-repo docs subdirectories, and the docs-drift CI job clones guard-core-ts.
- **Changed** - The `ecosystem` registry pins the frozen spec-4.0.3 corpus (184 cases across 12 suites, engine commit `436d6f72`): the new `binary_bodies` suite is included in the suite breakdown, the Python engine entry moves to 4.0.4, the agent entry to 3.0.1, and the interop block adds the 24/24 Redis-free binary-body detect vectors per engine port.
- **Fixed** - The Rust engine's conformance entry no longer describes the pre-implementation xfail state (39/124); it records the current 184/184 drift-gated result.
- **Changed** - The vendored `_docs` manifest moves to guard-core 4.0.4 and guard-agent 3.0.1, and the guard-core release notes carry the 4.0.4 section (SQLi comment-terminator binary gate, console-safe detection logs, depth-capped display redaction).

___

v1.0.2 (2026-09-12)
-------------------

Vendored docs re-synced to guard-core 4.0.2 (v1.0.2)
----------------------------------------------------

- **Changed** - Vendored `_docs` re-synced to the guard-core 4.0.2 tree: the release notes carry the 4.0.2 section (bounded built-in pattern matchers, the ReDoS validator hardening with the load-scaled verdict deadline, the anomaly variance skip, and the CI/test instrumentation notes), and `configuration/detection-tuning.md` replaces the fixed 40-second budget wording with the load-scaled budget and documents the nested-unbounded-quantifier refusal with the linear rewrite for path-validator shapes.
- **Changed** - `uv.lock` moves guard-core to 4.0.2.

___

v1.0.1 (2026-09-05)
-------------------

Vendored docs re-synced to guard-core 4.0.1 (v1.0.1)
----------------------------------------------------

- **Changed** - Vendored `_docs` re-synced to the guard-core 4.0.1 tree: `api/utilities.md` gains the public `redact_blob_for_display` and `redact_url_for_display` helpers with their documented limits, `api/handlers.md` documents `ban_ip` returning a bool that is False when the self-DoS guard refuses a ban, `configuration/detection-tuning.md` states the 40 second reach-probe budget and the host-normalized timing, and the release notes carry the 4.0.1 section. The fastapi-guard corpus picks up the tutorial snippet formatting fix from fastapi-guard PR #134.
- **Changed** - `uv.lock` moves guard-core to 4.0.1.

___

v1.0.0 (2026-09-04)
-------------------

Vendored docs re-synced to guard-core 4.0.0, guard-agent 3.0.0 and fastapi-guard 8.0.0 (v1.0.0)
-----------------------------------------------------------------------------------------------

- **Changed** - Vendored `_docs` re-synced from the sibling repos at the trees that ship as guard-core 4.0.0, guard-agent 3.0.0 and fastapi-guard 8.0.0. The guard-core corpus now describes grammar-based secret redaction across every log line, telemetry event, on_block payload, span, metric and Redis key name, the per-context detection matrix with every disclosed miss and false positive named, the single telemetry contract (`pattern_matched`, `metadata.category`, `handler_name`, decorator events through the bus), the `log_sensitive_headers`, `log_sensitive_params` and `log_sensitive_body_fields` knobs, the deprecation of unconfigured (legacy) detection, and the breaking changes an operator must read before upgrading: `excluded_detection_headers` no longer silences a header, `require_headers` enforces non-sentinel values, the endpoint rate-limit Redis key hashes the path segment, `detect_pattern_match` returns a redacted pattern source, and `SecurityConfig` validation errors no longer echo the rejected input value (so `validate_config` answers name the field and the reason without the value). The guard-agent corpus describes header sanitisation at ingest and egress, the buffer that no longer loses events on a failed send, overflow or cancellation, and the async requeue protocol; the fastapi-guard corpus describes the 8.0.0 lockstep.
- **Changed** - Version 1.0.0: the major follows the guard-core 4.0.0, guard-agent 3.0.0 and fastapi-guard 8.0.0 majors this server documents. The `uv.lock` bump to those releases and the re-captured `versions` examples land once the three packages are on PyPI.

___

v0.1.12 (2026-09-01)
--------------------

Vendored docs re-synced to guard-core 3.17.0 and guard-agent 2.10.0, both locked (v0.1.12)
------------------------------------------------------------------------------------------

- **Changed** - Vendored `_docs` re-synced from the sibling repos: guard-core 3.17.0, guard-agent 2.10.0, fastapi-guard 7.8.2 (unchanged). This picks up guard-core 3.17.0's release-notes entry: dynamic rules now persist a last-known snapshot on every successful apply (Redis whenever a redis handler is present, plus an opt-in JSON file behind the new `dynamic_rules_cache_path` field) and hydrate it once at startup before the update loop starts, so a process restarted during a SaaS outage comes up with the last applied rules instead of base config; expired, malformed, or newer-schema snapshots are discarded with an error logged. The sync also carries the matching `dynamic_rules_cache_path` row in the vendored `configuration/security-config.md` reference, and guard-agent 2.10.0's release-notes entry: every `guard_agent` log line now carries an origin prefix (`[guard_agent.client] ...`), `setup_agent_logging` gained a JSON format and optional file sink, and the automatic setup run by the handler constructors is non-destructive to host logging configuration.
- **Changed** - `uv.lock` now resolves guard-core 3.17.0 and guard-agent 2.10.0 from PyPI (`uv lock --refresh --upgrade-package guard-core --upgrade-package guard-agent`; `--refresh` mattered again, the uv index lagged the fresh guard-core publish by a minute). No other dependency, including `mcp`, moved. No behavior changes to the server itself: `dynamic_rules_cache_path` is a new optional `SecurityConfig` field, so `validate_config` accepts it as a known field out of the box, and guard-core 3.17.0 introduces no new construction-time warnings for `validate_config` to surface. The worked `versions` examples in the docs are re-captured from this build.
- **Changed** - guard-core 3.17.0 also un-deprecated `ipinfo_token` and `ipinfo_db_path`: they were never meant to be deprecated. `validate_config`'s `deprecated` report no longer carries an entry for either field, where a 0.1.11 install reported one for `ipinfo_token` (and would have for `ipinfo_db_path`) on the same config. This is the one user-visible change to `validate_config`'s output in this release.
- **Changed** - pytest now runs with `filterwarnings = ["error"]`, so any warning fails the suite instead of passing silently.

___

v0.1.11 (2026-09-01)
--------------------

Vendored docs re-synced to guard-core 3.16.0, guard-core locked at 3.16.0 (v0.1.11)
-----------------------------------------------------------------------------------

- **Changed** - Vendored `_docs` re-synced from the sibling repos: guard-core 3.16.0, fastapi-guard 7.8.2 (unchanged), guard-agent docs bundle 2.9.1 (unchanged). This picks up guard-core 3.16.0's release-notes entry: the new optional `SecurityConfig.on_block` callback fired exactly once per blocked or passively flagged request, and the TTLCache check-then-use closures on the security-headers, IP-ban and dedup cache reads that previously raised `KeyError` at a TTL boundary and failed the ban check open. The sync also carries the matching `on_block` row in the vendored `configuration/security-config.md` reference.
- **Changed** - `uv.lock` now resolves guard-core 3.16.0 from PyPI (`uv lock --upgrade-package guard-core`). No other dependency, including `mcp`, moved. No behavior changes to the server itself: `on_block` is a new optional `SecurityConfig` field, so `validate_config` accepts it as a known field out of the box, and guard-core 3.16.0 introduces no new construction-time warnings for `validate_config` to surface.

___

v0.1.10 (2026-08-27)
--------------------

Vendored docs re-synced to guard-core 3.15.0 / fastapi-guard 7.8.2, and check_payload now reflects guard-core 3.15.0's auto-configuring detection singleton (v0.1.10)
---------------------------------------------------------------------------------------------------------------------------------------------------------------------

- **Changed** - Vendored `_docs` re-synced from the sibling repos: guard-core 3.15.0, fastapi-guard 7.8.2, guard-agent 2.9.0 (unchanged). This picks up guard-core 3.15.0's post-3.14.0 follow-ups: the rate limiter now honors `redis_fail_open` on a Redis failure instead of always falling back to the in-memory window (breaking when `redis_fail_open=False`, the default: a Redis outage now raises `GuardRedisError` and lets `fail_secure` decide, rather than silently falling back); a new `detection_max_json_depth` (default 32) bounds how deep a JSON body is walked structurally and a new `detection_max_scan_chars` (default 65536) bounds the total characters scanned per request, alongside the existing `detection_max_scan_values`; `SecurityConfig` now warns at construction when `whitelist` contains a `/0` network, mirroring the existing `trusted_proxies` warning; a declared `trusted_proxy_depth` that over-counts the real proxy hops is now corrected by walking the `X-Forwarded-For` chain right to left instead of silently trusting a client-rotatable entry; a body whose declared `Content-Length` exceeds `detection_max_body_inspect_bytes` is now read and scanned through the adapter's bounded reader instead of skipped outright; and `setup_custom_logging` no longer double-logs into a host's own root logger handlers. And fastapi-guard 7.8.2's lockstep: `StarletteGuardRequest.url_path` and the websocket adapter's equivalent now resolve the route-relative path under an ASGI `root_path` or a mounted sub-app instead of the full mount-prefixed path, so `exclude_paths` and `endpoint_rate_limits` keys match correctly under a mount; this also picks up 7.8.1's `make_guard_websocket` factory, close-code constants, and Redis-manager fixes for the websocket guard.
- **Fixed** - `check_payload`'s docstring described guard-core 3.14.0's `detection_max_scan_values` cap alone; it now also documents 3.15.0's `detection_max_scan_chars` (default 65536) and `detection_max_json_depth` (default 32) caps, and the fact that `detect_penetration_attempt` now configures guard-core's detection singleton from the config it receives. `check_payload` never configured that singleton itself, so every prior release of this tool ran guard-core's slower legacy pattern-matching path instead of the enhanced path a real adapter runs, and could report a different verdict than a live request would for the same payload. 0.1.10 is the first release where `check_payload`'s verdicts come from that same enhanced path. `validate_config`'s docstring also now names the new `whitelist` `/0` construction warning alongside the existing `trusted_proxies` one.
- **Changed** - `uv.lock` now resolves guard-core 3.15.0 and fastapi-guard 7.8.2 from PyPI (`uv lock --refresh --upgrade-package guard-core --upgrade-package fastapi-guard`; `--refresh` mattered here since the uv package index lagged a few minutes behind the fresh PyPI publish). No other dependency, including `mcp`, moved.

___

v0.1.9 (2026-08-26)
-------------------

Vendored docs re-synced to guard-core 3.14.0 / fastapi-guard 7.8.0, and validate_config now surfaces guard-core's construction-time warnings (v0.1.9)
-----------------------------------------------------------------------------------------------------------------------------------------------------

- **Changed** - Vendored `_docs` re-synced from the sibling repos: guard-core 3.14.0, fastapi-guard 7.8.0, guard-agent 2.9.0 (unchanged). This picks up guard-core 3.14.0's post-3.13.0 hardening pass: `SecurityConfig` now warns at construction on a `trusted_proxies` `/0` network (`0.0.0.0/0`, `::/0`) and on an empty `enabled_detection_categories` with detection enabled; a request with no client address is now rejected instead of skipping the entire security pipeline, with a new `unix` `trusted_proxies` token for Unix-socket deployments; `X-Forwarded-For` chain warnings for a depth that cannot be satisfied or that resolves to another trusted proxy; rate-limit and behavior-tracker in-memory stores are now LRU-bounded at 10,000 clients; `detection_max_scan_values` bounds the number of request values scanned per request (default 512); ban address canonicalization closes a silent no-op between IP spellings; and GeoIP, Redis-outage-at-startup and Azure cloud-IP-range resilience fixes. And fastapi-guard 7.8.0's lockstep for the same guard-core release: repeated `X-Forwarded-For` header lines are now joined before guard-core resolves the client, a `guard_websocket` dependency closes the gap where `SecurityMiddleware` never ran for WebSocket scopes, and a Redis outage at startup now returns a clean 503 instead of crashing.
- **Fixed** - `validate_config` only captured `warnings.warn` records (`DeprecationWarning`), missing guard-core's `logger.warning` signals for its own construction-time misconfiguration checks: an unknown constructor keyword, the 3.14.0 `trusted_proxies` `/0` warning, and the empty `enabled_detection_categories` warning. A temporary `logging.Handler` is now attached to the `guard_core` logger for the duration of `SecurityConfig` construction, and its deduplicated records are reported under a new `construction_warnings` field; the logger's original handlers and level are always restored afterward. The `validate_config` and `check_payload` tool docstrings now document this and guard-core 3.14.0's `detection_max_scan_values` request-value scan cap (default 512, names and values counted; a payload beyond it gets a verdict on the scanned prefix only).
- **Changed** - `uv.lock` is deliberately untouched. guard-core 3.14.0 and fastapi-guard 7.8.0 are not yet published to PyPI, so `uv lock` cannot resolve them, and a blanket `uv lock --upgrade` would still downgrade `mcp`. Run `uv lock --upgrade-package guard-core --upgrade-package fastapi-guard` once both are published.

___

v0.1.8 (2026-08-25)
-------------------

Vendored docs re-synced to the guard-core 3.13.0 / fastapi-guard 7.7.0 / guard-agent 2.9.0 line, and worked examples refreshed (v0.1.8)
---------------------------------------------------------------------------------------------------------------------------------------

- **Changed** - Vendored `_docs` re-synced from the sibling repos: guard-core 3.13.0, fastapi-guard 7.7.0, guard-agent 2.9.0. This picks up guard-core 3.13.0's auth-verifier machinery (`require_auth` and `api_key_auth` now require a resolvable verifier and fail-closed 401 without one; `require_authorization_header` is the presence-only escape hatch; the approved principal lands on `request.state.auth_principal`), the new `threat_ban_config` per-category ban-thresholds field and the `enable_rate_limit_auto_ban` flag that feeds rate-limit violations into the penetration-detection auto-ban engine, and the `check_ip_access` / `check_rate_limit_by_ip` / `is_ip_allowed` helpers re-exported in `guard_core.__all__`; fastapi-guard 7.7.0's auth-verifier lockstep for the same guard-core release; and guard-agent 2.9.0 carrying `guard_core_version` on its telemetry.
- **Changed** - `uv.lock` and the development environment refreshed to resolve guard-core 3.13.0, fastapi-guard 7.7.0 and guard-agent 2.9.0. Each package was upgraded individually (`uv lock --upgrade-package`, with `--no-cache` for guard-agent while PyPI propagation caught up after its publish) rather than via a blanket `uv lock --upgrade`, which still downgrades `mcp` from 2.0.0 to 1.23.3 and breaks the server at import. `mcp` stays at 2.0.0; `pyproject.toml` runtime dependencies remain unpinned and unchanged.
- **Fixed** - The worked examples in the installation guide and tool reference were frozen at the 0.1.7 line (guard-core 3.12.0, fastapi-guard 7.6.0, guard-agent 2.8.1). All five example blocks now show real, live output captured against the installed 3.13.0 / 7.7.0 / 2.9.0 line: `versions()` reports `guard_core_mcp` 0.1.8 and the new installed and bundled versions; the `validate_config` typo example's `did_you_mean` now lists two suggestions (`enable_rate_limiting` and the new `enable_rate_limit_auto_ban`) where it previously listed one; the `config_fields` example's `matches` now includes `threat_ban_config` and `enable_rate_limit_auto_ban`, which both mention `rate_limit` and so surface for that query for the first time; and the `search_docs` example's second-result score moved from 79 to 80 as fastapi-guard's release notes grew.

___

v0.1.7 (2026-08-17)
-------------------

check_payload body-scan fix for guard-core 3.12.0, documentation accuracy sweep, and vendored docs re-synced to the 3.12.0 line (v0.1.7)
----------------------------------------------------------------------------------------------------------------------------------------

- **Fixed** - Every worked example in the installation guide and tool reference still showed the versions frozen at the 0.1.5 sweep: `versions()`'s own `guard_core_mcp` field showed `0.1.5` although the server had since moved to 0.1.6, and `installed`/`docs_bundled_for` still showed guard-core 3.11.0 and fastapi-guard 7.5.1 despite the sibling repos having released 3.12.0 and 7.6.0. The `version` field in both `validate_config` examples and the `config_fields` example carried the same stale 7.5.1, and the `search_docs` example's second result score was stale at 76 now that fastapi-guard's growing release notes push it to 79. All five example blocks now show real, live output captured against the installed 3.12.0/7.6.0/2.8.1 line.
- **Fixed** - `config_fields`'s tool docstring said `matches` lists every field "whose name or description contains the query", which is not what the implementation does: it splits the query into words and requires every word to appear somewhere in the combined name and description, independent of order or adjacency. `config_fields("limit rate", ...)` matches `rate_limit` even though the literal substring "limit rate" appears nowhere in its name or description. The docstring now says "contains every word of the query (case-insensitively, word order does not matter)", matching what [Tools](https://guard-core.github.io/guard-core-mcp/latest/tools/) already documented correctly.
- **Fixed** - `pyproject.toml`'s package description used an em dash between the product name and its feature list; replaced with a plain hyphen.
- **Changed** - Vendored `_docs` re-synced from the sibling repos: guard-core 3.12.0, fastapi-guard 7.6.0, guard-agent 2.8.1 (unchanged). This picks up guard-core's exclusion-path enforcement fix (an excluded path now still enforces IP bans, blacklists, blocked countries, blocked cloud providers and rate limits; only detection and behavioral tracking are skipped there), the identity-block escalation fix so a route-level IP block is no longer bypassed by a stale global-whitelist flag left over from the earlier global check, and fastapi-guard's bounded body reading for chunked requests plus working response-body `return_pattern` rules.
- **Changed** - `uv.lock` and the development environment refreshed to resolve guard-core 3.12.0 and fastapi-guard 7.6.0; `guard-agent` was already current at 2.8.1. Upgraded individually rather than via a blanket `uv lock --upgrade`, which still downgrades `mcp` from 2.0.0 to 1.23.3 and breaks the server at import. `pyproject.toml` runtime dependencies remain unpinned and unchanged.
- **Fixed** - `check_payload`'s sandbox request was not compliant with guard-core 3.12.0's body-read contract, so the detection stage silently skipped the request body. guard-core 3.12.0's `detect_penetration_attempt` reads `content-length` to decide whether to scan the body and caches the capped body on `request.state`; the synthetic request carried no `content-length` header and returned `None` for `state`, so detection took the no-content-length branch and never inspected the body, and the body-cache path would have raised `AttributeError` if reached. The synthetic request now injects a `content-length` header when a body is present and exposes a mutable `state` namespace, so the detection tool actually inspects the request body against guard-core 3.12.0. This is a runtime behaviour change for `check_payload` (the body was not scanned before), not a documentation change.

___

v0.1.6 (2026-08-10)
-------------------

Unblock make check-all under the mcp 2.x line: pin mcp>=2, isolate semgrep, bump cryptography (v0.1.6)
------------------------------------------------------------------------------------------------------

- **Fixed** - `pyproject.toml` now declares `mcp>=2` rather than `mcp` unpinned. A blanket `uv lock --upgrade` previously downgraded `mcp` from 2.0.0 to 1.23.3, which removes `mcp.server.mcpserver.MCPServer` and breaks the server at import with `ModuleNotFoundError: No module named 'mcp.server.mcpserver'`. The lower bound stops the resolver from ever selecting a 1.x release. No runtime behaviour change for any environment already on mcp 2.x.
- **Fixed** - `make analysis` stopped working under mcp 2.x. semgrep imports `mcp.server.fastmcp` at CLI startup, a module mcp 2.0.0 removed, so `uv run semgrep` crashed with `ModuleNotFoundError: No module named 'mcp.server.fastmcp'` before scanning anything; semgrep also pins `mcp==1.23.3` in its own metadata, which cannot coexist with this server's `mcp>=2` in one virtualenv. semgrep is now invoked through `uvx --from semgrep` in an isolated environment that resolves its own mcp 1.23.3, and it has been removed from the project dev dependencies so the lock no longer carries the conflicting pin. The commented pre-commit hook was updated to the same `uvx` invocation. semgrep's one audit finding on `config.py` (`importlib.import_module` of a dynamic module name) is a false positive: `module_name` is one of three hardcoded `PACKAGE_MODELS` allowlist entries, not caller-controlled, so no arbitrary module can be loaded. It is suppressed with a `# nosemgrep` annotation and a one-line reason, so `make analysis` now prints no findings.
- **Security** - `cryptography` bumped from 49.0.0 to 50.0.0 to clear PYSEC-2026-3552, which pip-audit flagged and which failed `make security`. The upgrade is targeted (`uv lock --upgrade-package cryptography`); mcp and all other dependencies are unchanged. `cryptography` is a transitive dependency, so no guard-core-mcp source or runtime dependency declaration changed.
- **Changed** - `uv.lock` refreshed so its recorded constraint matches `mcp>=2`, semgrep and its transitive dependencies are no longer recorded, and `cryptography` is bumped to 50.0.0. The resolved version of mcp is unchanged at 2.0.0.

___

v0.1.5 (2026-08-09)
-------------------

Documentation accuracy sweep, corrected tool descriptions, and vendored docs re-synced to the 3.11.0 line (v0.1.5)
------------------------------------------------------------------------------------------------------------------

- **Fixed** - Three tool descriptions did not match their implementations. `config_fields` did not mention that `exact` and `matches` are populated together rather than exclusively, and omitted the `required` key it returns for every field. `check_payload` did not mention that it forces `enable_redis` off regardless of what the caller passes. `versions` did not mention that it also reports the server's own version. A tool's description is what a model reads before deciding to call it, so a wrong description is a functional defect rather than a cosmetic one.
- **Fixed** - `search_docs` silently returns an empty result set for an unrecognized `package`, while `validate_config` and `config_fields` raise a clear error for the same mistake. An agent that typo'd a package name concluded the documentation covered nothing on the topic. The behaviour is unchanged, but the docstring now states it, and [Tools](https://guard-core.github.io/guard-core-mcp/latest/tools/) documents the difference between the four `package`-taking tools.
- **Fixed** - The `versions` example in the installation guide and tool reference showed invented numbers that no real call would produce, and the surrounding prose did not explain what `installed` and `docs_bundled_for` each mean. Both now show real output, and the prose explains that the two are independent, that either side trailing the other is normal, and that a `null` under `installed` is the actual warning sign.
- **Changed** - Vendored `_docs` re-synced from the sibling repos: guard-core 3.11.0, fastapi-guard 7.5.1, guard-agent 2.8.1. This picks up guard-core's ten newly reachable `agent_*` configuration fields and the `on_error` forwarding fix, fastapi-guard's corrected agent buffer guidance, and guard-agent's corrected middleware attachment examples.
- **Changed** - `uv.lock` refreshed so the development environment resolves the current guard-core, fastapi-guard and guard-agent releases rather than three versions behind. `pyproject.toml` dependencies remain unpinned. Note that a blanket `uv lock --upgrade` downgrades `mcp` from 2.0.0 to 1.23.3, which removes `mcp.server.mcpserver.MCPServer` and breaks the server at import; the guard packages were upgraded individually instead.
- No runtime behaviour change. The only source change is docstring text.

___

v0.1.4 (2026-08-09)
-------------------

Sync vendored docs to guard-core 3.10.0 and fastapi-guard 7.5.0 (v0.1.4)
------------------------------------------------------------------------

- **Changed** - Vendored `_docs` re-synced from the sibling repos: guard-core 3.10.0, fastapi-guard 7.5.0, guard-agent 2.8.0. The `search_docs` and `get_doc` tools now surface guard-core's config-derived security pipeline (`SecurityCheck.applies_to`, which lets a deployment build only the checks its configuration can actually trigger), the new `redis`, `cloud` and `geo` install extras, and the corrected `muted_check_logs` description in the telemetry architecture page.
- **Changed** - fastapi-guard's vendored pages pick up the decorator adoption that makes per-route configuration visible when the pipeline is built, and the shared-state registry's compound `(id(config), id(guard_decorator))` key, which stops two middleware instances sharing one `SecurityConfig` from also sharing a pipeline built under different route visibility.
- **Changed** - `uv.lock` regenerated so the recorded package version matches `pyproject.toml`. `pyproject.toml` dependencies remain unpinned.
- No runtime code or behavior change. Runtime dependencies (`mcp`, `pydantic`) are unchanged and the server does not depend on guard-core at runtime, so this release only refreshes the embedded documentation.

___

v0.1.3 (2026-08-03)
-------------------

Sync vendored docs to guard-core 3.8.1 + refresh dev deps (v0.1.3)
------------------------------------------------------------------

- **Changed** - Vendored `_docs` re-synced from the sibling repos on master: guard-core 3.8.1, fastapi-guard 7.4.0, guard-agent 2.7.1. The `search_docs` and `get_doc` tools now surface guard-core 3.8.1's release notes (the gated lazy_init warning, the completed preempted-header warning advice, and the global `whitelist_countries` restrict fix) plus the corrected `whitelist_countries` configuration table.
- **Changed** - Development extras in `uv.lock` bumped to match: guard-core 3.5.0 → 3.8.1, fastapi-guard 7.3.0 → 7.4.0, guard-agent 2.7.0 → 2.7.1. `pyproject.toml` dependencies remain unpinned.
- No runtime code or behavior change. Runtime dependencies (`mcp`, `pydantic`) are unchanged and the server does not depend on guard-core at runtime, so this release only refreshes the embedded documentation and the development dependency lockfile.

___

v0.1.2 (2026-07-28)
-------------------

Unpinned mcp (v0.1.2)
---------------------

- **Changed** - `mcp` is declared without a version bound again, matching how every other dependency in the Guard ecosystem is declared. Installs resolve the latest SDK, which is what the server targets.

___

v0.1.1 (2026-07-28)
-------------------

MCP SDK 2.0 compatibility (v0.1.1)
----------------------------------

- **Fixed** - The server failed to start against `mcp` 2.0.0 with `ModuleNotFoundError: No module named 'mcp.server.fastmcp'`. The SDK renamed `FastMCP` to `MCPServer` and moved it to `mcp.server.mcpserver`; `guard-core-mcp` now imports it from there.
- **Changed** - `mcp` is now required at `>=2`, since the pre-2.0 import path no longer exists.

___

v0.1.0 (2026-07-28)
-------------------

Config, documentation and detection tools (v0.1.0)
--------------------------------------------------

- **Added** - `validate_config` - validates a config dict against the real Pydantic `SecurityConfig` / `AgentConfig` model for `fastapi-guard`, `guard-core`, or `guard-agent`, reporting unknown keys (with typo suggestions), validation errors, and deprecation warnings.
- **Added** - `config_fields` - looks up a config field by exact name or fuzzy query, returning its type, default, required-ness, and description straight from the installed Pydantic model.
- **Added** - Bundled documentation for `fastapi-guard`, `guard-core`, and `guard-agent` (95 vendored pages, kept in sync via `scripts/sync_docs.py`), plus `search_docs` and `get_doc` to query it.
- **Added** - `check_payload` - runs a request through guard-core's real detection engine in a Redis-disabled sandbox, reporting whether it would be blocked and by which pattern.
- **Added** - Repo scaffolding matching the rest of the Guard ecosystem: community files, pre-commit and CI tooling configuration, and packaging metadata.

___

v0.0.1 (2026-07-25)
-------------------

Name reservation (v0.0.1)
-------------------------

- **Added** - Initial scaffold published to PyPI to reserve the `guard-core-mcp` name. Only the `versions` tool - reporting which Guard libraries are installed and at what version - is implemented.

___
