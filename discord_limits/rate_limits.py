import asyncio
import datetime
from typing import Dict, Optional, Any

from aiohttp import ClientResponse
from aiolimiter import AsyncLimiter

from .types import BucketHash, PathStr, RateLimitHeaders, BucketInfo


class BucketHandler:
    """A handler for Discord API rate limit buckets.

    Parameters
    ----------
    None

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
    lock : asyncio.Event
        Event for managing concurrent access.
    """

    def __init__(self) -> None:
        self.limit: Optional[int] = None
        self.remaining: Optional[int] = None
        self.reset: Optional[datetime.datetime] = None
        self.retry_after: Optional[float] = None
        self.bucket_hash: str = ""
        self.lock: asyncio.Event = asyncio.Event()
        self.lock.set()

    async def trigger_lock(self) -> None:
        self.lock.clear()
        if self.retry_after is not None:
            await asyncio.sleep(self.retry_after)
        self.lock.set()

    async def __aenter__(self) -> "BucketHandler":
        await self.lock.wait()
        if (
            self.remaining is not None
            and self.remaining == 0
            and self.reset is not None
        ):
            now = datetime.datetime.now(datetime.timezone.utc)
            to_wait = (self.reset - now).total_seconds() + 1
            if to_wait > 0:
                await asyncio.sleep(to_wait)
        return self

    async def __aexit__(self, *args: Any) -> None:
        pass


class ClientRateLimits:
    """Manages rate limits for Discord API requests.

    Parameters
    ----------
    None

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
        for path, bucket_hash in self.bucket_relations.items():
            if bucket_hash == old_hash:
                self.bucket_relations[path] = new_hash

        if old_hash in self.buckets:
            self.buckets[new_hash] = self.buckets.pop(old_hash)

    def get_bucket(self, bucket_hash: BucketHash) -> Optional[BucketHandler]:
        """Gets a bucket handler for the given bucket hash.

        Parameters
        ----------
        bucket_hash : BucketHash
            The hash of the bucket to retrieve.

        Returns
        -------
        Optional[BucketHandler]
            The bucket handler if found, None otherwise.
        """
        return self.buckets.get(bucket_hash)

    def get_bucket_from_path(self, path: PathStr) -> Optional[BucketHandler]:
        """Gets a bucket handler for the given path.

        Parameters
        ----------
        path : PathStr
            The API path to get the bucket for.

        Returns
        -------
        Optional[BucketHandler]
            The bucket handler if found, None otherwise.
        """
        bucket_hash = self.bucket_relations.get(path)
        if bucket_hash is not None:
            return self.buckets.get(bucket_hash)
        return None

    def create_bucket(self, bucket_hash: BucketHash) -> BucketHandler:
        """Creates a new bucket handler.

        Parameters
        ----------
        bucket_hash : BucketHash
            The hash for the new bucket.

        Returns
        -------
        BucketHandler
            The newly created bucket handler.
        """
        bucket = BucketHandler()
        self.buckets[bucket_hash] = bucket
        return bucket
