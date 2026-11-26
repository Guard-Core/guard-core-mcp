import asyncio
import http.client
import json
import logging
import socket
import threading
import time
from collections.abc import Iterator

import pytest

from guard_core_mcp import hosting
from guard_core_mcp.hosting import (
    HostingConfig,
    RevocationList,
    RevocationPoller,
    _http_fetch,
)

BUDGET = 1.0
MARGIN = 2.0
SUB_HASH = "a" * 64
CLIENT_HASH = "b" * 64
GOOD_BODY = json.dumps(
    {"entries": [{"subject": SUB_HASH, "client": CLIENT_HASH, "revoked_at": 100}]}
).encode()


class TrickleServer:
    """Loopback list endpoint: answers `mode`, one byte every 0.2 s when trickling."""

    def __init__(self) -> None:
        self.mode = "good"
        self._socket = socket.create_server(("127.0.0.1", 0))
        self._closed = False
        self.url = f"http://127.0.0.1:{self._socket.getsockname()[1]}/list"
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        while not self._closed:
            try:
                client, _ = self._socket.accept()
            except OSError:
                return
            threading.Thread(target=self._answer, args=(client,), daemon=True).start()

    def _answer(self, client: socket.socket) -> None:
        head = (
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            b"Content-Length: " + str(len(GOOD_BODY)).encode() + b"\r\n\r\n"
        )
        with client:
            client.recv(4096)
            if self.mode == "good":
                client.sendall(head + GOOD_BODY)
                return
            first, rest = (head, GOOD_BODY) if self.mode == "body" else (b"", head)
            client.sendall(first)
            try:
                for index in range(300):
                    client.sendall((rest + GOOD_BODY)[index : index + 1])
                    time.sleep(0.2)
            except OSError:
                return  # the client shut its end at its deadline

    def close(self) -> None:
        self._closed = True
        self._socket.close()


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Iterator[TrickleServer]:
    monkeypatch.setattr(hosting, "REVOCATION_FETCH_TIMEOUT", BUDGET)
    trickle = TrickleServer()
    yield trickle
    trickle.close()


def make_poller(
    server: TrickleServer, interval: float = 30.0
) -> tuple[RevocationList, RevocationPoller]:
    config = HostingConfig(
        host="127.0.0.1",
        port=8020,
        public_url="https://mcp.example.test",
        oauth_issuer="https://api.example.test",
        oauth_audience="https://mcp.example.test",
        oauth_scope="mcp",
        jwks_url=None,
        jwks_inline="{}",
        revocations_url=server.url,
        revocations_token="synthetic-poll-token",
        revocations_interval=interval,
    )
    revocations = RevocationList()
    return revocations, RevocationPoller(revocations, config)


@pytest.mark.parametrize("mode", ["headers", "body"])
def test_trickled_answer_ends_within_the_budget(
    server: TrickleServer, mode: str
) -> None:
    server.mode = mode
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        _http_fetch(server.url, "synthetic-poll-token")

    assert time.monotonic() - started < BUDGET + MARGIN


async def test_stalled_poll_is_an_outage_that_keeps_the_list_and_recovers(
    server: TrickleServer, caplog: pytest.LogCaptureFixture
) -> None:
    revocations, poller = make_poller(server)
    caplog.set_level(logging.INFO, logger="guard_core_mcp.hosting")
    await poller.poll_once()
    assert revocations.refuses("x", "y", 1) is False
    assert revocations._entries == {(SUB_HASH, CLIENT_HASH): 100}

    server.mode = "body"
    started = time.monotonic()
    await poller.poll_once()
    assert time.monotonic() - started < BUDGET + MARGIN
    assert revocations._entries == {(SUB_HASH, CLIENT_HASH): 100}
    assert [r.getMessage() for r in caplog.records] == [
        "revocation poll failed (TimeoutError); keeping the last good list"
    ]

    server.mode = "good"
    await poller.poll_once()
    assert caplog.records[-1].getMessage() == "revocation poll recovered"
    assert len(caplog.records) == 2


async def test_at_most_one_fetch_thread_over_five_trickled_intervals(
    server: TrickleServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(hosting, "REVOCATION_FETCH_TIMEOUT", 0.4)
    server.mode = "body"
    _, poller = make_poller(server, interval=0.05)
    in_flight = peak = 0
    lock = threading.Lock()
    calls = 0

    def counting_fetch(url: str, token: str) -> object:
        nonlocal in_flight, peak, calls
        with lock:
            in_flight += 1
            peak = max(peak, in_flight)
            calls += 1
        try:
            return _http_fetch(url, token)
        finally:
            with lock:
                in_flight -= 1

    poller._fetch = counting_fetch
    poller.start()
    peak_watchdogs = 0
    while calls < 5 or in_flight:
        peak_watchdogs = max(
            peak_watchdogs,
            sum(t.name == "revocation-watchdog" for t in threading.enumerate()),
        )
        await asyncio.sleep(0.02)
    await poller.stop()

    assert (calls >= 5, peak, peak_watchdogs) == (True, 1, 1)


def test_watchdog_firing_before_the_socket_exists_still_ends_the_fetch(
    server: TrickleServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    server.mode = "body"
    monkeypatch.setattr(hosting, "REVOCATION_FETCH_TIMEOUT", 0.3)
    real_connect = http.client.HTTPConnection.connect

    def slow_connect(self: http.client.HTTPConnection) -> None:
        time.sleep(0.6)
        real_connect(self)

    monkeypatch.setattr(http.client.HTTPConnection, "connect", slow_connect)
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        _http_fetch(server.url, "synthetic-poll-token")

    assert time.monotonic() - started < 0.3 + 0.6 + 0.5
