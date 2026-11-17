# guard-core-jvm

The Kotlin/JVM port of the guard-core security engine. Gradle multi-module workspace (Kotlin DSL), group `com.guard-core`, version `4.4.0`, JVM toolchain 17, Kotlin 2.4.21 (from `gradle/libs.versions.toml`). Kotlin packages stay `com.guardcore.*`: hyphens are illegal in JVM package names. Checked against master `e66bfe658f0842b46db2524f3745609895aa943f`.

## Install

```kotlin
dependencies {
    implementation("com.guard-core:guard-core:4.4.0")
}
```

The README states that 4.4.0 is on Maven Central as `com.guard-core:guard-core` (the facade) and `com.guard-core:guard-core-engine`. The engine is not wired into a framework by hand: use an adapter (spring-boot-guard or ktor-guard) and the telemetry agent guard-agent-jvm.

## Modules

- `guard-core-engine`: framework-free detection core, `kotlin-stdlib` only by contract (no coroutines, no redis, no frameworks).
- `guard-core`: the published facade and the single integration artifact. It depends on the engine, kotlinx-coroutines, kotlinx-serialization, Lettuce, the Netty BOM, maxmind-db and slf4j-api. It holds `SecurityConfig` (129 fields, field for field with the reference engine), the 17-check pipeline in the reference's fixed order, the handlers (Redis rate limiting and bans, IP bans, cloud providers, GeoIP, security headers, CORS, behavioral tracking, dynamic rules), the event bus with the guard-agent envelope, 25 decorator factories and Java bridges (suspend primary, blocking and future variants).
- `guard-core-conformance` and `guard-core-benchmark`: unpublished corpus runner and JMH benchmarks.

## Versioning

Mirror-lockstep: guard-core-jvm carries the same version number as the guard-core engine release it mirrors (4.4.0). Adapters and the agent version independently.

## Conformance

`conformance/guard-core-spec-4.1.0/` vendors the frozen spec 4.1.0 corpus byte-identical from the reference engine: `cases/index.json` pins `spec_version` 4.1.0, engine 4.3.2, commit `37b6a132b7df974f0ea014f3100fd90a76e1ebc5`, and lists 21 suites with 375 cases in total. The expected values come from the reference engine and are never hand-written. One command runs the gate, including 9 cost budgets, fail-closed on totals:

```sh
./gradlew :guard-core-conformance:fullCorpusGate --no-daemon
```

## Footguns

- The engine module must stay dependency-free; anything needing coroutines, Redis or framework types belongs in the facade or an adapter.
- Never hand-edit the vendored corpus under `conformance/guard-core-spec-4.1.0/cases/`.
- Build with `./gradlew build --no-daemon` (compile, tests, detekt, ktfmt check); JDK 17 (`jvmToolchain(17)` in the module build files) and Gradle 9.8.2 (`gradle/wrapper/gradle-wrapper.properties`: `gradle-9.8.2-bin.zip`).
