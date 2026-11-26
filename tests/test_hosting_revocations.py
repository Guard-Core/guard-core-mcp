import asyncio
import json
import logging
import threading
import time
from collections.abc import Awaitable, Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import oauth_tokens
import pytest
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from guard_core_mcp.hosting import (
    HostingConfig,
    RevocationList,
    RevocationPoller,
    TokenVerifier,
    _http_fetch,
    compose_hosted_stack,
    parse_revocations,
    revocation_hash,
)

URL = "http://revocations.example.test/internal/oauth/revoked-grants"
POLL_TOKEN = "p" * 32
SUB = "user_abc123"
CLIENT = "client_abc"
SUB_HASH = revocation_hash("sub", SUB)
CLIENT_HASH = revocation_hash("client", CLIENT)
REVOKED_AT = 1_700_000_000


def entry(
    client: str | None = CLIENT_HASH, revoked_at: int = REVOKED_AT
) -> dict[str, object]:
    return {"subject": SUB_HASH, "client": client, "revoked_at": revoked_at}


def listing(*entries: dict[str, object]) -> dict:
    return {"generated_at": 1, "access_ttl_seconds": 300, "entries": list(entries)}


class Server:
    """The injected fetch: answers what `answer` holds, counts the calls."""

    def __init__(self, answer: object) -> None:
        self.answer = answer
        self.calls = 0

    def __call__(self, url: str, token: str) -> object:
        self.calls += 1
        assert (url, token) == (URL, POLL_TOKEN)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def make_config(
    jwks: str,
    url: str | None = URL,
    token: str | None = POLL_TOKEN,
    interval: float = 30.0,
) -> HostingConfig:
    return HostingConfig(
        host="127.0.0.1",
        port=8020,
        public_url=oauth_tokens.TEST_AUDIENCE,
        oauth_issuer=oauth_tokens.TEST_ISSUER,
        oauth_audience=oauth_tokens.TEST_AUDIENCE,
        oauth_scope=oauth_tokens.TEST_SCOPE,
        jwks_url=None,
        jwks_inline=jwks,
        revocations_url=url,
        revocations_token=token,
        revocations_interval=interval,
    )


@pytest.fixture(scope="module")
def pem() -> str:
    return oauth_tokens.generate_key_pem()


def token_issued_at(pem: str, iat: int, **overrides: str | int | None) -> str:
    return oauth_tokens.sign_token(
        pem, overrides={"iat": iat, "exp": iat + 600_000_000, **overrides}
    )


def make_verifier(pem: str, server: Server) -> tuple[TokenVerifier, RevocationPoller]:
    config = make_config(oauth_tokens.build_jwks(pem))
    revocations = RevocationList()
    return TokenVerifier(config, revocations), RevocationPoller(
        revocations, config, server
    )


def refused(verifier: TokenVerifier, token: str) -> bool:
    try:
        verifier.verify(token)
    except Exception:
        return True
    return False


def test_hash_test_vector() -> None:
    assert (
        revocation_hash("sub", "user_abc123")
        == "4d5ad45c4c1440bce27acc1f9f7b8be00d00bf61f6cab097b018efa0c1cbef9b"
    )


async def test_token_issued_before_revocation_is_refused_after_poll(pem: str) -> None:
    server = Server(listing())
    verifier, poller = make_verifier(pem, server)
    old = token_issued_at(pem, REVOKED_AT - 10)
    await poller.poll_once()
    assert not refused(verifier, old)

    server.answer = listing(entry())
    await poller.poll_once()

    assert refused(verifier, old)


async def test_regrant_after_revoked_at_is_accepted(pem: str) -> None:
    verifier, poller = make_verifier(pem, Server(listing(entry())))
    await poller.poll_once()

    assert not refused(verifier, token_issued_at(pem, REVOKED_AT + 1))
    assert refused(verifier, token_issued_at(pem, REVOKED_AT - 1))


async def test_same_second_regrant_is_refused_by_design(pem: str) -> None:
    verifier, poller = make_verifier(pem, Server(listing(entry())))
    await poller.poll_once()

    assert refused(verifier, token_issued_at(pem, REVOKED_AT))


async def test_subject_wide_entry_refuses_every_client(pem: str) -> None:
    verifier, poller = make_verifier(pem, Server(listing(entry(client=None))))
    await poller.poll_once()

    for client in ("client_abc", "client_other"):
        assert refused(verifier, token_issued_at(pem, REVOKED_AT - 1, client_id=client))
    assert not refused(
        verifier, token_issued_at(pem, REVOKED_AT - 1, sub="someone_else")
    )


async def test_client_entry_spares_other_clients(pem: str) -> None:
    verifier, poller = make_verifier(pem, Server(listing(entry())))
    await poller.poll_once()

    assert not refused(
        verifier, token_issued_at(pem, REVOKED_AT - 1, client_id="client_other")
    )


async def test_entry_gone_from_list_stops_refusing(pem: str) -> None:
    server = Server(listing(entry()))
    verifier, poller = make_verifier(pem, server)
    old = token_issued_at(pem, REVOKED_AT - 1)
    await poller.poll_once()
    assert refused(verifier, old)

    server.answer = listing()
    await poller.poll_once()

    assert not refused(verifier, old)


@pytest.mark.parametrize(
    "failure",
    [
        ConnectionRefusedError("refused"),
        RuntimeError("revocation endpoint answered 500"),
        json.JSONDecodeError("bad", "x", 0),
        {"entries": "not-a-list"},
        {"entries": [{"subject": "nothex", "client": None, "revoked_at": 1}]},
        {"entries": [{"subject": SUB_HASH, "client": None, "revoked_at": "1"}]},
        {"entries": [{"subject": SUB_HASH, "client": None, "revoked_at": True}]},
        {"entries": ["x"]},
        ["not", "an", "object"],
    ],
)
async def test_failed_poll_keeps_the_last_list_and_logs_once(
    pem: str, failure: object, caplog: pytest.LogCaptureFixture
) -> None:
    server = Server(listing(entry()))
    verifier, poller = make_verifier(pem, server)
    old = token_issued_at(pem, REVOKED_AT - 1)
    await poller.poll_once()

    server.answer = failure
    with caplog.at_level(logging.INFO, logger="guard_core_mcp.hosting"):
        await poller.poll_once()
        await poller.poll_once()
        assert refused(verifier, old)
        failures = [r for r in caplog.records if "failed" in r.getMessage()]
        assert len(failures) == 1

        server.answer = listing(entry())
        await poller.poll_once()
    assert [r for r in caplog.records if "recovered" in r.getMessage()]
    assert len([r for r in caplog.records if "failed" in r.getMessage()]) == 1
    assert SUB_HASH not in caplog.text and POLL_TOKEN not in caplog.text


@pytest.mark.parametrize("missing", ["iat", "client_id"])
def test_token_without_iat_or_client_id_is_refused(pem: str, missing: str) -> None:
    verifier, _ = make_verifier(pem, Server(listing()))

    assert refused(verifier, oauth_tokens.sign_token(pem, overrides={missing: None}))
    assert refused(verifier, oauth_tokens.sign_token(pem, overrides={"client_id": 7}))


class LifespanApp:
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            while True:
                message = await receive()
                await send({"type": f"{message['type']}.complete"})
                if message["type"] == "lifespan.shutdown":
                    return
        await JSONResponse({"ok": True})(scope, receive, send)


async def start_stack(stack: ASGIApp) -> Callable[[], Awaitable[None]]:
    queue: asyncio.Queue[Message] = asyncio.Queue()
    done = asyncio.Event()

    async def send(message: Message) -> None:
        if message["type"] == "lifespan.startup.complete":
            done.set()

    run = asyncio.ensure_future(stack({"type": "lifespan"}, queue.get, send))
    await queue.put({"type": "lifespan.startup"})
    await done.wait()

    async def stop() -> None:
        await queue.put({"type": "lifespan.shutdown"})
        await run

    return stop


async def post_status(stack: ASGIApp, token: str) -> httpx.Response:
    transport = httpx.ASGITransport(app=stack)
    async with httpx.AsyncClient(
        transport=transport, base_url=oauth_tokens.TEST_AUDIENCE
    ) as client:
        return await client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "method": "ping", "id": 1},
            headers={"Authorization": f"Bearer {token}"},
        )


async def eventually(check: Callable[[], Awaitable[bool]]) -> bool:
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline:
        if await check():
            return True
        await asyncio.sleep(0.01)
    return False


async def test_running_app_refuses_within_one_interval(pem: str) -> None:
    server = Server(listing())
    stack = compose_hosted_stack(
        LifespanApp(),
        make_config(oauth_tokens.build_jwks(pem), interval=0.05),
        server,
    )
    old = token_issued_at(pem, REVOKED_AT - 1)
    stop = await start_stack(stack)
    assert (await post_status(stack, old)).status_code == 200

    server.answer = listing(entry())

    async def is_refused() -> bool:
        return (await post_status(stack, old)).status_code == 401

    assert await eventually(is_refused)
    response = await post_status(stack, old)
    assert response.headers["WWW-Authenticate"].startswith("Bearer resource_metadata=")
    await stop()


async def test_no_fetch_on_the_request_path(pem: str) -> None:
    server = Server(listing())
    stack = compose_hosted_stack(
        LifespanApp(), make_config(oauth_tokens.build_jwks(pem)), server
    )
    token = token_issued_at(pem, int(time.time()))
    stop = await start_stack(stack)

    async def first_poll_done() -> bool:
        return server.calls == 1

    assert await eventually(first_poll_done)
    for _ in range(100):
        assert (await post_status(stack, token)).status_code == 200

    assert server.calls == 1
    await stop()


@pytest.mark.parametrize("url,token", [(None, POLL_TOKEN), (URL, None), (None, None)])
async def test_polling_off_when_either_env_is_unset(
    pem: str, url: str | None, token: str | None, caplog: pytest.LogCaptureFixture
) -> None:
    server = Server(listing(entry()))
    tasks_before = len(asyncio.all_tasks())
    stack = compose_hosted_stack(
        LifespanApp(), make_config(oauth_tokens.build_jwks(pem), url, token), server
    )
    with caplog.at_level(logging.INFO, logger="guard_core_mcp.hosting"):
        stop = await start_stack(stack)
        tasks_running = len(asyncio.all_tasks())
        response = await post_status(stack, token_issued_at(pem, REVOKED_AT - 1))
        await stop()

    assert [r for r in caplog.records if "polling is off" in r.getMessage()]
    assert tasks_running - tasks_before == 1  # only the lifespan runner
    assert server.calls == 0
    assert response.status_code == 200


async def test_poller_that_is_off_ignores_poll_once(pem: str) -> None:
    server = Server(listing(entry()))
    config = make_config(oauth_tokens.build_jwks(pem), url=None)

    await RevocationPoller(RevocationList(), config, server).poll_once()

    assert server.calls == 0


def test_parse_keeps_the_later_revoked_at() -> None:
    parsed = parse_revocations(listing(entry(revoked_at=5), entry(revoked_at=9)))

    assert parsed == {(SUB_HASH, CLIENT_HASH): 9}


def test_config_from_env_reads_the_poll_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in {
        "GUARD_CORE_MCP_PUBLIC_URL": "https://mcp.example.test",
        "GUARD_CORE_MCP_OAUTH_ISSUER": "https://api.example.test",
        "GUARD_CORE_MCP_OAUTH_JWKS": "{}",
        "GUARD_CORE_MCP_REVOCATIONS_URL": URL,
        "GUARD_CORE_MCP_REVOCATIONS_TOKEN": POLL_TOKEN,
    }.items():
        monkeypatch.setenv(name, value)
    default = HostingConfig.from_env()
    monkeypatch.setenv("GUARD_CORE_MCP_REVOCATIONS_INTERVAL", "1")
    floored = HostingConfig.from_env()
    monkeypatch.setenv("GUARD_CORE_MCP_REVOCATIONS_INTERVAL", "45")
    set_ = HostingConfig.from_env()
    monkeypatch.delenv("GUARD_CORE_MCP_REVOCATIONS_URL")
    monkeypatch.delenv("GUARD_CORE_MCP_REVOCATIONS_TOKEN")
    unset = HostingConfig.from_env()

    assert (default.revocations_url, default.revocations_token) == (URL, POLL_TOKEN)
    assert (default.revocations_interval, floored.revocations_interval) == (30.0, 5.0)
    assert set_.revocations_interval == 45.0
    assert (unset.revocations_url, unset.revocations_token) == (None, None)


class StubHandler(BaseHTTPRequestHandler):
    seen_auth: list[str | None] = []

    def do_GET(self) -> None:
        StubHandler.seen_auth.append(self.headers.get("Authorization"))
        status = 200 if self.path.startswith("/ok") else 500
        body = json.dumps(listing(entry())).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        return


@pytest.fixture
def stub_server() -> Iterator[str]:
    server = HTTPServer(("127.0.0.1", 0), StubHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()
    thread.join()


def test_default_fetch_talks_to_a_loopback_endpoint(stub_server: str) -> None:
    document = _http_fetch(f"{stub_server}/ok?x=1", POLL_TOKEN)

    assert parse_revocations(document) == {(SUB_HASH, CLIENT_HASH): REVOKED_AT}
    assert StubHandler.seen_auth[-1] == f"Bearer {POLL_TOKEN}"
    with pytest.raises(RuntimeError, match="500"):
        _http_fetch(f"{stub_server}/fail", POLL_TOKEN)
    with pytest.raises(ValueError, match="http"):
        _http_fetch("file:///etc/passwd", POLL_TOKEN)
    with pytest.raises(OSError):
        _http_fetch("https://127.0.0.1:9/", POLL_TOKEN)
