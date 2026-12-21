"""Rate-limit bookkeeping for the Discord REST API.

How Discord rate limits work
----------------------------
Discord limits REST requests in two layers
(https://docs.discord.com/developers/topics/rate-limits):

1. **Per-route buckets.** Every response carries ``X-RateLimit-*`` headers
   describing the limit that applies: how many requests are allowed
   (``Limit``), how many are left (``Remaining``), when the window ends
   (``Reset`` / ``Reset-After``) and an opaque name for the limit
   (``Bucket``, the *bucket hash*). Similar routes can share a hash.
2. **A global limit** of 50 requests per second per bot token. Interaction
   endpoints are exempt.

The bucket hash is "non-inclusive of top-level resources in the path".
Discord's top-level resources (also called *major parameters*) are the
channel, guild and webhook a request is for. Two requests with the same hash
but different major parameters are limited separately: sending messages in
channel A doesn't use up channel B's allowance. So the client keys each
bucket on **hash + major parameter**.

How this module maps a request to a bucket
------------------------------------------
* :func:`_route_key` turns a request into a *route* (the method plus the path
  with IDs replaced, e.g. ``"GET /channels/{id}/messages/{id}"``) and its
  *major parameter* (e.g. ``"channels/123"``).
* :attr:`ClientRateLimits.route_hashes` remembers the bucket hash Discord
  reported for each route.
* :attr:`ClientRateLimits.buckets` holds a :class:`BucketHandler` per
  ``"<hash>:<major>"``. Until a route's hash is known the route itself
  stands in for the hash, and the handler is re-keyed once the hash arrives.

The client owns one :class:`ClientRateLimits` and drives it. Users normally
never touch these classes, but they can be inspected through
``client.rate_limits`` for debugging.
"""

from __future__ import annotations

import asyncio
import datetime
import hashlib
from typing import Any, Dict, Optional

from aiolimiter import AsyncLimiter

__all__ = ["BucketHandler", "ClientRateLimits"]

# Discord's global limit: 50 requests per second per bot token.
_GLOBAL_LIMIT_PER_SECOND = 50

# Once this many buckets exist, idle ones are cleared out when new buckets are
# made. Without this, a long-running bot would keep one bucket for every
# channel it has ever spoken in.
_PRUNE_THRESHOLD = 2048

# Path roots whose next segment is a major parameter.
_ID_ROOTS = frozenset({"channels", "guilds"})
# Path roots whose next two segments (ID and token) are a major parameter.
_TOKEN_ROOTS = frozenset({"webhooks", "interactions"})


def _route_key(method: str, path: str, metadata: Optional[str] = None) -> tuple[str, str]:
    """Split a request into its route and its major parameter.

    Parameters
    ----------
    method : str
        The HTTP method, e.g. ``"GET"``.
    path : str
        The API path, e.g. ``"/channels/123/messages/456"``.
    metadata : str or None, optional
        Extra text that puts otherwise identical requests in different
        buckets. Used for message deletes, which Discord limits differently
        depending on the message's age.

    Returns
    -------
    route : str
        The method and path with IDs replaced by placeholders, e.g.
        ``"DELETE /channels/{id}/messages/{id}"``. Requests with the same
        route always get the same bucket hash from Discord.
    major : str
        The major parameter, e.g. ``"channels/123"``, or an empty string if
        the path has none. Webhook and interaction tokens are hashed so they
        aren't kept in plain text.

    Examples
    --------
    >>> _route_key("POST", "/channels/123/messages")
    ('POST /channels/{id}/messages', 'channels/123')
    """
    segments = path.strip("/").split("/")
    template: list[str] = []
    major = ""
    start = 0

    if len(segments) >= 2 and segments[0] in _ID_ROOTS and segments[1].isdigit():
        # /channels/{channel_id}/... or /guilds/{guild_id}/...
        major = f"{segments[0]}/{segments[1]}"
        template = [segments[0], "{id}"]
        start = 2
    elif len(segments) >= 2 and segments[0] in _TOKEN_ROOTS and segments[1].isdigit():
        # /webhooks/{webhook_id}/{token}/... and
        # /interactions/{interaction_id}/{token}/callback. The token is part of
        # the major parameter: one application's interaction follow-ups all
        # share its ID, and only the token tells them apart.
        major = f"{segments[0]}/{segments[1]}"
        template = [segments[0], "{id}"]
        start = 2
        if len(segments) >= 3:
            token_digest = hashlib.sha256(segments[2].encode()).hexdigest()[:16]
            major += f"/{token_digest}"
            template.append("{token}")
            start = 3

    previous = template[-1] if template else ""
    for segment in segments[start:]:
        if segment.isdigit():
            template.append("{id}")
        elif previous == "reactions":
            # The emoji in reaction routes changes per call but not the limit.
            template.append("{emoji}")
        else:
            template.append(segment)
        previous = segment

    route = f"{method} /{'/'.join(template)}"
    if metadata:
        route += f" [{metadata}]"
    return route, major


class BucketHandler:
    """Live rate-limit state for one bucket (one hash and major parameter).

    Used as an async context manager around a single HTTP request. Entering
    waits until a request is allowed and reserves it. The client then calls
    :meth:`_update` with the response's headers *before* leaving the block.

    Attributes
    ----------
    key : str
        This bucket's key in :attr:`ClientRateLimits.buckets`, of the form
        ``"<hash>:<major parameter>"``.
    limit : int or None
        Requests allowed per window (``X-RateLimit-Limit``). None until a
        response reports it, or if the route isn't rate limited.
    remaining : int or None
        Requests left in the current window, counting requests this client
        has already sent but not had a response to.
    reset : datetime.datetime or None
        When the current window ends, as reported by Discord
        (``X-RateLimit-Reset``).
    retry_after : float or None
        The wait, in seconds, from the most recent 429 on this bucket.
    """

    def __init__(self, key: str) -> None:
        self.key: str = key
        self.limit: Optional[int] = None
        self.remaining: Optional[int] = None
        self.reset: Optional[datetime.datetime] = None
        self.retry_after: Optional[float] = None

        # When the window ends, on the event loop's monotonic clock. Worked
        # out from X-RateLimit-Reset-After (a duration), so a wrong system
        # clock doesn't matter. None when unknown.
        self._reset_at: Optional[float] = None
        # X-RateLimit-Reset of the window ``remaining`` belongs to. Every
        # response in one window reports the same value, so a larger value
        # means a new window, and a smaller one means a late response from
        # an old window.
        self._window: Optional[float] = None
        # True once any response has been seen for this bucket, even one
        # without rate-limit headers (in which case ``limit`` stays None and
        # the bucket doesn't limit anything).
        self._known: bool = False

        # Gate that is open (set) normally and closed while cooling down after
        # a 429. Every request waits on it before anything else.
        self._open: asyncio.Event = asyncio.Event()
        self._open.set()
        # Held by the single request allowed through before the bucket's
        # limits are known, so a burst of first requests doesn't all go out
        # at once (and possibly all get a 429).
        self._probe: asyncio.Lock = asyncio.Lock()
        self._probing: bool = False
        # Replaced (after being set) on every update, which wakes requests
        # waiting for news about the window.
        self._updated: asyncio.Event = asyncio.Event()
        # Requests sent and not yet answered.
        self._in_flight: int = 0
        # The task that re-opens the gate after a 429. Kept so it isn't
        # garbage collected while sleeping, which would leave the bucket
        # closed for good.
        self._unlock_task: Optional[asyncio.Task[None]] = None

    @property
    def is_idle(self) -> bool:
        """Whether nothing is using the bucket and dropping it would lose nothing.

        Returns
        -------
        bool
            True if no request is in flight or waiting, the bucket isn't
            cooling down, and its window (if any) has ended.
        """
        if self._in_flight or self._probe.locked() or not self._open.is_set():
            return False
        if self._reset_at is None:
            return True
        return asyncio.get_running_loop().time() >= self._reset_at

    async def __aenter__(self) -> "BucketHandler":
        """Wait until a request is allowed on this bucket, then reserve it.

        Returns
        -------
        BucketHandler
            This handler.
        """
        loop = asyncio.get_running_loop()
        while True:
            # 1. Wait out any 429 cooldown.
            await self._open.wait()

            # 2. Limits not known yet: let one request through at a time until
            #    a response tells us what they are.
            if not self._known:
                await self._probe.acquire()
                if not self._known:
                    # We are the probe. The lock is released in __aexit__,
                    # after the response has been recorded.
                    self._probing = True
                    self._in_flight += 1
                    return self
                self._probe.release()
                continue

            # 3. The route isn't rate limited (no headers came back).
            if self.limit is None:
                self._in_flight += 1
                return self

            now = loop.time()
            if self._reset_at is not None and now >= self._reset_at:
                # The window has ended, so Discord has refilled the bucket.
                # The new window's end isn't known until a response arrives.
                self.remaining = self.limit
                self._reset_at = None

            # 4. A request is left in this window: take it.
            if self.remaining is None or self.remaining > 0:
                if self.remaining is not None:
                    self.remaining -= 1
                self._in_flight += 1
                return self

            # 5. None left. Sleep until the window ends if we know when.
            #    Otherwise (we refilled locally and used it all before any
            #    response came back) wait for a response to say when, with a
            #    timeout in case none is coming.
            if self._reset_at is not None:
                await asyncio.sleep(self._reset_at - now)
            else:
                try:
                    await asyncio.wait_for(self._updated.wait(), timeout=1.0)
                except asyncio.TimeoutError:
                    # Nothing arrived: assume the window has passed.
                    self.remaining = self.limit

    async def __aexit__(self, *exc_info: Any) -> None:
        """Finish the request. Releases the probe lock if this was the probe.

        Parameters
        ----------
        *exc_info : Any
            The exception type, value and traceback (ignored).
        """
        self._in_flight -= 1
        if self._probing:
            self._probing = False
            self._probe.release()

    def _update(self, headers: Any) -> None:
        """Record the rate-limit headers from a response on this bucket.

        Must be called inside the ``async with`` block, so the probe lock is
        still held while the bucket's limits are first learned.

        Parameters
        ----------
        headers : Mapping
            The response headers. aiohttp's ``CIMultiDict`` looks up names
            case-insensitively.
        """
        self._known = True

        limit = _parse(int, headers.get("X-RateLimit-Limit"))
        remaining = _parse(int, headers.get("X-RateLimit-Remaining"))
        reset = _parse(float, headers.get("X-RateLimit-Reset"))
        reset_after = _parse(float, headers.get("X-RateLimit-Reset-After"))

        if limit is not None:
            self.limit = limit

        if remaining is not None:
            if reset is None or self._window is None or reset > self._window:
                # A new window (or no way to tell): trust Discord's count,
                # minus the other requests we've sent that it hasn't counted
                # yet. This one is in flight too, so it isn't subtracted.
                self._window = reset
                self.remaining = max(0, remaining - (self._in_flight - 1))
                if reset_after is not None:
                    self._reset_at = asyncio.get_running_loop().time() + reset_after
                if reset is not None:
                    self.reset = datetime.datetime.fromtimestamp(
                        reset, datetime.timezone.utc
                    )
            elif reset == self._window:
                # Same window: responses can arrive out of order, so keep the
                # lower count. Our own reservations may be ahead of Discord's.
                self.remaining = (
                    remaining if self.remaining is None else min(self.remaining, remaining)
                )
            # reset < self._window: a late answer from an old window. Ignore.

        # Wake anything waiting to hear about the window, then make a fresh
        # event for the next wait.
        self._updated.set()
        self._updated = asyncio.Event()

    def _lock_for(self, retry_after: float) -> None:
        """Close the bucket for ``retry_after`` seconds after a 429.

        The gate closes before this returns, so no other request can slip
        through first. A background task opens it again.

        Parameters
        ----------
        retry_after : float
            Seconds to keep the bucket closed.
        """
        self.retry_after = retry_after
        self._open.clear()
        if self._unlock_task is not None:
            self._unlock_task.cancel()
        self._unlock_task = asyncio.ensure_future(_reopen_after(self._open, retry_after))


async def _reopen_after(gate: asyncio.Event, delay: float) -> None:
    """Open ``gate`` again after ``delay`` seconds.

    Parameters
    ----------
    gate : asyncio.Event
        The gate to set.
    delay : float
        Seconds to wait. Zero or negative opens it on the next loop turn.
    """
    try:
        if delay > 0:
            await asyncio.sleep(delay)
    finally:
        # Always re-open, even if cancelled, so nothing is left closed forever.
        gate.set()


def _parse(kind: type, value: Any) -> Any:
    """Convert a header value with ``kind``, returning None if it's missing or invalid.

    Parameters
    ----------
    kind : type
        ``int`` or ``float``.
    value : str or None
        The raw header value.

    Returns
    -------
    int or float or None
        The converted value, or None.
    """
    if value is None:
        return None
    try:
        return kind(value)
    except (TypeError, ValueError):
        return None


class ClientRateLimits:
    """All the rate-limit state for one :class:`~discord_limits.DiscordClient`.

    Attributes
    ----------
    buckets : dict of str to BucketHandler
        Every bucket in use, keyed by ``"<hash>:<major parameter>"``. Before
        a route's hash is known, the route stands in for the hash.
    route_hashes : dict of str to str
        The bucket hash Discord reported for each route, e.g.
        ``{"POST /channels/{id}/messages": "abcd1234"}``.
    global_limiter : aiolimiter.AsyncLimiter
        Keeps the client under Discord's global limit of 50 requests per
        second. Interaction endpoints skip it, as Discord exempts them.
    """

    def __init__(self) -> None:
        self.buckets: Dict[str, BucketHandler] = {}
        self.route_hashes: Dict[str, str] = {}
        self.global_limiter: AsyncLimiter = AsyncLimiter(_GLOBAL_LIMIT_PER_SECOND, 1)
        # Closed while the whole client is cooling down after a global 429.
        self._global_open: asyncio.Event = asyncio.Event()
        self._global_open.set()
        self._global_unlock_task: Optional[asyncio.Task[None]] = None

    def get_bucket(
        self, method: str, path: str, metadata: Optional[str] = None
    ) -> BucketHandler:
        """Return the bucket a request belongs to, creating it if needed.

        Parameters
        ----------
        method : str
            The HTTP method.
        path : str
            The API path, e.g. ``"/channels/123/messages"``.
        metadata : str or None, optional
            See :func:`_route_key`.

        Returns
        -------
        BucketHandler
            The bucket to use for the request.
        """
        route, major = _route_key(method, path, metadata)
        key = f"{self.route_hashes.get(route, route)}:{major}"
        bucket = self.buckets.get(key)
        if bucket is None:
            if len(self.buckets) >= _PRUNE_THRESHOLD:
                self._prune()
            bucket = BucketHandler(key)
            self.buckets[key] = bucket
        return bucket

    def _learn_hash(self, method: str, path: str, metadata: Optional[str], bucket_hash: str, bucket: BucketHandler) -> None:
        """Record the hash Discord reported for a request's route.

        If the bucket was stored under a placeholder key (the route, because
        the hash wasn't known yet), it moves to its real key. If another
        bucket already holds the real key, which happens when two routes
        share a hash, that one is kept, and later requests use it.

        Parameters
        ----------
        method, path, metadata
            The request, as passed to :meth:`get_bucket`.
        bucket_hash : str
            The ``X-RateLimit-Bucket`` header value.
        bucket : BucketHandler
            The bucket the request was made on.
        """
        route, major = _route_key(method, path, metadata)
        self.route_hashes[route] = bucket_hash
        real_key = f"{bucket_hash}:{major}"
        if bucket.key == real_key:
            return
        if self.buckets.get(bucket.key) is bucket:
            del self.buckets[bucket.key]
        if real_key not in self.buckets:
            bucket.key = real_key
            self.buckets[real_key] = bucket

    def _prune(self) -> None:
        """Drop buckets that are idle, to stop the bucket map growing forever."""
        for key in [k for k, b in self.buckets.items() if b.is_idle]:
            del self.buckets[key]

    async def _wait_global(self) -> None:
        """Wait while the client is paused by a global 429."""
        await self._global_open.wait()

    def _lock_global(self, retry_after: float) -> None:
        """Pause every request for ``retry_after`` seconds after a global 429.

        Parameters
        ----------
        retry_after : float
            Seconds to pause.
        """
        self._global_open.clear()
        if self._global_unlock_task is not None:
            self._global_unlock_task.cancel()
        self._global_unlock_task = asyncio.ensure_future(
            _reopen_after(self._global_open, retry_after)
        )

    def _close(self) -> None:
        """Cancel the background unlock tasks. Called when the client closes."""
        tasks = [self._global_unlock_task] + [b._unlock_task for b in self.buckets.values()]
        for task in tasks:
            if task is not None and not task.done():
                task.cancel()
