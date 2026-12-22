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


class _Calls(list):
    """The requests a ``capture_client`` recorded, oldest first.

    Set :attr:`reply` to the JSON the fake ``_request`` should answer with.
    It is converted with the ``model``/``many`` the path method asked for,
    just as the real client does, so tests can check the returned models.
    """

    reply = None


@pytest.fixture
def capture_client():
    """Return ``(client, calls)`` where ``_request`` is replaced by a recorder.

    Useful for asserting exactly what a path helper builds (method, path,
    body, params, headers, and the model it asks for) without any network
    activity. Each call returns ``calls.reply`` (default ``None``).
    """
    client = discord_limits.DiscordClient("TESTTOKEN", "bot", suppress_warnings=True)
    calls = _Calls()

    async def fake_request(
        method,
        path,
        *,
        headers=None,
        json=None,
        params=None,
        auth=True,
        metadata=None,
        files=None,
        form_fields=False,
        model=None,
        many=False,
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
                "files": files,
                "form_fields": form_fields,
                "model": model,
                "many": many,
            }
        )
        data = calls.reply
        if model is None or data is None:
            return data
        if many:
            return [model.from_dict(item) for item in data]
        return model.from_dict(data)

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
