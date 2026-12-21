"""Rate-limit bookkeeping for the Discord REST API.

Discord rate limits REST requests in two layers:

1. **Per-route buckets.** Every response carries ``X-RateLimit-*`` headers
   describing the bucket the route belongs to: how many requests the bucket
   allows (``Limit``), how many are left (``Remaining``), when it refills
   (``Reset``) and an opaque identifier for the bucket (``Bucket``, the
   *bucket hash*). Several different routes can share one bucket, which is
   why the hash rather than the route is the thing that is tracked.
2. **A global limit** of 50 requests per second across the whole token.

This module holds the state for both layers. :class:`~discord_limits.DiscordClient`
owns one :class:`ClientRateLimits` instance and drives it. End users normally
never touch these classes directly, although they can be inspected through
``client.rate_limits`` for debugging.

Notes
-----
How the pieces fit together:

* The client builds a *bucket path* string for each request, for example
  ``"GET:/channels/123/messages"``. This is the only key the client knows
  before anything has been sent.
* :attr:`ClientRateLimits.bucket_relations` maps a bucket path to the bucket
  hash Discord reported for it, and :attr:`ClientRateLimits.buckets` maps
  that hash to a :class:`BucketHandler` holding the live limit state.
* The first time a path is seen its bucket hash is unknown, so the client
  takes a per-path *discovery lock* and sends a single probe request. The
  response headers say which bucket the path belongs to. Concurrent callers
  for the same path wait on the lock rather than all hitting an unknown
  bucket at once.
"""

import asyncio
import datetime
from typing import Dict, Optional, Any

from aiolimiter import AsyncLimiter

from .types import BucketHash, PathStr

__all__ = ["BucketHandler", "ClientRateLimits"]


class BucketHandler:
    """Live rate-limit state for a single Discord bucket.

    A ``BucketHandler`` is used as an async context manager around the HTTP
    call. Entering it waits until the bucket is usable (no 429 cooldown in
    progress, and either requests remaining or the reset time has passed)
    and then reserves one request slot. The client updates the attributes
    from each response's ``X-RateLimit-*`` headers.

    Attributes
    ----------
    limit : int or None
        The maximum number of requests the bucket allows per window
        (``X-RateLimit-Limit``). ``None`` until a response has reported it.
    remaining : int or None
        The number of requests left in the current window
        (``X-RateLimit-Remaining``). Decremented locally each time the
        bucket is entered, then overwritten with Discord's value when the
        response arrives. ``None`` until a response has reported it.
    reset : datetime.datetime or None
        Timezone-aware UTC time at which the bucket refills
        (``X-RateLimit-Reset``). ``None`` until a response has reported it.
    retry_after : float or None
        The cooldown, in seconds, from the most recent 429 response on this
        bucket. ``None`` if the bucket has never been rate limited.
    bucket_hash : str
        The bucket identifier Discord reported in ``X-RateLimit-Bucket``.
        If Discord sent no bucket header, this is the bucket path the bucket
        was first discovered on. Empty string until the owner sets it.

    Examples
    --------
    How the client uses a handler::

        bucket = rate_limits.get_bucket_from_path("GET:/users/@me")
        async with bucket:  # waits if the bucket is exhausted or cooling down
            response = await session.request("GET", url)
    """

    def __init__(self) -> None:
        self.limit: Optional[int] = None
        self.remaining: Optional[int] = None
        self.reset: Optional[datetime.datetime] = None
        self.retry_after: Optional[float] = None
        self.bucket_hash: str = ""
        # Despite the name this is an ``asyncio.Event`` used as a gate, not a
        # mutex. It is *set* while the bucket is usable and *cleared* while it
        # is cooling down after a 429. Every request awaits it on entry, so
        # clearing it pauses all traffic on the bucket at once, and setting it
        # releases every waiter together.
        self._lock: asyncio.Event = asyncio.Event()
        self._lock.set()

    def _lock_for(self, retry_after: float) -> None:
        """Close the bucket for ``retry_after`` seconds.

        Called by the client when a request on this bucket gets a 429. The
        gate is cleared *synchronously*, before this method returns, so that a
        concurrent request cannot slip through before the cooldown starts. A
        background task re-opens the gate once the cooldown has elapsed.

        Parameters
        ----------
        retry_after : float
            Number of seconds to keep the bucket closed. Zero or a negative
            value re-opens it on the next event-loop iteration.
        """
        self._lock.clear()
        # Fire-and-forget: nothing awaits this task. It only exists to set
        # the event again later.
        asyncio.ensure_future(self._unlock_after(retry_after))

    async def _unlock_after(self, retry_after: float) -> None:
        """Re-open the bucket after sleeping for ``retry_after`` seconds.

        Parameters
        ----------
        retry_after : float
            Number of seconds to sleep before re-opening. A falsy or negative
            value skips the sleep.
        """
        try:
            if retry_after and retry_after > 0:
                await asyncio.sleep(retry_after)
        finally:
            # ``finally`` so the bucket can never be left closed for good, even
            # if this task is cancelled (for example on event-loop shutdown).
            self._lock.set()

    async def __aenter__(self) -> "BucketHandler":
        """Wait until the bucket can be used, then reserve a request slot.

        Returns
        -------
        BucketHandler
            This handler.
        """
        # 1. Wait out any active cooldown from a previous 429.
        await self._lock.wait()

        # 2. Wait ahead of time if we already know the bucket is exhausted, so
        #    we don't spend a request just to be told "429" by Discord.
        if (
            self.remaining is not None
            and self.remaining <= 0
            and self.reset is not None
        ):
            now = datetime.datetime.now(datetime.timezone.utc)
            to_wait = (self.reset - now).total_seconds()
            if to_wait > 0:
                await asyncio.sleep(to_wait)

        # 3. Reserve a slot. ``remaining`` is only refreshed when a response
        #    comes back, so without this many requests entering at once would
        #    all see the same value and overshoot the limit.
        if self.remaining is not None and self.remaining > 0:
            self.remaining -= 1
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Leave the bucket. There is nothing to release.

        The bucket's state is updated from the response by the client, not
        here.

        Parameters
        ----------
        *args : Any
            The exception type, value and traceback (ignored).
        """
        pass


class ClientRateLimits:
    """All the rate-limit state for one :class:`~discord_limits.DiscordClient`.

    Holds the global limiter and the two maps that connect a request's bucket
    path to the :class:`BucketHandler` tracking its bucket.

    Attributes
    ----------
    buckets : dict of str to BucketHandler
        Maps a bucket hash (or, for responses without a bucket header, the
        bucket path) to the handler holding that bucket's state.
    bucket_relations : dict of str to str
        Maps a bucket path such as ``"GET:/channels/123/messages"`` to the
        bucket hash it belongs to. Several paths can point at the same hash.
    global_limiter : aiolimiter.AsyncLimiter
        Leaky-bucket limiter capping the client at 50 requests per second,
        matching Discord's global rate limit. Every request passes through it.
    """

    def __init__(self) -> None:
        self.buckets: Dict[BucketHash, BucketHandler] = {}
        self.bucket_relations: Dict[PathStr, BucketHash] = {}
        # Discord's documented global limit is 50 requests per second per
        # token.
        self.global_limiter: AsyncLimiter = AsyncLimiter(50, 1)
        # One lock per bucket path. Serialises the first request to a path
        # whose bucket isn't known yet, so concurrent callers don't all probe
        # it at once (and possibly all get a 429). Once the bucket is known
        # the client skips this lock for that path.
        self._path_locks: Dict[PathStr, asyncio.Lock] = {}

    def _get_path_lock(self, path: PathStr) -> asyncio.Lock:
        """Return the discovery lock for a bucket path, creating it if needed.

        Parameters
        ----------
        path : str
            The bucket path, for example ``"GET:/channels/123/messages"``.

        Returns
        -------
        asyncio.Lock
            The same lock object for every call with the same ``path``.
        """
        lock = self._path_locks.get(path)
        if lock is None:
            lock = asyncio.Lock()
            self._path_locks[path] = lock
        return lock

    def _update_bucket_relations(
        self, old_hash: BucketHash, new_hash: BucketHash
    ) -> None:
        """Re-key everything that referred to ``old_hash`` so it uses ``new_hash``.

        Discord can report a different bucket hash for a route than the one
        stored (for example when the first response had no bucket header and
        the bucket was keyed by its path instead). When that happens every
        path pointing at the old hash is re-pointed to the new one, and the
        handler is moved to the new key so its state is kept.

        Parameters
        ----------
        old_hash : str
            The bucket hash currently stored.
        new_hash : str
            The bucket hash Discord has just reported.
        """
        if old_hash == new_hash:
            return
        # Only values change here, never keys, so mutating while iterating is
        # safe.
        for path, bucket_hash in self.bucket_relations.items():
            if bucket_hash == old_hash:
                self.bucket_relations[path] = new_hash

        if old_hash in self.buckets:
            self.buckets[new_hash] = self.buckets.pop(old_hash)

    def get_bucket(self, bucket_hash: BucketHash) -> Optional[BucketHandler]:
        """Look up a bucket handler by its bucket hash.

        Parameters
        ----------
        bucket_hash : str
            The bucket hash to look up.

        Returns
        -------
        BucketHandler or None
            The handler, or ``None`` if no bucket with that hash is known.
        """
        return self.buckets.get(bucket_hash)

    def get_bucket_from_path(self, path: PathStr) -> Optional[BucketHandler]:
        """Look up the bucket handler for a bucket path.

        Parameters
        ----------
        path : str
            The bucket path, for example ``"GET:/channels/123/messages"``.

        Returns
        -------
        BucketHandler or None
            The handler for the bucket the path belongs to, or ``None`` if the
            path hasn't been seen yet (its bucket is still undiscovered).
        """
        bucket_hash = self.bucket_relations.get(path)
        if bucket_hash is not None:
            return self.buckets.get(bucket_hash)
        return None

    def _create_bucket(self, bucket_hash: BucketHash) -> BucketHandler:
        """Create a bucket handler and register it under ``bucket_hash``.

        An existing handler with the same hash is replaced. No path relation
        is added; the caller is responsible for that.

        Parameters
        ----------
        bucket_hash : str
            The bucket hash to register the new handler under.

        Returns
        -------
        BucketHandler
            The newly created handler.
        """
        bucket = BucketHandler()
        bucket.bucket_hash = bucket_hash
        self.buckets[bucket_hash] = bucket
        return bucket
