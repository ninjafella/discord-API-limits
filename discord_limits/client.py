import asyncio
import warnings
import datetime
import time
from sys import version_info as python_version

from aiohttp import ClientResponse, ClientSession
from aiohttp import __version__ as aiohttp_version
from aiolimiter import AsyncLimiter

from . import __version__
from .errors import *
from .paths import Paths
from .rate_limits import BucketHandler, ClientRateLimits
from .types import (
    TokenType,
    RequestHeaders,
    RequestParams,
    JSONDict,
    AsyncRequestFunction,
    RateLimitHeaders,
)

from typing import Optional, Dict, Any, Callable, Awaitable, List
from dataclasses import dataclass
from enum import IntEnum


class RequestPriority(IntEnum):
    LOW = 0
    NORMAL = 1
    HIGH = 2


@dataclass
class QueuedRequest:
    priority: RequestPriority
    timestamp: float
    func: AsyncRequestFunction
    args: tuple
    kwargs: dict


class RequestQueue:
    def __init__(self, max_workers: int = 3) -> None:
        self.queues: Dict[
            RequestPriority, asyncio.PriorityQueue[tuple[int, QueuedRequest]]
        ] = {priority: asyncio.PriorityQueue() for priority in RequestPriority}
        self.max_workers: int = max_workers
        self.workers: List[asyncio.Task[None]] = []
        self.running: bool = True
        self.metrics = QueueMetrics()

    async def add_request(
        self,
        priority: RequestPriority,
        request_func: AsyncRequestFunction,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        request = QueuedRequest(
            priority=priority,
            timestamp=time.time(),
            func=request_func,
            args=args,
            kwargs=kwargs,
        )
        await self.queues[priority].put((-request.priority.value, request))
        self.metrics.requests_queued += 1

    async def get_next_request(self) -> Optional[QueuedRequest]:
        for priority in reversed(RequestPriority):
            if not self.queues[priority].empty():
                _, request = await self.queues[priority].get()
                return request
        return None

    async def worker(self, worker_id: int):
        while self.running:
            try:
                request = await self.get_next_request()
                if request:
                    self.metrics.requests_processing += 1
                    try:
                        await request.func(*request.args, **request.kwargs)
                        self.metrics.requests_successful += 1
                    except TooManyRequests as e:
                        self.metrics.rate_limits_hit += 1
                        await asyncio.sleep(e.retry_after)
                        # Requeue with same priority
                        await self.add_request(
                            request.priority,
                            request.func,
                            *request.args,
                            **request.kwargs,
                        )
                    except Exception as e:
                        self.metrics.requests_failed += 1
                        print(f"Worker {worker_id} encountered error: {e}")
                    finally:
                        self.metrics.requests_processing -= 1
                else:
                    await asyncio.sleep(0.1)
            except asyncio.CancelledError:
                break


class QueueMetrics:
    def __init__(self) -> None:
        self.requests_queued: int = 0
        self.requests_processing: int = 0
        self.requests_successful: int = 0
        self.requests_failed: int = 0
        self.rate_limits_hit: int = 0

    def get_stats(self) -> Dict[str, int]:
        return {
            "queued": self.requests_queued,
            "processing": self.requests_processing,
            "successful": self.requests_successful,
            "failed": self.requests_failed,
            "rate_limits": self.rate_limits_hit,
        }


class DiscordClient(Paths):
    """
    Parameters
    ----------
    token : str
        The token to use for the request.
    token_type : str, optional
        The type of token provided ('bot', 'bearer', 'user', None), by default 'bot'
    api_version : int, optional
        The Discord API version to use (6, 7, 8, 9, 10), by default 10
    suppress_warnings : bool
        Whether to suppress warnings or not. Default is False.
    max_attempts : int
        The maximum number of attempts to make a request. Default is 3.
    worker_count : int
        The number of workers for retrying requests. Default is 3

    Attributes
    ----------
    api_version : int
        The Discord API version to use. Default is 10.
    suppress_warnings : bool
        Whether to suppress warnings or not. Default is False.
    max_attempts : int
        The maximum number of attempts to make a request. Default is 3.
    worker_count : int
        The number of workers for retrying requests. Default is 3
    """

    # TODO: token should be optional as some requests don't need authorisation.

    # TODO: token, token_type, max_attempts and worker_count should be private vars. attempts and workers doesn't need to be changed at runtime.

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
        super().__init__(self)
        self._session: ClientSession = ClientSession()
        self.request_queue: RequestQueue = RequestQueue(max_workers=worker_count)
        self._start_workers()

        if api_version < 6:
            raise InvalidParams("API version must be 6 or higher.")
        elif api_version < 9 and not suppress_warnings:
            warnings.warn(
                f"API version {api_version} is now deprecated by Discord, some endpoints may not work as expected.",
                UserWarning,
            )

        self.token: Optional[str] = None
        self.token_type: TokenType = token_type
        self._setup_token(token, token_type)

        self.rate_limits: ClientRateLimits = ClientRateLimits()
        self._base_url: str = f"https://discord.com/api/v{api_version}"
        self._base_url_len: int = len(self._base_url)

        self._user_agent: str = (
            f"DiscordBot (https://github.com/ninjafella/discord-API-limits {__version__}) Python/{python_version[0]}.{python_version[1]}.{python_version[2]} aiohttp/{aiohttp_version}"
        )

        self.global_limiter: AsyncLimiter = AsyncLimiter(50, 1)

        self.suppress_warnings: bool = suppress_warnings
        self.max_attempts: int = max_attempts

    def _setup_token(self, token: Optional[str], token_type: TokenType) -> None:
        if token_type == "bot":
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

    def _start_workers(self):  #! Why is this not since of request queue
        for i in range(self.request_queue.max_workers):
            worker = asyncio.create_task(self.request_queue.worker(i))
            self.request_queue.workers.append(worker)

    async def get_queue_metrics(
        self,
    ) -> Dict[
        str, Any
    ]:  #! This is unneeded. Just call the func directly or asign to a var
        return self.request_queue.metrics.get_stats()

    async def _create_bucket_handler(self, r: ClientResponse, bucket_path: str) -> None:
        if self.rate_limits.buckets.get(r.headers["X-RateLimit-Bucket"]) is not None:
            bucket_hash = r.headers["X-RateLimit-Bucket"]
            self.rate_limits.bucket_relations[bucket_path] = bucket_hash
            await self._check_response(r, self.rate_limits.buckets[bucket_hash])
        else:
            bh = BucketHandler()
            await self._check_response(r, bh)
            self.rate_limits.buckets[bh.bucket_hash] = bh
            self.rate_limits.bucket_relations[bucket_path] = bh.bucket_hash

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
        priority: RequestPriority = RequestPriority.NORMAL,
    ) -> ClientResponse:
        if _attempts >= self.max_attempts:
            raise MaxAttemptsReached

        request_headers: RequestHeaders = headers or {}
        request_headers.update(
            {
                "User-Agent": self._user_agent,
                "Accept": "application/json",
                "Content-Type": "application/json",
            }
        )

        if auth:
            if self.token_type is None:
                raise InvalidParams(
                    "No token has been set. Please set a token with set_new_token()."
                )
            request_headers["Authorization"] = self.token  # type: ignore

        url = self._base_url + path
        bucket_path = f"{method}:{path}:{metadata}" if metadata else f"{method}:{path}"

        async with self._session as session:
            request_manager = session.request(
                method, url, json=json, params=params, headers=request_headers
            )

            async with self.rate_limits.global_limiter:
                bucket_hash = self.rate_limits.bucket_relations.get(bucket_path)
                if bucket_hash is not None:
                    bucket_handler = self.rate_limits.buckets[bucket_hash]
                    async with bucket_handler:
                        response = await request_manager
                else:
                    response = await request_manager

                try:
                    if bucket_hash is not None:
                        await self._check_response(
                            response, self.rate_limits.buckets[bucket_hash]
                        )
                    else:
                        await self._create_bucket_handler(response, bucket_path)
                except TooManyRequests as e:
                    # Handle rate limits consistently for both paths
                    bh = (
                        self.rate_limits.buckets[bucket_hash]
                        if bucket_hash
                        else self.rate_limits.buckets[
                            self.rate_limits.bucket_relations[bucket_path]
                        ]
                    )

                    await self.request_queue.add_request(
                        priority,
                        self._request,
                        method,
                        path,
                        headers=request_headers,
                        json=json,
                        params=params,
                        auth=auth,
                        metadata=metadata,
                        _attempts=_attempts + 1,
                    )
                    await asyncio.sleep(float(bh.retry_after or 0))
                    response = await request_manager

                if response is None:
                    raise NoResponse("No response received")
                return response

    async def _check_response(self, r: ClientResponse, bh: BucketHandler):
        headers = dict(r.headers)

        # Update bucket info first
        for header in headers:
            if header == "X-RateLimit-Limit":
                bh.limit = int(headers["X-RateLimit-Limit"])
            elif header == "X-RateLimit-Remaining":
                bh.remaining = int(headers["X-RateLimit-Remaining"])
            elif header == "X-RateLimit-Reset":
                bh.reset = datetime.datetime.fromtimestamp(
                    float(headers["X-RateLimit-Reset"]),
                    datetime.timezone.utc,
                )
            elif header == "X-RateLimit-Bucket" and header != bh.bucket_hash:
                if bh.bucket_hash == "":
                    bh.bucket_hash = headers["X-RateLimit-Bucket"]
                old_hash = bh.bucket_hash
                bh.bucket_hash = headers["X-RateLimit-Bucket"]
                self.rate_limits.update_bucket_relations(old_hash, bh.bucket_hash)

        # Handle rate limits before other errors
        if r.status == 429:
            bh.retry_after = float(headers.get("X-RateLimit-Reset-After", 0))
            asyncio.ensure_future(bh.trigger_lock())

        # Check for errors using ErrorHandler
        try:
            response_data = (
                await r.json() if r.content_type == "application/json" else {}
            )
        except:
            response_data = {}

        ErrorHandler.raise_for_status(
            status=r.status, headers=headers, response=response_data
        )

    def set_new_token(
        self, token: Optional[str], token_type: Optional[str] = "bot"
    ) -> None:
        """Set a new token to use.

        Parameters
        ----------
        token : str
            The new token to use for the request.
        token_type : str, optional
            The type of token provided ('bot', 'bearer', 'user', None), by default 'bot'
        """
        if token_type == "bot":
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

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def close(self):
        if self._closed:
            return
        self._closed = True
        self.request_queue.running = False
        for worker in self.request_queue.workers:
            worker.cancel()
        await asyncio.gather(*self.request_queue.workers, return_exceptions=True)
        await self._session.close()
