# ktor-guard

The Ktor adapter for the guard-core-jvm engine: a Ktor 3.x server plugin that wraps the Ktor `ApplicationCall` into the facade's protocols and drives the engine's 17-check pipeline per request, suspend-native (no runBlocking bridges). It has no security logic of its own; every decision is the engine's. Maven coordinates `com.guard-core:ktor-guard`, version `1.1.1` (`build.gradle.kts`), Kotlin 2.4.21 on JDK 17, built against Ktor 3.6.0, engine `com.guard-core:guard-core:4.4.0` (`gradle/libs.versions.toml`). Kotlin package `com.guardcore.ktor`. Checked against master `e865570b577b1d9915a1c57500ef904ae8e65e1e`.

## Install

```kotlin
dependencies {
    implementation("com.guard-core:ktor-guard:1.1.1")
}
```

The README states that 1.1.1 is released on Maven Central and that it brings in the engine facade `com.guard-core:guard-core:4.4.0` (declared `api`).

## Setup

```kotlin
import com.guardcore.ktor.GuardCore
import com.guardcore.ktor.GuardRouteDecorator
import com.guardcore.ktor.SecurityConfigBuilder
import com.guardcore.ktor.guard
import com.guardcore.ktor.guardRateLimit
import io.ktor.server.application.install
import io.ktor.server.engine.embeddedServer

fun main() {
    val config = SecurityConfigBuilder().apply {
        blockedUserAgents = listOf("badbot")
        enableRateLimiting = true
    }.build()

    val guard = GuardRouteDecorator(config)

    embeddedServer(CIO, port = 8080) {
        install(GuardCore) {
            this.config = config
            this.decorator = guard
        }
        routing {
            get("/public") { call.respondText("hello") }
            get("/limited") {
                call.respondText("limited")
            }.guardRateLimit(guard, requests = 5, window = 60)
            get("/admin") {
                call.respondText("admin")
            }.guard(guard) {
                requireIp(whitelist = listOf("10.0.0.1"))
            }
        }
    }.start(wait = true)
}
```

## Plugin options

`GuardCorePluginConfig` (`GuardCorePlugin.kt`) has four options: `config` (the engine `SecurityConfig`, required), `decorator` (a `GuardRouteDecorator`), `agentHandler` (an `AgentHandlerProtocol`, for example `GuardAgentTelemetry(agent)` from guard-agent-jvm; without one `enable_agent` degrades like the reference adapter's missing-package path) and `connectingIpResolver` (an optional connecting-IP hook). The middleware handle is `application.guardCore().middleware`.

## Behavior

A block short-circuits the route handler and responds with the engine's byte-exact error shape. Initialization is lazy and single-flight; a Redis failure at init answers `503 Service temporarily unavailable` with `Retry-After: 5`. `GuardRouteDecorator` carries the facade `SecurityDecorator` factories 1:1, as grouped blocks (`guardAccessControl`, `guardRateLimiting`, `guardBehavioral`, `guardAuthentication`, `guardContentFiltering`, `guardAdvanced`) and as direct route extensions such as `guardRateLimit`.

## Footguns

- The repository's own build substitutes the engine from a sibling `guard-core-jvm` checkout (composite build); `GUARD_CORE_USE_COMPOSITE=false` resolves the declared coordinates from Maven instead. Consumers of the published artifact are unaffected.
- Redis-backed tests need `localhost:6379` and skip otherwise.
