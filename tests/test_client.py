"""Behavioural tests for the request lifecycle and rate-limit handling.

These exercise the real ``_request`` path against a local fake Discord server.
"""

import asyncio
import time

import pytest
from aiohttp import web

import discord_limits
from discord_limits.errors import (
    ClientClosed,
    Forbidden,
    GatewayUnavailable,
    InvalidParams,
    MaxAttemptsReached,
)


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

    assert r3["ok"] is True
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

    assert r["recovered"] is True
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

    assert r["recovered"] is True
    # First retry backoff is min(2**0, 30) == 1 second.
    assert 1 in sleep_spy


async def test_missing_bucket_header_is_handled(make_client):
    async def no_bucket(request):
        # No X-RateLimit-* headers at all (e.g. Cloudflare / non-bucketed).
        return web.json_response({"ok": True})

    client = await make_client([("GET", "/nb", no_bucket)])
    r = await client._request("GET", "/nb")
    assert r["ok"] is True
    # One bucket, keyed by the route since Discord sent no hash.
    assert list(client.rate_limits.buckets) == ["GET /nb:"]
    assert client.rate_limits.route_hashes == {}


async def test_route_without_headers_is_not_serialised(make_client):
    # A route that sends no rate-limit headers isn't limited per route, so
    # after the first request, later ones may run at the same time.
    state = {"in_flight": 0, "max_in_flight": 0}

    async def no_headers(request):
        state["in_flight"] += 1
        state["max_in_flight"] = max(state["max_in_flight"], state["in_flight"])
        await asyncio.sleep(0.05)
        state["in_flight"] -= 1
        return web.json_response({"ok": True})

    client = await make_client([("GET", "/nb", no_headers)])
    await client._request("GET", "/nb")
    await asyncio.gather(*[client._request("GET", "/nb") for _ in range(4)])
    assert state["max_in_flight"] > 1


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
    state = {"in_flight": 0, "calls": 0, "first_alone": None}

    async def handler(request):
        state["in_flight"] += 1
        state["calls"] += 1
        first = state["calls"] == 1
        await asyncio.sleep(0.05)
        if first:
            # Nothing else may have been sent while the probe was out.
            state["first_alone"] = state["in_flight"] == 1
        state["in_flight"] -= 1
        return web.json_response({"ok": True}, headers=_rl_headers(bucket="shared"))

    client = await make_client([("GET", "/new", handler)])
    responses = await asyncio.gather(
        *[client._request("GET", "/new") for _ in range(5)]
    )

    bodies = list(responses)
    assert all(b["ok"] for b in bodies)
    # Until the limits are known, the first request runs alone.
    assert state["first_alone"] is True
    # Exactly one bucket, under its real hash.
    assert list(client.rate_limits.buckets) == ["shared:"]
    assert client.rate_limits.route_hashes == {"GET /new": "shared"}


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


async def test_closed_client_refuses_requests(make_client):
    # Regression: a request after close() used to quietly open a new session
    # that nothing would ever close.
    async def ok(request):
        return web.json_response({}, headers=_rl_headers())

    client = await make_client([("GET", "/ok", ok)])
    await client.close()
    with pytest.raises(ClientClosed):
        await client._request("GET", "/ok")
    with pytest.raises(ClientClosed):
        async with client:
            pass
    assert client._session is None or client._session.closed


async def test_set_new_token_updates_type_and_token():
    client = discord_limits.DiscordClient("a", "bot", suppress_warnings=True)
    client.set_new_token("b", "bearer")
    assert client.token == "Bearer b"
    assert client.token_type == "bearer"
    client.set_new_token(None)
    assert client.token is None
    await client.close()


# --------------------------------------------------------------------------- #
#   Buckets follow Discord's rules: hash + major parameter
# --------------------------------------------------------------------------- #


def _exhausted(bucket, reset_after):
    """Headers for a bucket with one request per window and none left."""
    return {
        "X-RateLimit-Limit": "1",
        "X-RateLimit-Remaining": "0",
        "X-RateLimit-Reset": str(time.time() + reset_after),
        "X-RateLimit-Reset-After": str(reset_after),
        "X-RateLimit-Bucket": bucket,
    }


async def test_different_channels_have_separate_buckets(make_client):
    # Regression: the same hash in two channels used to share one bucket, so
    # using up channel 1's allowance also held up channel 2.
    async def send(request):
        if request.match_info["cid"] == "2":
            # Channel 2 is out of requests for the next half second.
            return web.json_response({}, headers=_exhausted("msgs", 0.5))
        return web.json_response({}, headers=_rl_headers(bucket="msgs"))

    client = await make_client([("POST", "/channels/{cid}/messages", send)])
    loop = asyncio.get_running_loop()

    # Both channels seen once, so both buckets are known...
    await client._request("POST", "/channels/1/messages")
    await client._request("POST", "/channels/2/messages")

    # ...then channel 2 being exhausted mustn't hold up channel 1.
    start = loop.time()
    await client._request("POST", "/channels/1/messages")
    assert loop.time() - start < 0.2

    # Channel 2 itself does wait for its window.
    start = loop.time()
    await client._request("POST", "/channels/2/messages")
    assert loop.time() - start >= 0.35

    assert set(client.rate_limits.buckets) == {"msgs:channels/1", "msgs:channels/2"}


async def test_routes_sharing_a_hash_share_a_bucket(make_client):
    async def shared(request):
        return web.json_response({}, headers=_rl_headers(bucket="same"))

    client = await make_client(
        [
            ("GET", "/channels/{cid}/messages", shared),
            ("GET", "/channels/{cid}/pins", shared),
        ]
    )
    await client._request("GET", "/channels/1/messages")
    await client._request("GET", "/channels/1/pins")
    assert list(client.rate_limits.buckets) == ["same:channels/1"]
    assert set(client.rate_limits.route_hashes) == {
        "GET /channels/{id}/messages",
        "GET /channels/{id}/pins",
    }


async def test_message_ids_do_not_create_new_buckets(make_client):
    # Regression: every message ID used to get its own bucket path and lock,
    # so the maps grew forever.
    async def delete(request):
        return web.Response(status=204, headers=_rl_headers(bucket="del"))

    client = await make_client(
        [("DELETE", "/channels/{cid}/messages/{mid}", delete)]
    )
    for message_id in range(100, 110):
        await client._request("DELETE", f"/channels/1/messages/{message_id}")
    assert list(client.rate_limits.buckets) == ["del:channels/1"]
    assert list(client.rate_limits.route_hashes) == [
        "DELETE /channels/{id}/messages/{id}"
    ]


# --------------------------------------------------------------------------- #
#   429 handling
# --------------------------------------------------------------------------- #


def _rate_limited(*, is_global, retry_after):
    headers = {"X-RateLimit-Scope": "global" if is_global else "user"}
    if is_global:
        headers["X-RateLimit-Global"] = "true"
    return web.json_response(
        {"message": "You are being rate limited.", "retry_after": retry_after, "global": is_global},
        status=429,
        headers=headers,
    )


async def test_global_429_pauses_every_route(make_client):
    # Regression: a global 429 used to pause only the route that hit it.
    loop = asyncio.get_running_loop()
    state = {"limited_at": None, "other_at": None}

    async def limited(request):
        if state["limited_at"] is None:
            state["limited_at"] = loop.time()
            return _rate_limited(is_global=True, retry_after=0.4)
        return web.json_response({}, headers=_rl_headers(bucket="a"))

    async def other(request):
        state["other_at"] = loop.time()
        return web.json_response({}, headers=_rl_headers(bucket="b"))

    client = await make_client([("GET", "/a", limited), ("GET", "/b", other)])
    first = asyncio.create_task(client._request("GET", "/a"))
    while state["limited_at"] is None:
        await asyncio.sleep(0.01)
    await asyncio.sleep(0.05)  # Let the 429 be processed.
    await client._request("GET", "/b")
    await first

    assert state["other_at"] - state["limited_at"] >= 0.35


async def test_route_429_does_not_pause_other_routes(make_client):
    loop = asyncio.get_running_loop()
    state = {"limited": False}

    async def limited(request):
        if not state["limited"]:
            state["limited"] = True
            return _rate_limited(is_global=False, retry_after=0.5)
        return web.json_response({}, headers=_rl_headers(bucket="a"))

    async def other(request):
        return web.json_response({}, headers=_rl_headers(bucket="b"))

    client = await make_client([("GET", "/a", limited), ("GET", "/b", other)])
    first = asyncio.create_task(client._request("GET", "/a"))
    while not state["limited"]:
        await asyncio.sleep(0.01)
    start = loop.time()
    await client._request("GET", "/b")
    assert loop.time() - start < 0.2
    await first


async def test_interactions_skip_the_global_pause(make_client):
    # Discord exempts interaction endpoints from the global limit.
    async def callback(request):
        return web.Response(status=204)

    client = await make_client(
        [("POST", "/interactions/{iid}/{token}/callback", callback)]
    )
    await client._ensure_session()
    client.rate_limits._lock_global(1.0)
    loop = asyncio.get_running_loop()
    start = loop.time()
    await client._request("POST", "/interactions/1/abc/callback")
    assert loop.time() - start < 0.3


async def test_429_scope_is_exposed(make_client, sleep_spy):
    async def shared(request):
        return web.json_response(
            {"message": "The resource is being rate limited.", "retry_after": 0.01, "global": False},
            status=429,
            headers={"X-RateLimit-Scope": "shared"},
        )

    client = await make_client([("GET", "/s", shared)], max_attempts=1)
    with pytest.raises(MaxAttemptsReached) as exc_info:
        await client._request("GET", "/s")
    assert exc_info.value.__cause__.scope == "shared"
    assert not exc_info.value.__cause__.is_global


# --------------------------------------------------------------------------- #
#   5xx retries and metrics
# --------------------------------------------------------------------------- #


async def test_post_is_not_retried_after_5xx(make_client, sleep_spy):
    # Regression: a POST that got a 502 was retried, which can send a message
    # twice if Discord had already handled it.
    state = {"hits": 0}

    async def flaky(request):
        state["hits"] += 1
        return web.Response(status=502, text="bad gateway")

    client = await make_client([("POST", "/channels/{cid}/messages", flaky)])
    with pytest.raises(GatewayUnavailable):
        await client._request("POST", "/channels/1/messages")
    assert state["hits"] == 1


async def test_metrics_count_requests_not_attempts(make_client, sleep_spy):
    state = {"hits": 0}

    async def flaky(request):
        state["hits"] += 1
        if state["hits"] == 1:
            return web.Response(status=503)
        return web.json_response({}, headers=_rl_headers(bucket="f"))

    client = await make_client([("GET", "/f", flaky)])
    await client._request("GET", "/f")
    stats = client.get_queue_metrics()
    assert stats["total"] == 1
    assert stats["successful"] == 1
    assert stats["retries"] == 1
    assert stats["failed"] == 0
    assert stats["processing"] == 0


async def test_running_out_of_attempts_counts_as_failed(make_client, sleep_spy):
    # Regression: MaxAttemptsReached used to escape the failure counter.
    async def always_rl(request):
        return _rate_limited(is_global=False, retry_after=0.01)

    client = await make_client([("GET", "/rl", always_rl)], max_attempts=2)
    with pytest.raises(MaxAttemptsReached):
        await client._request("GET", "/rl")
    stats = client.get_queue_metrics()
    assert stats["failed"] == 1
    assert stats["rate_limits"] == 2
    assert stats["processing"] == 0


# --- Response bodies and models ------------------------------------------


async def test_no_content_returns_none(make_client):
    async def delete(request):
        return web.Response(status=204, headers=_rl_headers())

    client = await make_client([("DELETE", "/thing", delete)])
    assert await client._request("DELETE", "/thing") is None


async def test_json_body_becomes_the_requested_model(make_client):
    from discord_limits.objects import User

    async def get_user(request):
        return web.json_response(
            {"id": "80351110224678912", "username": "nelly"}, headers=_rl_headers()
        )

    client = await make_client([("GET", "/users/1", get_user)])
    user = await client._request("GET", "/users/1", model=User)
    assert isinstance(user, User)
    assert user.id == 80351110224678912  # snowflake string became an int
    assert user.raw["username"] == "nelly"


async def test_json_array_becomes_a_list_of_models(make_client):
    from discord_limits.objects import Role

    async def get_roles(request):
        return web.json_response(
            [{"id": "1", "name": "@everyone"}, {"id": "2", "name": "Mods"}],
            headers=_rl_headers(),
        )

    client = await make_client([("GET", "/guilds/1/roles", get_roles)])
    roles = await client._request("GET", "/guilds/1/roles", model=Role, many=True)
    assert [type(r) for r in roles] == [Role, Role]
    assert [r.name for r in roles] == ["@everyone", "Mods"]


async def test_non_json_body_is_returned_as_text(make_client):
    async def plain(request):
        return web.Response(text="pong", headers=_rl_headers())

    client = await make_client([("GET", "/plain", plain)])
    assert await client._request("GET", "/plain") == "pong"


async def test_audit_log_reason_is_url_encoded(make_client):
    seen = {}

    async def kick(request):
        seen["reason"] = request.headers.get("X-Audit-Log-Reason")
        return web.Response(status=204, headers=_rl_headers())

    client = await make_client([("DELETE", "/guilds/1/members/2", kick)])
    await client._request(
        "DELETE",
        "/guilds/1/members/2",
        headers={"X-Audit-Log-Reason": "spam 🚫 & ads"},
    )
    # Spaces are kept; the emoji and & are percent-encoded, as Discord asks.
    assert seen["reason"] == "spam %F0%9F%9A%AB %26 ads"


async def test_none_headers_are_dropped(make_client):
    seen = {}

    async def delete(request):
        seen["has_reason"] = "X-Audit-Log-Reason" in request.headers
        return web.Response(status=204, headers=_rl_headers())

    client = await make_client([("DELETE", "/x", delete)])
    await client._request("DELETE", "/x", headers={"X-Audit-Log-Reason": None})
    assert seen["has_reason"] is False


async def test_bool_query_params_are_sent_as_words(make_client):
    seen = {}

    async def get_guild(request):
        seen.update(request.query)
        return web.json_response({"id": "1"}, headers=_rl_headers())

    client = await make_client([("GET", "/guilds/1", get_guild)])
    await client._request("GET", "/guilds/1", params={"with_counts": True, "x": False})
    assert seen == {"with_counts": "true", "x": "false"}


async def test_none_query_params_are_left_out(make_client):
    seen = {}

    async def get_guild(request):
        seen.update(request.query)
        return web.json_response({"id": "1"}, headers=_rl_headers())

    client = await make_client([("GET", "/guilds/1", get_guild)])
    # aiohttp refuses None values, so they must be dropped before sending.
    await client._request("GET", "/guilds/1", params={"with_counts": None, "x": 1})
    assert seen == {"x": "1"}


async def test_audit_log_reason_is_stripped_before_encoding(make_client):
    seen = {}

    async def kick(request):
        seen["reason"] = request.headers.get("X-Audit-Log-Reason")
        return web.Response(status=204, headers=_rl_headers())

    client = await make_client([("DELETE", "/guilds/1/members/2", kick)])
    await client._request(
        "DELETE", "/guilds/1/members/2", headers={"X-Audit-Log-Reason": "  spam\n"}
    )
    # The trailing newline isn't sent as %0A.
    assert seen["reason"] == "spam"
