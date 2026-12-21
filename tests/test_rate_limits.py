"""Unit tests for BucketHandler and ClientRateLimits."""

import asyncio
import datetime

from discord_limits.rate_limits import BucketHandler, ClientRateLimits


async def test_bucket_reserves_a_slot_on_entry():
    bh = BucketHandler()
    bh.remaining = 3
    async with bh:
        pass
    assert bh.remaining == 2


async def test_bucket_does_not_reserve_below_zero():
    bh = BucketHandler()
    bh.remaining = 0
    bh.reset = datetime.datetime.now(datetime.timezone.utc)  # already elapsed
    async with bh:
        pass
    assert bh.remaining == 0


async def test_bucket_waits_when_exhausted():
    bh = BucketHandler()
    bh.remaining = 0
    bh.reset = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(
        seconds=0.15
    )
    start = asyncio.get_running_loop().time()
    async with bh:
        pass
    elapsed = asyncio.get_running_loop().time() - start
    assert elapsed >= 0.1


async def test_bucket_lock_blocks_until_released():
    bh = BucketHandler()
    bh._lock_for(0.1)  # simulate a 429 cooldown
    start = asyncio.get_running_loop().time()
    async with bh:  # __aenter__ waits on the lock
        pass
    elapsed = asyncio.get_running_loop().time() - start
    assert elapsed >= 0.08


def test_update_bucket_relations_remaps_paths_and_buckets():
    rl = ClientRateLimits()
    bh = BucketHandler()
    bh.bucket_hash = "old"
    rl.buckets["old"] = bh
    rl.bucket_relations["GET:/x"] = "old"

    rl._update_bucket_relations("old", "new")

    assert rl.bucket_relations["GET:/x"] == "new"
    assert "new" in rl.buckets
    assert "old" not in rl.buckets


def test_update_bucket_relations_noop_when_unchanged():
    rl = ClientRateLimits()
    bh = BucketHandler()
    rl.buckets["h"] = bh
    rl.bucket_relations["GET:/x"] = "h"
    rl._update_bucket_relations("h", "h")
    assert rl.buckets["h"] is bh


def test_get_path_lock_is_stable():
    rl = ClientRateLimits()
    lock1 = rl._get_path_lock("GET:/x")
    lock2 = rl._get_path_lock("GET:/x")
    assert lock1 is lock2
    assert isinstance(lock1, asyncio.Lock)


def test_get_bucket_from_path():
    rl = ClientRateLimits()
    bh = rl._create_bucket("hash1")
    rl.bucket_relations["GET:/x"] = "hash1"
    assert rl.get_bucket_from_path("GET:/x") is bh
    assert rl.get_bucket_from_path("GET:/missing") is None
