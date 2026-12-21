"""Unit tests for BucketHandler, ClientRateLimits and route keys."""

import asyncio
import gc
import time

import pytest

from discord_limits.rate_limits import BucketHandler, ClientRateLimits, _route_key


def _headers(limit=5, remaining=5, reset_after=5.0, bucket="h", reset=None):
    """Rate-limit headers as Discord sends them (all strings)."""
    if reset is None:
        reset = time.time() + reset_after
    return {
        "X-RateLimit-Limit": str(limit),
        "X-RateLimit-Remaining": str(remaining),
        "X-RateLimit-Reset": str(reset),
        "X-RateLimit-Reset-After": str(reset_after),
        "X-RateLimit-Bucket": bucket,
    }


# --------------------------------------------------------------------------- #
#   Route keys
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "method, path, route, major",
    [
        ("POST", "/channels/123/messages", "POST /channels/{id}/messages", "channels/123"),
        ("GET", "/channels/9/messages/55", "GET /channels/{id}/messages/{id}", "channels/9"),
        ("GET", "/guilds/4/members/7", "GET /guilds/{id}/members/{id}", "guilds/4"),
        ("GET", "/users/@me", "GET /users/@me", ""),
        ("GET", "/applications/1/commands", "GET /applications/{id}/commands", ""),
        (
            "PUT",
            "/channels/1/messages/2/reactions/%F0%9F%91%80/@me",
            "PUT /channels/{id}/messages/{id}/reactions/{emoji}/@me",
            "channels/1",
        ),
    ],
)
def test_route_key(method, path, route, major):
    assert _route_key(method, path) == (route, major)


def test_route_key_reactions_share_a_route_across_emojis():
    a = _route_key("PUT", "/channels/1/messages/2/reactions/googly:123/@me")
    b = _route_key("PUT", "/channels/1/messages/2/reactions/%F0%9F%91%80/@me")
    assert a == b


def test_route_key_webhook_token_is_part_of_major_but_hashed():
    route, major = _route_key("POST", "/webhooks/5/secret-token")
    assert route == "POST /webhooks/{id}/{token}"
    assert major.startswith("webhooks/5/")
    assert "secret-token" not in major
    # Different tokens for the same webhook/application are separate.
    assert major != _route_key("POST", "/webhooks/5/other-token")[1]


def test_route_key_metadata_separates_routes():
    plain, _ = _route_key("DELETE", "/channels/1/messages/2")
    tagged, _ = _route_key("DELETE", "/channels/1/messages/2", "sub-10-seconds")
    assert plain != tagged


# --------------------------------------------------------------------------- #
#   BucketHandler
# --------------------------------------------------------------------------- #


async def _use(bucket, headers=None):
    """Make one request on ``bucket``, recording ``headers`` as its response."""
    async with bucket:
        if headers is not None:
            bucket._update(headers)


async def test_first_request_learns_the_limits():
    bucket = BucketHandler("k")
    await _use(bucket, _headers(limit=5, remaining=4))
    assert bucket.limit == 5
    assert bucket.remaining == 4


async def test_entering_reserves_a_slot():
    bucket = BucketHandler("k")
    await _use(bucket, _headers(remaining=3))
    async with bucket:
        assert bucket.remaining == 2


async def test_waits_until_the_window_ends_when_exhausted():
    bucket = BucketHandler("k")
    await _use(bucket, _headers(limit=1, remaining=0, reset_after=0.15))
    loop = asyncio.get_running_loop()
    start = loop.time()
    await _use(bucket, _headers(limit=1, remaining=0, reset_after=1))
    assert loop.time() - start >= 0.12


async def test_no_burst_after_the_window_ends():
    # Regression: when an exhausted window ended, every waiting request went
    # at once. Now only ``limit`` go until a response reports the new window.
    bucket = BucketHandler("k")
    await _use(bucket, _headers(limit=2, remaining=0, reset_after=0.05))

    entered = []

    async def request(i):
        async with bucket:
            entered.append(i)
            await asyncio.sleep(10)  # Never answered within the test.

    tasks = [asyncio.create_task(request(i)) for i in range(4)]
    await asyncio.sleep(0.3)
    assert len(entered) == 2
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


async def test_late_response_from_an_old_window_is_ignored():
    bucket = BucketHandler("k")
    now = time.time()
    await _use(bucket, _headers(limit=5, remaining=4, reset=now + 10))
    await _use(bucket, _headers(limit=5, remaining=1, reset=now + 10))
    assert bucket.remaining == 1
    # An answer for the previous window (smaller reset) mustn't raise it again.
    await _use(bucket, _headers(limit=5, remaining=4, reset=now + 5))
    assert bucket.remaining <= 1


async def test_same_window_keeps_the_lower_count():
    bucket = BucketHandler("k")
    reset = time.time() + 10
    await _use(bucket, _headers(limit=5, remaining=2, reset=reset))
    # Responses can arrive out of order: a higher count in the same window
    # doesn't win.
    await _use(bucket, _headers(limit=5, remaining=3, reset=reset))
    assert bucket.remaining <= 2


async def test_lock_for_blocks_until_released():
    bucket = BucketHandler("k")
    await _use(bucket, {})
    bucket._lock_for(0.1)
    loop = asyncio.get_running_loop()
    start = loop.time()
    await _use(bucket)
    assert loop.time() - start >= 0.08


async def test_unlock_task_is_kept_and_survives_garbage_collection():
    # Regression: the task that re-opens the bucket wasn't stored, so it could
    # be garbage collected mid-sleep and leave the bucket closed for good.
    bucket = BucketHandler("k")
    await _use(bucket, {})
    bucket._lock_for(0.05)
    assert bucket._unlock_task is not None
    gc.collect()
    await asyncio.wait_for(_use(bucket), timeout=1)


async def test_failed_probe_lets_the_next_request_probe():
    bucket = BucketHandler("k")
    with pytest.raises(OSError):
        async with bucket:
            raise OSError("connection reset")  # No response, nothing learned.
    assert not bucket._known
    await asyncio.wait_for(_use(bucket, _headers()), timeout=1)
    assert bucket._known


# --------------------------------------------------------------------------- #
#   ClientRateLimits
# --------------------------------------------------------------------------- #


async def test_get_bucket_reuses_the_same_handler():
    rl = ClientRateLimits()
    a = rl.get_bucket("GET", "/channels/1/messages/1")
    b = rl.get_bucket("GET", "/channels/1/messages/2")
    assert a is b
    assert rl.get_bucket("GET", "/channels/2/messages/1") is not a


async def test_learn_hash_rekeys_the_bucket():
    rl = ClientRateLimits()
    bucket = rl.get_bucket("GET", "/channels/1/messages")
    assert bucket.key == "GET /channels/{id}/messages:channels/1"
    rl._learn_hash("GET", "/channels/1/messages", None, "abc", bucket)
    assert bucket.key == "abc:channels/1"
    assert rl.buckets == {"abc:channels/1": bucket}
    # Later lookups go straight to the real key.
    assert rl.get_bucket("GET", "/channels/1/messages") is bucket


async def test_learn_hash_keeps_an_existing_bucket_for_a_shared_hash():
    # Regression: re-keying onto a hash another route already held used to
    # overwrite that bucket and lose its state.
    rl = ClientRateLimits()
    first = rl.get_bucket("GET", "/channels/1/messages")
    rl._learn_hash("GET", "/channels/1/messages", None, "same", first)
    second = rl.get_bucket("GET", "/channels/1/pins")
    rl._learn_hash("GET", "/channels/1/pins", None, "same", second)
    assert rl.buckets == {"same:channels/1": first}
    assert rl.get_bucket("GET", "/channels/1/pins") is first


async def test_global_lock_pauses_and_reopens():
    rl = ClientRateLimits()
    rl._lock_global(0.1)
    loop = asyncio.get_running_loop()
    start = loop.time()
    await rl._wait_global()
    assert loop.time() - start >= 0.08


async def test_idle_buckets_are_pruned():
    rl = ClientRateLimits()
    for channel in range(5):
        bucket = rl.get_bucket("GET", f"/channels/{channel}/messages")
        await _use(bucket, {})
    rl._prune()
    assert rl.buckets == {}
