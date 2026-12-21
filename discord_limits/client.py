"""The :class:`DiscordClient`, the entry point to the library.

The client sends HTTP requests to the Discord REST API and handles rate
limits for you. Endpoint methods are not defined here; they live in the path
namespaces in :mod:`discord_limits.paths` (``client.channel``,
``client.guild``, ...), which all funnel into :meth:`DiscordClient._request`.

Notes
-----
For every call, :meth:`DiscordClient._request`:

1. Builds the headers and a *bucket path* key such as
   ``"GET:/channels/123/messages"``.
2. Passes through the global 50 requests/second limiter.
3. If the bucket for that path is already known, waits on its
   :class:`~discord_limits.rate_limits.BucketHandler` and sends the request.
   If not, takes the per-path discovery lock, sends a single probe request
   and records the bucket hash Discord reports.
4. Updates the bucket from the response's ``X-RateLimit-*`` headers and
   raises the matching :mod:`~discord_limits.errors` exception for a 4xx or
   5xx status.
5. On a 429 sleeps for ``retry_after`` and retries. On a 5xx sleeps with
   exponential backoff and retries. Both stop after ``max_attempts``.
"""

import asyncio
import warnings
import datetime
import logging
from sys import version_info as python_version
from typing import Optional, Dict

from aiohttp import ClientResponse, ClientSession, ContentTypeError
from aiohttp import __version__ as aiohttp_version

from . import __version__
from .errors import (
    InvalidParams,
    MaxAttemptsReached,
    NoResponse,
    ServerError,
    TooManyRequests,
    _ErrorHandler,
)
from .paths import Paths
from .rate_limits import BucketHandler, ClientRateLimits
from .types import (
    TokenType,
    RequestHeaders,
    RequestParams,
    JSONDict,
)

__all__ = ["DiscordClient", "RequestMetrics"]

logger = logging.getLogger(__name__)


class RequestMetrics:
    """Simple counters describing a client's request activity.

    Each counter counts HTTP *attempts*, not logical requests: a request that
    is retried after a 429 or 5xx increments :attr:`requests_total` once per
    attempt.

    Attributes
    ----------
    requests_total : int
        Number of HTTP attempts started.
    requests_processing : int
        Number of attempts currently in flight.
    requests_successful : int
        Number of attempts that returned a non-error response.
    requests_failed : int
        Number of attempts that raised a non-retryable error (for example
        :class:`~discord_limits.errors.Forbidden` or a network error).
    rate_limits_hit : int
        Number of 429 responses received.
    """

    def __init__(self) -> None:
        self.requests_total: int = 0
        self.requests_processing: int = 0
        self.requests_successful: int = 0
        self.requests_failed: int = 0
        self.rate_limits_hit: int = 0

    def get_stats(self) -> Dict[str, int]:
        """Return the counters as a dict.

        Returns
        -------
        dict of str to int
            Keys ``"total"``, ``"processing"``, ``"successful"``,
            ``"failed"`` and ``"rate_limits"``.
        """
        return {
            "total": self.requests_total,
            "processing": self.requests_processing,
            "successful": self.requests_successful,
            "failed": self.requests_failed,
            "rate_limits": self.rate_limits_hit,
        }


class DiscordClient(Paths):
    """An asynchronous Discord REST API client that handles rate limits for you.

    The client tracks Discord's per-route buckets and the global limit, waits
    before sending when a bucket is exhausted, and retries automatically on
    429 (rate limited) and 5xx (server error) responses.

    Endpoints are grouped into namespaces inherited from
    :class:`~discord_limits.paths.Paths`, for example ``client.channel``,
    ``client.guild`` and ``client.user``. Each endpoint method returns the
    raw :class:`aiohttp.ClientResponse`.

    The underlying :class:`aiohttp.ClientSession` is created lazily on the
    first request, so the client can be constructed outside an event loop
    but must be *used* inside one. Use ``async with`` (or call
    :meth:`close`) so the session is closed when you are done.

    Parameters
    ----------
    token : str or None
        The token to authenticate with, without any ``"Bot "`` or
        ``"Bearer "`` prefix (the client adds it). May be ``None`` if you
        only call endpoints that don't need authentication, or plan to call
        :meth:`set_new_token` later.
    token_type : {'bot', 'bearer', 'user', None}, optional
        The kind of token. ``'bot'`` (the default) sends ``Bot <token>``,
        ``'bearer'`` sends ``Bearer <token>`` (OAuth2), ``'user'`` sends the
        token as-is and emits a warning. ``None`` or any other value discards
        the token, so authenticated requests will raise
        :class:`~discord_limits.errors.InvalidParams`.
    api_version : int, optional
        The Discord API version to use, by default 10. Must be 6 or higher.
    suppress_warnings : bool, optional
        If ``True``, don't emit the warnings described below. Default
        ``False``.
    max_attempts : int, optional
        The maximum number of attempts per request, including the first.
        Retries happen on 429 and 5xx responses. Default 3.
    worker_count : int, optional
        Deprecated and has no effect. Passing anything other than the
        default 3 emits a :class:`DeprecationWarning`. Kept so existing code
        doesn't break.

    Attributes
    ----------
    token : str or None
        The full ``Authorization`` header value (including the ``Bot`` or
        ``Bearer`` prefix), or ``None`` if no token is set.
    token_type : {'bot', 'bearer', 'user', None}
        The kind of token currently set.
    suppress_warnings : bool
        Whether warnings are suppressed.
    max_attempts : int
        The maximum number of attempts per request.
    rate_limits : ClientRateLimits
        The client's rate-limit state (buckets and the global limiter).
        Useful for debugging; you shouldn't need to modify it.
    metrics : RequestMetrics
        Counters describing request activity. See :meth:`get_queue_metrics`.

    Raises
    ------
    InvalidParams
        If ``api_version`` is lower than 6.

    Warns
    -----
    UserWarning
        If ``api_version`` is lower than 9 (deprecated by Discord), or
        ``token_type`` is ``'user'``.
    DeprecationWarning
        If ``worker_count`` is passed with a value other than 3.

    Examples
    --------
    ::

        import asyncio
        from discord_limits import DiscordClient

        async def main():
            async with DiscordClient("TOKEN", "bot") as client:
                response = await client.channel.create_message(
                    channel_id, content="Hello"
                )
                message = await response.json()

        asyncio.run(main())
    """

    def __init__(
        self,
        token: Optional[str],
        token_type: TokenType = "bot",
        api_version: int = 10,
        suppress_warnings: bool = False,
        max_attempts: int = 3,
        worker_count: int = 3,
    ) -> None:
        self._closed: bool = False
        # Set before anything that might warn, since the warning helpers read
        # it.
        self.suppress_warnings: bool = suppress_warnings
        # Set up the path namespaces (client.channel, client.guild, ...). Each
        # namespace keeps a reference to this client so it can call
        # ``_request``.
        super().__init__(self)

        if api_version < 6:
            raise InvalidParams("API version must be 6 or higher.")
        elif api_version < 9 and not suppress_warnings:
            warnings.warn(
                f"API version {api_version} is now deprecated by Discord, some endpoints may not work as expected.",
                UserWarning,
            )

        # ``worker_count`` used to size a pool of queue workers. The queue
        # was removed (requests now run directly on the caller's task), so
        # the parameter is accepted but ignored.
        if worker_count != 3 and not suppress_warnings:
            warnings.warn(
                "The 'worker_count' parameter is deprecated and no longer has any effect.",
                DeprecationWarning,
            )

        self.token: Optional[str] = None
        self.token_type: TokenType = token_type
        self._setup_token(token, token_type)

        self.rate_limits: ClientRateLimits = ClientRateLimits()
        self.metrics: RequestMetrics = RequestMetrics()
        self._base_url: str = f"https://discord.com/api/v{api_version}"
        self._base_url_len: int = len(self._base_url)

        # Discord asks bots to send a User-Agent of the form
        # "DiscordBot ($url, $versionNumber)"; extra product tokens may follow.
        self._user_agent: str = (
            f"DiscordBot (https://github.com/ninjafella/discord-API-limits {__version__}) Python/{python_version[0]}.{python_version[1]}.{python_version[2]} aiohttp/{aiohttp_version}"
        )

        self.max_attempts: int = max_attempts

        # Created lazily inside a running event loop (see ``_ensure_session``).
        # aiohttp sessions must be created while a loop is running, which
        # isn't guaranteed when the client is constructed.
        self._session: Optional[ClientSession] = None

    def _setup_token(self, token: Optional[str], token_type: TokenType) -> None:
        """Store ``token`` as a ready-to-send ``Authorization`` header value.

        Parameters
        ----------
        token : str or None
            The raw token.
        token_type : {'bot', 'bearer', 'user', None}
            The kind of token. Decides which prefix is added. ``None`` or an
            unrecognised value leaves :attr:`token` as ``None``.

        Warns
        -----
        UserWarning
            If ``token_type`` is ``'user'`` and warnings aren't suppressed.
        """
        if token is None:
            self.token = None
        elif token_type == "bot":
            self.token = f"Bot {token}"
        elif token_type == "bearer":
            self.token = f"Bearer {token}"
        elif token_type == "user":
            if not self.suppress_warnings:
                warnings.warn(
                    "Use a user token at your own risk as (depending on your usage) it could be against Discord's ToS. If you are using this token for a bot, you should use the 'bot' token_type instead.",
                    UserWarning,
                )
            # User tokens are sent without a prefix.
            self.token = token
        else:
            self.token = None

    async def _ensure_session(self) -> ClientSession:
        """Return the shared HTTP session, creating it if needed.

        A new session is created on first use and whenever the previous one
        has been closed.

        Returns
        -------
        aiohttp.ClientSession
            The open session.
        """
        if self._session is None or self._session.closed:
            self._session = ClientSession()
        return self._session

    def get_queue_metrics(self) -> Dict[str, int]:
        """Return a snapshot of the client's request counters.

        The name is historical: there is no longer a request queue, but the
        counters are still kept.

        Returns
        -------
        dict of str to int
            Keys ``"total"``, ``"processing"``, ``"successful"``,
            ``"failed"`` and ``"rate_limits"``. See :class:`RequestMetrics`
            for what each counts.
        """
        return self.metrics.get_stats()

    async def _register_bucket(
        self, response: ClientResponse, bucket_path: str
    ) -> None:
        """Record the bucket for a path seen for the first time, then check the response.

        The bucket hash comes from the ``X-RateLimit-Bucket`` header. If the
        header is missing (some endpoints and Cloudflare responses don't send
        one) the bucket path itself is used as the hash, so the path still
        gets its own bucket.

        The bucket is stored *before* :meth:`_check_response` runs so that a
        429 (which raises from ``_check_response``) on the very first request
        to a path still leaves the maps populated, and the retry finds the
        bucket and its cooldown.

        Parameters
        ----------
        response : aiohttp.ClientResponse
            The response to the probe request.
        bucket_path : str
            The bucket path the request was made on.

        Raises
        ------
        ResponseError
            Via :meth:`_check_response`, if the response is a 4xx or 5xx.
        """
        bucket_hash = response.headers.get("X-RateLimit-Bucket") or bucket_path
        # Several paths can share a bucket, so reuse the handler if another
        # path has already discovered this hash.
        bh = self.rate_limits.buckets.get(bucket_hash)
        if bh is None:
            bh = BucketHandler()
            bh.bucket_hash = bucket_hash
            self.rate_limits.buckets[bucket_hash] = bh
        self.rate_limits.bucket_relations[bucket_path] = bucket_hash
        await self._check_response(response, bh)

    async def _perform(
        self,
        method: str,
        url: str,
        bucket_path: str,
        json: Optional[JSONDict],
        params: Optional[RequestParams],
        request_headers: RequestHeaders,
    ) -> ClientResponse:
        """Make a single HTTP attempt under the global and per-bucket limits.

        Parameters
        ----------
        method : str
            The HTTP method.
        url : str
            The full request URL.
        bucket_path : str
            The bucket path key for this request.
        json : dict or None
            The JSON body, if any.
        params : dict or None
            Query-string parameters, if any.
        request_headers : dict of str to str
            The complete request headers.

        Returns
        -------
        aiohttp.ClientResponse
            The response, if its status is below 400.

        Raises
        ------
        ResponseError
            If the response is a 4xx or 5xx (a subclass matching the status).
        """
        session = self._session
        assert session is not None  # guaranteed by _ensure_session

        # Every request counts towards the global limit, whatever its bucket.
        async with self.rate_limits.global_limiter:
            # Fast path: the bucket for this path is already known.
            bucket_handler = self.rate_limits.get_bucket_from_path(bucket_path)
            if bucket_handler is not None:
                async with bucket_handler:
                    response = await session.request(
                        method, url, json=json, params=params, headers=request_headers
                    )
                await self._check_response(response, bucket_handler)
                return response

            # Slow path: first request to this path. We don't know its bucket
            # (and so its limits) yet. Serialise discovery so only one request
            # probes the path while concurrent callers wait for the bucket
            # hash to be learned.
            async with self.rate_limits._get_path_lock(bucket_path):
                # Re-check under the lock: another caller may have finished
                # discovery while we were waiting for it.
                bucket_handler = self.rate_limits.get_bucket_from_path(bucket_path)
                if bucket_handler is not None:
                    async with bucket_handler:
                        response = await session.request(
                            method,
                            url,
                            json=json,
                            params=params,
                            headers=request_headers,
                        )
                    await self._check_response(response, bucket_handler)
                    return response

                # Still unknown: we are the probe. Send without a bucket and
                # register whatever bucket the response reports.
                response = await session.request(
                    method, url, json=json, params=params, headers=request_headers
                )
                await self._register_bucket(response, bucket_path)
                return response

    async def _request(
        self,
        method: str,
        path: str,
        *,
        headers: Optional[RequestHeaders] = None,
        json: Optional[JSONDict] = None,
        params: Optional[RequestParams] = None,
        auth: bool = True,
        metadata: Optional[str] = None,
        _attempts: int = 0,
    ) -> ClientResponse:
        """Send a request to the Discord API with rate limiting and retries.

        This is what every path method calls. It is internal; use the path
        namespaces (``client.channel`` and so on) instead.

        Parameters
        ----------
        method : str
            The HTTP method, e.g. ``"GET"``.
        path : str
            The API path relative to the versioned base URL, e.g.
            ``"/channels/123/messages"``.
        headers : dict of str to str or None, optional
            Extra headers. Entries whose value is ``None`` are dropped, which
            lets callers pass optional headers such as
            ``{"X-Audit-Log-Reason": reason}`` without checking ``reason``
            first. The dict is copied, not modified.
        json : dict or None, optional
            The JSON body.
        params : dict or None, optional
            Query-string parameters.
        auth : bool, optional
            Whether to send the ``Authorization`` header. Default ``True``.
        metadata : str or None, optional
            Extra text appended to the bucket path, to give otherwise
            identical requests separate buckets.
        _attempts : int, optional
            Number of attempts already made. Used by the retry recursion.

        Returns
        -------
        aiohttp.ClientResponse
            The successful response.

        Raises
        ------
        MaxAttemptsReached
            If the request was retried ``max_attempts`` times without success.
        InvalidParams
            If ``auth`` is true but no token is set.
        NoResponse
            If no response object was produced.
        ResponseError
            For a non-retryable 4xx response (a subclass matching the status).
        """
        if _attempts >= self.max_attempts:
            raise MaxAttemptsReached(
                f"Exceeded {self.max_attempts} attempts for {method} {path}"
            )

        await self._ensure_session()

        # Copy so we never mutate the caller's dict. The client's own headers
        # are applied last and so override any caller value for the same key.
        request_headers: RequestHeaders = dict(headers or {})
        request_headers.update(
            {
                "User-Agent": self._user_agent,
                "Accept": "application/json",
                "Content-Type": "application/json",
            }
        )

        if auth:
            if self.token is None:
                raise InvalidParams(
                    "No token has been set. Please set a token with set_new_token()."
                )
            request_headers["Authorization"] = self.token

        # Drop headers with a ``None`` value. Path methods pass optional
        # headers unconditionally (e.g. ``X-Audit-Log-Reason`` when no reason
        # was given), and aiohttp refuses to send non-str header values.
        request_headers = {
            k: v for k, v in request_headers.items() if v is not None
        }

        url = self._base_url + path
        # The bucket path is the key used to find this request's bucket. It
        # includes the method because Discord identifies a route by its method
        # as well as its path.
        bucket_path = (
            f"{method}:{path}:{metadata}" if metadata else f"{method}:{path}"
        )

        self.metrics.requests_total += 1
        self.metrics.requests_processing += 1
        try:
            response = await self._perform(
                method, url, bucket_path, json, params, request_headers
            )
        except TooManyRequests as e:
            # 429: the bucket has already been closed for ``retry_after`` by
            # ``_check_response``. Wait the same amount, then try again.
            self.metrics.rate_limits_hit += 1
            logger.warning(
                "Rate limited on %s %s; retrying after %.2fs%s",
                method,
                path,
                e.retry_after,
                " (global)" if e.is_global else "",
            )
            await asyncio.sleep(e.retry_after)
            return await self._request(
                method,
                path,
                headers=headers,
                json=json,
                params=params,
                auth=auth,
                metadata=metadata,
                _attempts=_attempts + 1,
            )
        except ServerError as e:
            # 5xx: usually a transient Discord or Cloudflare problem. Back off
            # exponentially (1s, 2s, 4s, ... capped at 30s) and retry.
            backoff = min(2 ** _attempts, 30)
            logger.warning(
                "Server error %s on %s %s; retrying in %.1fs",
                e.status,
                method,
                path,
                backoff,
            )
            await asyncio.sleep(backoff)
            return await self._request(
                method,
                path,
                headers=headers,
                json=json,
                params=params,
                auth=auth,
                metadata=metadata,
                _attempts=_attempts + 1,
            )
        except Exception:
            # Anything else (4xx other than 429, network errors, ...) is not
            # retried.
            self.metrics.requests_failed += 1
            raise
        else:
            if response is None:
                self.metrics.requests_failed += 1
                raise NoResponse("No response received")
            self.metrics.requests_successful += 1
            return response
        finally:
            self.metrics.requests_processing -= 1

    async def _check_response(self, r: ClientResponse, bh: BucketHandler) -> None:
        """Update a bucket from a response's headers and raise on error statuses.

        Parameters
        ----------
        r : aiohttp.ClientResponse
            The response to inspect.
        bh : BucketHandler
            The bucket the request was made against.

        Raises
        ------
        ResponseError
            If the status is 400 or higher (a subclass matching the status).
            For a 429 the bucket is also closed for the cooldown first.
        """
        headers = r.headers  # aiohttp CIMultiDict: case-insensitive lookups.

        # Each header is parsed separately and ignored if malformed, so one
        # bad value doesn't stop the others being recorded.
        limit = headers.get("X-RateLimit-Limit")
        if limit is not None:
            try:
                bh.limit = int(limit)
            except ValueError:
                pass

        remaining = headers.get("X-RateLimit-Remaining")
        if remaining is not None:
            try:
                bh.remaining = int(remaining)
            except ValueError:
                pass

        reset = headers.get("X-RateLimit-Reset")
        if reset is not None:
            try:
                # Unix timestamp in seconds (may be fractional).
                bh.reset = datetime.datetime.fromtimestamp(
                    float(reset), datetime.timezone.utc
                )
            except (ValueError, OSError, OverflowError):
                pass

        # If Discord reports a different bucket hash than the one stored (for
        # example the bucket was keyed by its path because the first response
        # had no bucket header), re-key the bucket and every path pointing at
        # it.
        bucket = headers.get("X-RateLimit-Bucket")
        if bucket is not None and bucket != bh.bucket_hash:
            old_hash = bh.bucket_hash
            bh.bucket_hash = bucket
            if old_hash:
                self.rate_limits._update_bucket_relations(old_hash, bucket)

        # Parse the body only if it claims to be JSON. Error responses carry
        # the error code/message here, and 429s carry ``retry_after``.
        try:
            response_data = (
                await r.json() if r.content_type == "application/json" else {}
            )
        except (ContentTypeError, ValueError):
            response_data = {}

        if r.status == 429:
            # Work out the cooldown: the body's ``retry_after`` (float
            # seconds) is the most accurate, then ``X-RateLimit-Reset-After``,
            # then the standard ``Retry-After`` header.
            retry_after = None
            if isinstance(response_data, dict):
                retry_after = response_data.get("retry_after")
            if retry_after is None:
                retry_after = headers.get("X-RateLimit-Reset-After") or headers.get(
                    "Retry-After"
                )
            try:
                bh.retry_after = float(retry_after) if retry_after is not None else 0.0
            except (TypeError, ValueError):
                bh.retry_after = 0.0
            # Close the bucket for the cooldown so other requests on it wait
            # instead of also getting a 429.
            bh._lock_for(bh.retry_after or 0.0)

        _ErrorHandler.raise_for_status(
            status=r.status, headers=headers, response=response_data
        )

    def set_new_token(
        self, token: Optional[str], token_type: TokenType = "bot"
    ) -> None:
        """Replace the token used for subsequent requests.

        Parameters
        ----------
        token : str or None
            The new raw token, without a prefix. ``None`` clears it.
        token_type : {'bot', 'bearer', 'user', None}, optional
            The kind of token, by default ``'bot'``. See :class:`DiscordClient`
            for how each is sent.

        Warns
        -----
        UserWarning
            If ``token_type`` is ``'user'`` and warnings aren't suppressed.
        """
        self.token_type = token_type
        self._setup_token(token, token_type)

    async def __aenter__(self):
        """Open the HTTP session and return the client.

        Returns
        -------
        DiscordClient
            This client.
        """
        await self._ensure_session()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Close the client when leaving the ``async with`` block.

        Parameters
        ----------
        exc_type : type or None
            The exception type, if the block raised.
        exc_val : BaseException or None
            The exception, if the block raised.
        exc_tb : types.TracebackType or None
            The traceback, if the block raised.
        """
        await self.close()

    async def close(self):
        """Close the underlying HTTP session.

        Safe to call more than once; later calls do nothing.
        """
        if self._closed:
            return
        self._closed = True
        if self._session is not None and not self._session.closed:
            await self._session.close()
