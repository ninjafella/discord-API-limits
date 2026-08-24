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
    ErrorHandler,
)
from .paths import Paths
from .rate_limits import BucketHandler, ClientRateLimits
from .types import (
    TokenType,
    RequestHeaders,
    RequestParams,
    JSONDict,
)

logger = logging.getLogger(__name__)


class RequestMetrics:
    """Lightweight counters describing request activity."""

    def __init__(self) -> None:
        self.requests_total: int = 0
        self.requests_processing: int = 0
        self.requests_successful: int = 0
        self.requests_failed: int = 0
        self.rate_limits_hit: int = 0

    def get_stats(self) -> Dict[str, int]:
        return {
            "total": self.requests_total,
            "processing": self.requests_processing,
            "successful": self.requests_successful,
            "failed": self.requests_failed,
            "rate_limits": self.rate_limits_hit,
        }


class DiscordClient(Paths):
    """An asynchronous client for the Discord REST API that transparently
    handles Discord's per-bucket and global rate limits.

    The client opens an :class:`aiohttp.ClientSession` lazily on first use, so it
    must be used from within a running event loop. Prefer ``async with`` to
    ensure the session is closed::

        async with DiscordClient("TOKEN", "bot") as client:
            await client.channel.create_message(channel_id, "Hello")

    Parameters
    ----------
    token : Optional[str]
        The token to use for the request. May be ``None`` for the handful of
        endpoints that don't require authentication.
    token_type : str, optional
        The type of token provided ('bot', 'bearer', 'user', None), by default 'bot'
    api_version : int, optional
        The Discord API version to use (6, 7, 8, 9, 10), by default 10
    suppress_warnings : bool
        Whether to suppress warnings or not. Default is False.
    max_attempts : int
        The maximum number of attempts to make a request. Default is 3.
    worker_count : int
        Deprecated and unused. Kept for backwards compatibility.

    Attributes
    ----------
    api_version : int
        The Discord API version to use. Default is 10.
    suppress_warnings : bool
        Whether to suppress warnings or not. Default is False.
    max_attempts : int
        The maximum number of attempts to make a request. Default is 3.
    metrics : RequestMetrics
        Counters describing request activity.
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
        self.suppress_warnings: bool = suppress_warnings
        super().__init__(self)

        if api_version < 6:
            raise InvalidParams("API version must be 6 or higher.")
        elif api_version < 9 and not suppress_warnings:
            warnings.warn(
                f"API version {api_version} is now deprecated by Discord, some endpoints may not work as expected.",
                UserWarning,
            )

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

        self._user_agent: str = (
            f"DiscordBot (https://github.com/ninjafella/discord-API-limits {__version__}) Python/{python_version[0]}.{python_version[1]}.{python_version[2]} aiohttp/{aiohttp_version}"
        )

        self.max_attempts: int = max_attempts

        # Created lazily inside a running event loop (see ``_ensure_session``).
        self._session: Optional[ClientSession] = None

    def _setup_token(self, token: Optional[str], token_type: TokenType) -> None:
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
            self.token = token
        else:
            self.token = None

    async def _ensure_session(self) -> ClientSession:
        """Create the shared session on first use / after it has been closed."""
        if self._session is None or self._session.closed:
            self._session = ClientSession()
        return self._session

    def get_queue_metrics(self) -> Dict[str, int]:
        """Return a snapshot of request activity counters."""
        return self.metrics.get_stats()

    async def _register_bucket(
        self, response: ClientResponse, bucket_path: str
    ) -> None:
        """Register a bucket for a path we haven't seen before, then validate.

        The bucket is stored *before* ``_check_response`` runs so that a 429 on
        the very first request to a path doesn't leave the maps unpopulated.
        """
        bucket_hash = response.headers.get("X-RateLimit-Bucket") or bucket_path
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
        """Perform a single HTTP attempt under the global + per-bucket limits."""
        session = self._session
        assert session is not None  # guaranteed by _ensure_session

        async with self.rate_limits.global_limiter:
            bucket_handler = self.rate_limits.get_bucket_from_path(bucket_path)
            if bucket_handler is not None:
                async with bucket_handler:
                    response = await session.request(
                        method, url, json=json, params=params, headers=request_headers
                    )
                await self._check_response(response, bucket_handler)
                return response

            # First request to this path: serialise discovery so concurrent
            # callers wait for the bucket hash to be learned.
            async with self.rate_limits.get_path_lock(bucket_path):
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
        if _attempts >= self.max_attempts:
            raise MaxAttemptsReached(
                f"Exceeded {self.max_attempts} attempts for {method} {path}"
            )

        await self._ensure_session()

        # Copy so we never mutate the caller's dict.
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

        # Drop headers with a ``None`` value (e.g. an omitted audit-log reason);
        # aiohttp refuses to serialise non-str header values.
        request_headers = {
            k: v for k, v in request_headers.items() if v is not None
        }

        url = self._base_url + path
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
        headers = r.headers  # aiohttp CIMultiDict: case-insensitive lookups.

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
                bh.reset = datetime.datetime.fromtimestamp(
                    float(reset), datetime.timezone.utc
                )
            except (ValueError, OSError, OverflowError):
                pass

        bucket = headers.get("X-RateLimit-Bucket")
        if bucket is not None and bucket != bh.bucket_hash:
            old_hash = bh.bucket_hash
            bh.bucket_hash = bucket
            if old_hash:
                self.rate_limits.update_bucket_relations(old_hash, bucket)

        try:
            response_data = (
                await r.json() if r.content_type == "application/json" else {}
            )
        except (ContentTypeError, ValueError):
            response_data = {}

        if r.status == 429:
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
            # Block the bucket for the cooldown so concurrent requests wait.
            bh.lock_for(bh.retry_after or 0.0)

        ErrorHandler.raise_for_status(
            status=r.status, headers=headers, response=response_data
        )

    def set_new_token(
        self, token: Optional[str], token_type: TokenType = "bot"
    ) -> None:
        """Set a new token to use.

        Parameters
        ----------
        token : Optional[str]
            The new token to use for the request.
        token_type : str, optional
            The type of token provided ('bot', 'bearer', 'user', None), by default 'bot'
        """
        self.token_type = token_type
        self._setup_token(token, token_type)

    async def __aenter__(self):
        await self._ensure_session()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def close(self):
        if self._closed:
            return
        self._closed = True
        if self._session is not None and not self._session.closed:
            await self._session.close()
