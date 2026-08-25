"""Shared pytest fixtures for the discord_limits test suite.

The tests never talk to the real Discord API. Instead a small aiohttp app is
started on an ephemeral port and the client's ``_base_url`` is pointed at it,
so the full request path (session, rate-limit buckets, retries, header
handling) is exercised against controllable responses.
"""

import asyncio

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

import discord_limits


@pytest.fixture
async def make_client():
    """Factory that starts a fake Discord server and returns a client for it.

    Usage::

        client = await make_client([("GET", "/ok", handler)])
    """
    servers = []
    clients = []

    async def _make(routes, **client_kwargs):
        app = web.Application()
        for method, path, handler in routes:
            app.router.add_route(method, path, handler)
        server = TestServer(app)
        await server.start_server()
        servers.append(server)

        client = discord_limits.DiscordClient(
            "TESTTOKEN", "bot", suppress_warnings=True, **client_kwargs
        )
        client._base_url = str(server.make_url("")).rstrip("/")
        clients.append(client)
        return client

    yield _make

    for client in clients:
        await client.close()
    for server in servers:
        await server.close()


@pytest.fixture
def capture_client():
    """Return ``(client, calls)`` where ``_request`` is replaced by a recorder.

    Useful for asserting exactly what a path helper builds (method, path,
    body, params, headers) without any network activity.
    """
    client = discord_limits.DiscordClient("TESTTOKEN", "bot", suppress_warnings=True)
    calls = []

    async def fake_request(
        method,
        path,
        *,
        headers=None,
        json=None,
        params=None,
        auth=True,
        metadata=None,
        _attempts=0,
    ):
        calls.append(
            {
                "method": method,
                "path": path,
                "headers": headers,
                "json": json,
                "params": params,
                "auth": auth,
                "metadata": metadata,
            }
        )
        return None

    client._request = fake_request  # type: ignore[assignment]
    return client, calls


@pytest.fixture
def sleep_spy(monkeypatch):
    """Record every ``asyncio.sleep`` duration and return (almost) instantly.

    Lets retry/backoff tests assert *how long* the client intended to wait
    without actually waiting. Do not use it in tests that rely on real timing.
    """
    real_sleep = asyncio.sleep
    calls = []

    async def fake_sleep(delay, *args, **kwargs):
        calls.append(delay)
        await real_sleep(0)  # still yield to the loop, but don't wait

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    return calls
