# guard-agent-jvm

The JVM (Kotlin) telemetry agent for the Guard ecosystem, package `com.guardcore.agent`. It buffers security events, metrics and agent status in memory and ships them to the Guard Core App ingestion API with at-least-once delivery. It is a port of guard-agent-go, whose behavior is pinned to the Python reference agent `guard-agent`. It holds no detection logic. Maven coordinates `com.guard-core:guard-agent-jvm`, version `3.2.4` (`build.gradle.kts`, `Version.kt`), Kotlin on JDK 17. Checked against master `23a2ad73b6d7baa6a1fe3ac5810ddb13bf7c18f4`.

## Install

```kotlin
dependencies {
    implementation("com.guard-core:guard-agent-jvm:3.2.4")
}
```

The README states that 3.2.4 is released on Maven Central. The guard-core-jvm engine is `compileOnly` (version 4.4.0 in the catalog), so the published artifact carries no engine; Lettuce (optional Redis persistence) and kotlinx-coroutines are runtime dependencies.

## Setup

```kotlin
import com.guardcore.agent.*

val cfg = defaultConfig()
cfg.apiKey = "your-ingest-api-key"
cfg.projectId = "your-project-id"

val agent = GuardAgent.create(cfg)
agent.start()
agent.sendEvent(
    SecurityEvent(
        timestamp = null,
        eventType = "penetration_attempt",
        ipAddress = "203.0.113.7",
        method = "GET",
        endpoint = "/admin",
        reason = "suspicious pattern",
    ),
)
agent.stop() // cancels the loops, then one final flush under the backoff gates
```

To feed the engine's events into the buffer, `GuardAgentTelemetry(agent)` implements the facade's `AgentHandlerProtocol` sink; wrap it in `CompositeAgentHandler(listOf(telemetry))` and hand that to the engine. Every bridge entry point dispatches to the IO dispatcher and swallows agent errors.

## Configuration

Start from `defaultConfig()` (the feature booleans are false in a hand-built `AgentConfig()`). Defaults from `AgentConfig.kt`: `endpoint` `https://api.guard-core.com`, `bufferSize` 100 per kind, `flushInterval` 30s, `statusInterval` 300s (minimum 60s), `dynamicRuleInterval` 300s (minimum 60s), `highWatermarkRatio` 0.8, `maxConcurrentFlushes` 1, `retryAttempts` 3, `timeout` 30s, `backoffFactor` 1.0, compression threshold 1024 bytes, `maxPayloadSize` 1024, Redis prefix `guard:agent` with a 1 hour TTL. `apiKey` must be at least 10 characters. `overflow` is `drop` (default), `block` or `raise`. `signingSecret` enables `X-Payload-Signature`; `projectEncryptionKey` enables the encrypted ingest path, fail-closed. Optional Redis persistence is `cfg.redis = RedisConfig(url = "redis://localhost:6379")`.

## Semantics

- Handshake: drain, send, then confirm or requeue in the original order.
- The `v1=` HMAC-SHA256 signature covers the uncompressed body even when the wire bytes are gzipped.
- 429 honors `Retry-After` (60s default, 300s cap); 413 splits the batch or drops a singleton; 400, 404 and 422 are permanent rejections; 401, 403, 5xx and network errors retry with `backoffFactor * 2^attempt` capped at 60s; 5 consecutive transport failures open the circuit breaker for 60s.
- Redis failures are fail-open: log, count, keep going.
- The install id persists at `~/.guard-agent/install-id`; the User-Agent is `guard-agent-jvm/<version>`.

## Footguns

- A behavior change starts in the Python reference and guard-agent-go, never here alone.
- The Redis-backed persistence tests need Redis on `REDIS_HOST` (default `127.0.0.1:6379`) and skip themselves when it is unreachable.
