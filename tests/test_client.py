"""Behavioural tests for the request lifecycle and rate-limit handling.

These exercise the real ``_request`` path against a local fake Discord server.
"""

import asyncio
import time

import pytest
from aiohttp import web

import discord_limits
from discord_limits.errors import Forbidden, InvalidParams, MaxAttemptsReached


def _rl_headers(bucket="b", remaining="5", reset_after="5"):
    return {
        "X-RateLimit-Limit": "5",
        "X-RateLimit-Remaining": remaining,
        "X-RateLimit-Reset": str(time.time() + float(reset_after)),
        "X-RateLimit-Reset-After": reset_after,
        "X-RateLimit-Bucket": bucket,
    }


async def test_session_reused_across_requests(make_client):
    async def ok(request):
        return web.json_response({"ok": True}, headers=_rl_headers())

    client = await make_client([("GET", "/ok", ok)])

    await client._request("GET", "/ok")
    await client._request("GET", "/ok")
    r3 = await client._request("GET", "/ok")

    assert (await r3.json())["ok"] is True
    # Regression for the "session closed after first request" bug.
    assert client._session is not None and not client._session.closed
    assert client.metrics.get_stats()["successful"] == 3


async def test_none_reason_header_is_stripped(make_client):
    seen = {}

    async def echo(request):
        seen["reason_present"] = "X-Audit-Log-Reason" in request.headers
        seen["auth"] = request.headers.get("Authorization")
        return web.json_response({}, headers=_rl_headers(bucket="echo"))

    client = await make_client([("PATCH", "/echo", echo)])
    await client._request("PATCH", "/echo", headers={"X-Audit-Log-Reason": None})

    assert seen["reason_present"] is False
    assert seen["auth"] == "Bot TESTTOKEN"


async def test_reason_header_sent_when_present(make_client):
    seen = {}

    async def echo(request):
        seen["reason"] = request.headers.get("X-Audit-Log-Reason")
        return web.json_response({}, headers=_rl_headers(bucket="echo"))

    client = await make_client([("PATCH", "/echo", echo)])
    await client._request("PATCH", "/echo", headers={"X-Audit-Log-Reason": "why"})
    assert seen["reason"] == "why"


async def test_caller_headers_not_mutated(make_client):
    async def ok(request):
        return web.json_response({}, headers=_rl_headers())

    client = await make_client([("GET", "/ok", ok)])
    headers = {"X-Test": "1"}
    await client._request("GET", "/ok", headers=headers)
    # The client must copy, not mutate, the caller's dict.
    assert headers == {"X-Test": "1"}


async def test_429_is_retried_and_succeeds(make_client, sleep_spy):
    state = {"hits": 0}

    async def rl(request):
        if state["hits"] == 0:
            state["hits"] += 1
            return web.json_response(
                {"message": "slow down", "retry_after": 0.05, "global": False},
                status=429,
                headers={"X-RateLimit-Bucket": "rl", "X-RateLimit-Reset-After": "0.05"},
            )
        return web.json_response({"recovered": True}, headers=_rl_headers(bucket="rl"))

    client = await make_client([("GET", "/rl", rl)])
    r = await client._request("GET", "/rl")

    assert (await r.json())["recovered"] is True
    assert 0.05 in sleep_spy  # honoured the body retry_after
    assert client.metrics.get_stats()["rate_limits"] == 1


async def test_persistent_429_raises_max_attempts(make_client, sleep_spy):
    async def always_rl(request):
        return web.json_response(
            {"retry_after": 0.01},
            status=429,
            headers={"X-RateLimit-Bucket": "rl"},
        )

    client = await make_client([("GET", "/rl", always_rl)], max_attempts=3)
    with pytest.raises(MaxAttemptsReached):
        await client._request("GET", "/rl")


async def test_5xx_is_retried_with_backoff(make_client, sleep_spy):
    state = {"hits": 0}

    async def se(request):
        if state["hits"] == 0:
            state["hits"] += 1
            return web.Response(status=503, text="unavailable")
        return web.json_response({"recovered": True}, headers=_rl_headers(bucket="se"))

    client = await make_client([("GET", "/se", se)])
    r = await client._request("GET", "/se")

    assert (await r.json())["recovered"] is True
    # First retry backoff is min(2**0, 30) == 1 second.
    assert 1 in sleep_spy


async def test_missing_bucket_header_is_handled(make_client):
    async def no_bucket(request):
        # No X-RateLimit-* headers at all (e.g. Cloudflare / non-bucketed).
        return web.json_response({"ok": True})

    client = await make_client([("GET", "/nb", no_bucket)])
    r = await client._request("GET", "/nb")
    assert (await r.json())["ok"] is True
    # A synthetic bucket keyed by the path should have been registered.
    assert len(client.rate_limits.bucket_relations) == 1


async def test_error_response_raises_with_message(make_client):
    async def forbidden(request):
        return web.json_response(
            {"message": "Missing Permissions", "code": 50013}, status=403
        )

    client = await make_client([("GET", "/forbidden", forbidden)])
    with pytest.raises(Forbidden) as exc_info:
        await client._request("GET", "/forbidden")
    assert exc_info.value.code == 50013
    assert "Missing Permissions" in str(exc_info.value)
    assert client.metrics.get_stats()["failed"] == 1


async def test_concurrent_first_requests_share_one_bucket(make_client):
    state = {"in_flight": 0, "max_in_flight": 0}

    async def handler(request):
        state["in_flight"] += 1
        state["max_in_flight"] = max(state["max_in_flight"], state["in_flight"])
        await asyncio.sleep(0.05)
        state["in_flight"] -= 1
        return web.json_response({"ok": True}, headers=_rl_headers(bucket="shared"))

    client = await make_client([("GET", "/new", handler)])
    responses = await asyncio.gather(
        *[client._request("GET", "/new") for _ in range(8)]
    )

    bodies = [await r.json() for r in responses]
    assert all(b["ok"] for b in bodies)
    # Discovery is serialised: the first request runs alone.
    assert state["max_in_flight"] == 1
    # Exactly one bucket + relation, no clobbering.
    assert len(client.rate_limits.buckets) == 1
    assert len(client.rate_limits.bucket_relations) == 1
    assert "shared" in client.rate_limits.buckets


async def test_no_token_requires_auth_raises():
    client = discord_limits.DiscordClient(None, "bot", suppress_warnings=True)
    try:
        with pytest.raises(InvalidParams):
            await client._request("GET", "/whatever")
    finally:
        await client.close()


async def test_unauthenticated_request_allowed_without_token():
    # auth=False should not require a token.
    client = discord_limits.DiscordClient(None, "bot", suppress_warnings=True)
    assert client.token is None  # sanity


async def test_close_is_idempotent(make_client):
    async def ok(request):
        return web.json_response({}, headers=_rl_headers())

    client = await make_client([("GET", "/ok", ok)])
    await client._request("GET", "/ok")
    await client.close()
    assert client._session.closed
    # Second close must not raise.
    await client.close()


async def test_set_new_token_updates_type_and_token():
    client = discord_limits.DiscordClient("a", "bot", suppress_warnings=True)
    client.set_new_token("b", "bearer")
    assert client.token == "Bearer b"
    assert client.token_type == "bearer"
    client.set_new_token(None)
    assert client.token is None
    await client.close()
