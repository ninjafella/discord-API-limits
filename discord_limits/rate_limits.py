import asyncio
import datetime
from typing import Dict, Optional, Any

from aiolimiter import AsyncLimiter

from .types import BucketHash, PathStr


class BucketHandler:
    """A handler for Discord API rate limit buckets.

    Attributes
    ----------
    limit : Optional[int]
        The maximum number of requests allowed in this bucket.
    remaining : Optional[int]
        The number of requests remaining in this bucket.
    reset : Optional[datetime.datetime]
        When the rate limit resets.
    retry_after : Optional[float]
        How long to wait before retrying if rate limited.
    bucket_hash : str
        The bucket hash from Discord.
    """

    def __init__(self) -> None:
        self.limit: Optional[int] = None
        self.remaining: Optional[int] = None
        self.reset: Optional[datetime.datetime] = None
        self.retry_after: Optional[float] = None
        self.bucket_hash: str = ""
        # ``_lock`` is *set* while the bucket is usable and *cleared* while it is
        # cooling down after a 429.
        self._lock: asyncio.Event = asyncio.Event()
        self._lock.set()

    def lock_for(self, retry_after: float) -> None:
        """Block the bucket for ``retry_after`` seconds.

        The lock is cleared *synchronously* (so a concurrent request cannot slip
        through before the cooldown starts) and released by a background task
        once the cooldown elapses.
        """
        self._lock.clear()
        asyncio.ensure_future(self._unlock_after(retry_after))

    async def _unlock_after(self, retry_after: float) -> None:
        try:
            if retry_after and retry_after > 0:
                await asyncio.sleep(retry_after)
        finally:
            self._lock.set()

    async def __aenter__(self) -> "BucketHandler":
        # Wait out any active cooldown from a previous 429.
        await self._lock.wait()

        # Proactively wait if the bucket is known to be exhausted.
        if (
            self.remaining is not None
            and self.remaining <= 0
            and self.reset is not None
        ):
            now = datetime.datetime.now(datetime.timezone.utc)
            to_wait = (self.reset - now).total_seconds()
            if to_wait > 0:
                await asyncio.sleep(to_wait)

        # Reserve a slot to reduce overshoot when many requests share a bucket
        # before a fresh response updates ``remaining``.
        if self.remaining is not None and self.remaining > 0:
            self.remaining -= 1
        return self

    async def __aexit__(self, *args: Any) -> None:
        pass


class ClientRateLimits:
    """Manages rate limits for Discord API requests.

    Attributes
    ----------
    buckets : Dict[BucketHash, BucketHandler]
        Maps bucket hashes to their handlers.
    bucket_relations : Dict[PathStr, BucketHash]
        Maps API paths to their bucket hashes.
    global_limiter : AsyncLimiter
        Limiter for global rate limits (50 requests per second).
    """

    def __init__(self) -> None:
        self.buckets: Dict[BucketHash, BucketHandler] = {}
        self.bucket_relations: Dict[PathStr, BucketHash] = {}
        self.global_limiter: AsyncLimiter = AsyncLimiter(50, 1)
        # Serialises the first request to an as-yet-unknown bucket path so
        # concurrent callers don't all probe it at once.
        self._path_locks: Dict[PathStr, asyncio.Lock] = {}

    def get_path_lock(self, path: PathStr) -> asyncio.Lock:
        """Return (creating if needed) the discovery lock for a path."""
        lock = self._path_locks.get(path)
        if lock is None:
            lock = asyncio.Lock()
            self._path_locks[path] = lock
        return lock

    def update_bucket_relations(
        self, old_hash: BucketHash, new_hash: BucketHash
    ) -> None:
        """Updates bucket relations when a bucket hash changes.

        Parameters
        ----------
        old_hash : BucketHash
            The previous bucket hash.
        new_hash : BucketHash
            The new bucket hash.
        """
        if old_hash == new_hash:
            return
        for path, bucket_hash in self.bucket_relations.items():
            if bucket_hash == old_hash:
                self.bucket_relations[path] = new_hash

        if old_hash in self.buckets:
            self.buckets[new_hash] = self.buckets.pop(old_hash)

    def get_bucket(self, bucket_hash: BucketHash) -> Optional[BucketHandler]:
        """Gets a bucket handler for the given bucket hash."""
        return self.buckets.get(bucket_hash)

    def get_bucket_from_path(self, path: PathStr) -> Optional[BucketHandler]:
        """Gets a bucket handler for the given path."""
        bucket_hash = self.bucket_relations.get(path)
        if bucket_hash is not None:
            return self.buckets.get(bucket_hash)
        return None

    def create_bucket(self, bucket_hash: BucketHash) -> BucketHandler:
        """Creates a new bucket handler."""
        bucket = BucketHandler()
        bucket.bucket_hash = bucket_hash
        self.buckets[bucket_hash] = bucket
        return bucket
