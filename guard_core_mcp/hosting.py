import asyncio
import contextlib
import hashlib
import hmac
import json
import logging
import os
import re
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPSConnection
from urllib.parse import urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from jwt import PyJWK, PyJWKClient, PyJWKSet
from mcp.server.transport_security import TransportSecuritySettings
from starlette.datastructures import Headers
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from guard_core_mcp import __version__
from guard_core_mcp.json_types import JsonObject
from guard_core_mcp.server import mcp

METADATA_PATH = "/.well-known/oauth-protected-resource"
SERVER_CARD_PATH = "/.well-known/mcp/server-card.json"
PUBLIC_PATHS = (METADATA_PATH, SERVER_CARD_PATH)
UNKNOWN_KID_TTL_SECONDS = 30.0
REVOCATION_DOMAIN = "guard-core-mcp-revocation"
REVOCATION_DEFAULT_INTERVAL = 30.0
REVOCATION_MIN_INTERVAL = 5.0
REVOCATION_FETCH_TIMEOUT = 10.0
_HEX_SHA256 = re.compile(r"[0-9a-f]{64}")

logger = logging.getLogger(__name__)


def _env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"environment variable {name} is required for hosted mode")
    return value


@dataclass(frozen=True)
class HostingConfig:
    host: str
    port: int
    public_url: str
    oauth_issuer: str
    oauth_audience: str
    oauth_scope: str
    jwks_url: str | None
    jwks_inline: str | None
    mcprush_token: str | None = None
    revocations_url: str | None = None
    revocations_token: str | None = None
    revocations_interval: float = REVOCATION_DEFAULT_INTERVAL

    @classmethod
    def from_env(cls) -> "HostingConfig":
        public_url = _env("GUARD_CORE_MCP_PUBLIC_URL").rstrip("/")
        jwks_url = os.environ.get("GUARD_CORE_MCP_OAUTH_JWKS_URL") or None
        jwks_inline = os.environ.get("GUARD_CORE_MCP_OAUTH_JWKS") or None
        if jwks_url is None and jwks_inline is None:
            raise RuntimeError(
                "set GUARD_CORE_MCP_OAUTH_JWKS_URL or GUARD_CORE_MCP_OAUTH_JWKS "
                "for hosted mode"
            )
        audience = os.environ.get("GUARD_CORE_MCP_OAUTH_AUDIENCE") or public_url
        return cls(
            host=os.environ.get("GUARD_CORE_MCP_HTTP_HOST", "127.0.0.1"),
            port=int(os.environ.get("GUARD_CORE_MCP_HTTP_PORT", "8020")),
            public_url=public_url,
            oauth_issuer=_env("GUARD_CORE_MCP_OAUTH_ISSUER").rstrip("/"),
            oauth_audience=audience.rstrip("/"),
            oauth_scope=os.environ.get("GUARD_CORE_MCP_OAUTH_SCOPE", "mcp"),
            jwks_url=jwks_url,
            jwks_inline=jwks_inline,
            mcprush_token=os.environ.get("MCPRUSH_TOKEN") or None,
            revocations_url=os.environ.get("GUARD_CORE_MCP_REVOCATIONS_URL") or None,
            revocations_token=os.environ.get("GUARD_CORE_MCP_REVOCATIONS_TOKEN")
            or None,
            revocations_interval=max(
                REVOCATION_MIN_INTERVAL,
                float(
                    os.environ.get("GUARD_CORE_MCP_REVOCATIONS_INTERVAL")
                    or REVOCATION_DEFAULT_INTERVAL
                ),
            ),
        )

    def metadata_url(self) -> str:
        return f"{self.public_url}{METADATA_PATH}"

    def metadata_document(self) -> JsonObject:
        return {
            "resource": self.public_url,
            "authorization_servers": [self.oauth_issuer],
            "scopes_supported": [self.oauth_scope],
            "bearer_methods_supported": ["header"],
        }


def server_card_document() -> JsonObject:
    return {
        "serverInfo": {"name": "guard-core-mcp", "version": __version__},
        "authentication": {"required": True, "schemes": ["oauth2"]},
    }


def _require_rsa_public_key(key: object) -> RSAPublicKey:
    if not isinstance(key, RSAPublicKey):
        raise jwt.InvalidKeyError("signing key is not an RSA public key")
    return key


def revocation_hash(kind: str, value: str) -> str:
    """Lowercase hex SHA-256 of "guard-core-mcp-revocation:<kind>:<value>"."""
    return hashlib.sha256(f"{REVOCATION_DOMAIN}:{kind}:{value}".encode()).hexdigest()


RevocationKey = tuple[str, str | None]
Fetch = Callable[[str, str], object]


def _is_hash(value: object) -> bool:
    return isinstance(value, str) and _HEX_SHA256.fullmatch(value) is not None


def _is_seconds(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def parse_revocations(document: object) -> dict[RevocationKey, int]:
    """Check the endpoint's schema; raise ValueError so no partial list is kept."""
    entries = document.get("entries") if isinstance(document, dict) else None
    if not isinstance(entries, list):
        raise ValueError("revocation list has no entries array")
    parsed: dict[RevocationKey, int] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("revocation entry is not an object")
        subject, client = entry.get("subject"), entry.get("client")
        revoked_at = entry.get("revoked_at")
        if not (
            _is_hash(subject)
            and (client is None or _is_hash(client))
            and _is_seconds(revoked_at)
        ):
            raise ValueError("revocation entry has a wrong shape")
        key = (str(subject), None if client is None else str(client))
        parsed[key] = max(parsed.get(key, 0), entry["revoked_at"])
    return parsed


class RevocationList:
    def __init__(self) -> None:
        self._entries: dict[RevocationKey, int] = {}

    def replace(self, entries: dict[RevocationKey, int]) -> None:
        self._entries = entries

    def refuses(self, subject: str, client_id: str, issued_at: float) -> bool:
        entries = self._entries
        if not entries:
            return False
        subject_hash = revocation_hash("sub", subject)
        client_hash = revocation_hash("client", client_id)
        revoked_at = max(
            entries.get((subject_hash, client_hash), 0),
            entries.get((subject_hash, None), 0),
        )
        return revoked_at > 0 and issued_at <= revoked_at


def _shutdown_socket(connection: HTTPConnection, expired: threading.Event) -> None:
    expired.set()
    sock = connection.sock
    if sock is not None:
        with contextlib.suppress(OSError):
            sock.shutdown(socket.SHUT_RDWR)


def _http_fetch(url: str, token: str) -> object:
    """GET the list; connect, headers and body together end within the budget."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise ValueError("revocation url must be http or https")
    connection_class = HTTPSConnection if parts.scheme == "https" else HTTPConnection
    connection = connection_class(parts.netloc, timeout=REVOCATION_FETCH_TIMEOUT)
    expired = threading.Event()
    # The per-operation timeout alone lets a one-byte-per-second answer run on, so
    # a watchdog shuts the socket at the deadline: the blocked recv returns at once.
    watchdog = threading.Timer(
        REVOCATION_FETCH_TIMEOUT, _shutdown_socket, (connection, expired)
    )
    watchdog.name = "revocation-watchdog"
    watchdog.start()
    try:
        connection.connect()
        if expired.is_set():  # the watchdog fired before the socket existed
            raise TimeoutError("revocation fetch ran out of its budget")
        target = parts.path + (f"?{parts.query}" if parts.query else "")
        connection.request(
            "GET", target or "/", headers={"Authorization": f"Bearer {token}"}
        )
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"revocation endpoint answered {response.status}")
        return json.loads(response.read())
    except Exception:
        if expired.is_set():
            raise TimeoutError("revocation fetch ran out of its budget") from None
        raise
    finally:
        watchdog.cancel()
        connection.close()


class RevocationPoller:
    """Polls the SaaS revoked-grants list off the request path (D-386)."""

    def __init__(
        self,
        revocations: RevocationList,
        config: HostingConfig,
        fetch: Fetch = _http_fetch,
    ) -> None:
        self._revocations = revocations
        self._url = config.revocations_url
        self._token = config.revocations_token
        self._interval = config.revocations_interval
        self._fetch = fetch
        self._in_outage = False
        self._task: asyncio.Task[None] | None = None

    @property
    def enabled(self) -> bool:
        return bool(self._url and self._token)

    async def poll_once(self) -> None:
        if not (self._url and self._token):
            return
        try:
            document = await asyncio.to_thread(self._fetch, self._url, self._token)
            entries = parse_revocations(document)
        except Exception as exception:
            if not self._in_outage:
                self._in_outage = True
                logger.warning(
                    "revocation poll failed (%s); keeping the last good list",
                    type(exception).__name__,
                )
            return
        self._revocations.replace(entries)
        if self._in_outage:
            self._in_outage = False
            logger.info("revocation poll recovered")

    async def _run(self) -> None:
        while True:
            await self.poll_once()
            await asyncio.sleep(self._interval)

    def start(self) -> None:
        if not self.enabled:
            logger.info("revocation polling is off: URL or token is not set")
            return
        logger.info("revocation polling is on")
        self._task = asyncio.get_running_loop().create_task(self._run())

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


class RevocationLifespan:
    """Starts the poller at lifespan startup and stops it at shutdown."""

    def __init__(self, app: ASGIApp, poller: RevocationPoller) -> None:
        self.app = app
        self._poller = poller

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "lifespan":
            await self.app(scope, receive, send)
            return

        async def watched_receive() -> Message:
            message = await receive()
            if message["type"] == "lifespan.startup":
                self._poller.start()
            else:  # the ASGI lifespan protocol has only startup and shutdown
                await self._poller.stop()
            return message

        await self.app(scope, watched_receive, send)


class TokenVerifier:
    def __init__(
        self, config: HostingConfig, revocations: RevocationList | None = None
    ) -> None:
        self._revocations = revocations or RevocationList()
        self._issuer = config.oauth_issuer
        self._audience = config.oauth_audience
        self._required_scope = config.oauth_scope
        self._inline_keys = self._parse_inline_keys(config.jwks_inline)
        self._jwks_client = (
            PyJWKClient(config.jwks_url, cache_keys=True) if config.jwks_url else None
        )
        self._jwks_lock = threading.Lock()
        self._no_refetch_until = 0.0
        self._jwk_set_was_cached = False

    @staticmethod
    def _parse_inline_keys(jwks_inline: str | None) -> dict[str, PyJWK]:
        if not jwks_inline:
            return {}
        document = json.loads(jwks_inline)
        if isinstance(document, list):
            entries = document
        elif "keys" in document:
            entries = document["keys"]
        else:
            entries = [document]
        return {entry["kid"]: PyJWK.from_dict(entry) for entry in entries}

    def _cached_jwks_key(self, token: str) -> PyJWK | None:
        """The key for the token's kid from the cached JWK Set; never does I/O."""
        cached = self._cached_jwks_set()
        if cached is None:
            return None
        self._jwk_set_was_cached = True
        kid = jwt.get_unverified_header(token).get("kid")
        return next((key for key in cached.keys if key.key_id == kid), None)

    def _fetching_jwks_key(self, client: PyJWKClient, token: str) -> PyJWK:
        # shortcut: one refetch window for every unknown kid, not one per kid; a
        # rotated-in key waits at most the window, as with PyJWKClient's cooldown.
        with self._jwks_lock:
            now = time.monotonic()
            expired_set = self._jwk_set_was_cached and self._cached_jwks_set() is None
            if now < self._no_refetch_until and not expired_set:
                raise jwt.InvalidKeyError("unknown signing key id")
            try:
                return client.get_signing_key_from_jwt(token)
            except jwt.PyJWKClientConnectionError:
                raise
            except (jwt.PyJWKClientError, jwt.PyJWKSetError):
                self._no_refetch_until = now + UNKNOWN_KID_TTL_SECONDS
                raise

    def _cached_jwks_set(self) -> PyJWKSet | None:
        client = self._jwks_client
        cache = client.jwk_set_cache if client is not None else None
        cached = cache.get() if cache is not None else None
        return cached if isinstance(cached, PyJWKSet) else None

    def _signing_key(self, token: str) -> RSAPublicKey:
        if self._jwks_client is not None:
            key = self._cached_jwks_key(token) or self._fetching_jwks_key(
                self._jwks_client, token
            )
            return _require_rsa_public_key(key.key)
        kid = jwt.get_unverified_header(token).get("kid")
        if kid is None or kid not in self._inline_keys:
            raise jwt.InvalidKeyError("unknown signing key id")
        return _require_rsa_public_key(self._inline_keys[kid].key)

    async def verify_without_blocking(self, token: str) -> dict[str, object]:
        """Verify on the event loop unless the signing key needs a JWKS fetch."""
        if self._jwks_client is None:
            return self.verify(token)
        cached = self._cached_jwks_key(token)
        if cached is None:
            return await asyncio.to_thread(self.verify, token)
        return self._decode(token, _require_rsa_public_key(cached.key))

    def verify(self, token: str) -> dict[str, object]:
        return self._decode(token, self._signing_key(token))

    def _decode(self, token: str, key: RSAPublicKey) -> dict[str, object]:
        claims = jwt.decode(
            token,
            key=key,
            algorithms=["RS256"],
            issuer=self._issuer,
            audience=self._audience,
            options={
                "require": ["exp", "iss", "aud", "sub", "scope", "iat", "client_id"]
            },
        )
        if self._required_scope not in str(claims["scope"]).split():
            raise jwt.InvalidTokenError("token lacks the required scope")
        client_id = claims["client_id"]
        if not isinstance(client_id, str):
            raise jwt.InvalidTokenError("client_id claim is not a string")
        if self._revocations.refuses(claims["sub"], client_id, claims["iat"]):
            raise jwt.InvalidTokenError("token grant has ended")
        return claims


class BearerAuthMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        verifier: TokenVerifier,
        metadata_url: str,
        mcprush_token: str | None = None,
    ) -> None:
        self.app = app
        self._verifier = verifier
        self._metadata_url = metadata_url
        self._mcprush_token = mcprush_token.encode() if mcprush_token else None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or self._is_public_read(scope):
            await self.app(scope, receive, send)
            return
        mcprush = Headers(scope=scope).get("x-mcprush-token")
        if mcprush is not None:
            # The mcprush proxy authenticates with this header instead of an
            # OAuth bearer; a present-but-unmatched header must fail closed
            # rather than fall through to the bearer flow.
            if self._mcprush_token is None or not hmac.compare_digest(
                mcprush.encode(), self._mcprush_token
            ):
                await self._reject(scope, receive, send, "invalid mcprush token")
                return
            await self.app(scope, receive, send)
            return
        token = self._bearer_token(Headers(scope=scope).get("Authorization"))
        if token is None:
            await self._reject(scope, receive, send, "missing bearer token")
            return
        try:
            await self._verifier.verify_without_blocking(token)
        except jwt.PyJWTError as exception:
            await self._reject(scope, receive, send, str(exception) or "invalid token")
            return
        await self.app(scope, receive, send)

    @staticmethod
    def _is_public_read(scope: Scope) -> bool:
        return scope["path"] in PUBLIC_PATHS and scope["method"] in ("GET", "HEAD")

    @staticmethod
    def _bearer_token(authorization: str | None) -> str | None:
        if authorization is None or not authorization.lower().startswith("bearer "):
            return None
        return authorization[7:].strip()

    async def _reject(
        self, scope: Scope, receive: Receive, send: Send, detail: str
    ) -> None:
        response = JSONResponse(
            {"error": "invalid_token", "error_description": detail},
            status_code=401,
            headers={
                "WWW-Authenticate": f'Bearer resource_metadata="{self._metadata_url}"'
            },
        )
        await response(scope, receive, send)


class ProtectedResourceMetadata:
    def __init__(self, app: ASGIApp, config: HostingConfig) -> None:
        self.app = app
        self._document = config.metadata_document()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        serves_metadata = (
            scope["type"] == "http"
            and scope["method"] in ("GET", "HEAD")
            and scope["path"] == METADATA_PATH
        )
        if serves_metadata:
            response = JSONResponse(
                self._document, headers={"Cache-Control": "public, max-age=300"}
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


class ServerCard:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self._document = server_card_document()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        serves_card = (
            scope["type"] == "http"
            and scope["method"] in ("GET", "HEAD")
            and scope["path"] == SERVER_CARD_PATH
        )
        if serves_card:
            response = JSONResponse(
                self._document, headers={"Cache-Control": "public, max-age=300"}
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


def compose_hosted_stack(
    mcp_app: ASGIApp, config: HostingConfig, fetch: Fetch = _http_fetch
) -> ASGIApp:
    revocations = RevocationList()
    poller = RevocationPoller(revocations, config, fetch)
    auth = BearerAuthMiddleware(
        ServerCard(ProtectedResourceMetadata(mcp_app, config)),
        TokenVerifier(config, revocations),
        config.metadata_url(),
        mcprush_token=config.mcprush_token,
    )
    cors = CORSMiddleware(
        auth,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Mcp-Session-Id",
            "Mcp-Protocol-Version",
            "Last-Event-Id",
            "X-Mcprush-Token",
        ],
        expose_headers=["Mcp-Session-Id"],
        max_age=86400,
    )
    return RevocationLifespan(cors, poller)


def create_hosted_app(config: HostingConfig) -> ASGIApp:
    return compose_hosted_stack(
        mcp.streamable_http_app(
            stateless_http=True,
            host=config.host,
            transport_security=TransportSecuritySettings(
                enable_dns_rebinding_protection=False
            ),
        ),
        config,
    )
