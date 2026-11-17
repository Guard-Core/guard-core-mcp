# spring-boot-guard

The Spring Boot adapter for the guard-core-jvm engine: auto-configuration (`GuardSecurityAutoConfiguration`) that registers the `GuardFilter` servlet filter, which runs the 17-check pipeline per request, plus `Guard*` annotations and a `guard.*` property surface. It has no security logic of its own. Maven coordinates `com.guard-core:spring-boot-guard`, version `1.3.0` (`build.gradle.kts`), Kotlin 2.4.21 on JDK 17, Spring Boot 3.5.16 (`gradle/libs.versions.toml`), engine `com.guard-core:guard-core:4.4.0` (declared `api`). Kotlin package `com.guardcore.spring`. Checked against master `0269c9e1f5cc3cecc7920db3c34aa855d76775e3`.

## Install

```kotlin
dependencies {
    implementation("com.guard-core:spring-boot-guard:1.3.0")
}
```

The README states that 1.3.0 is released on Maven Central and brings in the engine facade `com.guard-core:guard-core:4.4.0`. Boot 3.x WebMVC (servlet) is the supported lane.

## Setup

```kotlin
@SpringBootApplication
class App

@RestController
class Routes {
    @GuardBypass(checks = ["all"])
    @GetMapping("/health")
    fun health() = mapOf("status" to "ok")

    @GuardRateLimit(requests = 5, window = 60)
    @GetMapping("/api/tight")
    fun tight() = mapOf("ok" to true)
}
```

```yaml
guard:
  enable-redis: true
  redis-url: redis://localhost:6379
  blocked-user-agents:
    - "BadBot"
  endpoint-rate-limits:
    "[/api/limited]":
      requests: 5
      window: 60
```

## Configuration

Properties bind under the prefix `guard` (`GuardProperties.kt`); 122 of the 129 `SecurityConfig` fields bind from properties, and the 7 object-typed fields wire through `SecurityConfigCustomizer` beans. The guard is on as soon as the jar is on the classpath; `guard.enabled=false` switches the whole auto-configuration off (`@ConditionalOnProperty` with `matchIfMissing = true`). `guard.eager-init=true` initializes at context startup instead of on the first request. `guard.redis-fail-open` decides whether a Redis failure at init answers `503` with `Retry-After: 5`. The 25 annotations are `@GuardRequireIp`, `@GuardBlockCountries`, `@GuardAllowCountries`, `@GuardBlockClouds`, `@GuardBypass`, `@GuardRateLimit` and so on, one per facade decorator factory.

## Telemetry agent

Register a guard-agent-jvm `GuardAgentTelemetry` as an `AgentHandlerProtocol` bean and set `guard.enable-agent=true` with `guard.agent-api-key`. Exactly one such bean is used (two fail startup unless one is `@Primary`). With the property set and no bean the middleware logs the missing handler and continues, or fails startup when `guard.agent-strict=true`. See the guard-agent-jvm page for the agent coordinates and version.

## Footguns

- Spring Boot dependency management overrides the Kotlin and coroutines versions this library was built with (Kotlin 2.4.21, coroutines 1.11.0). Without alignment a Java application fails at startup with `NoSuchMethodError: kotlinx.coroutines.BuildersKt.runBlockingK$default`. With Gradle and `io.spring.dependency-management`:

```groovy
ext['kotlin.version'] = '2.4.21'
ext['kotlin-coroutines.version'] = '1.11.0'
```

- Spring Framework 6.2 registers the KotlinSerialization JSON converter before Jackson; the auto-configuration registers `guardJsonConverterOrdering` to restore Jackson first. Override that bean to opt out.
- The repository's own build substitutes the engine from a sibling checkout; `GUARD_CORE_USE_COMPOSITE=false` resolves from Maven instead.
