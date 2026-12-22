"""The :class:`DiscordClient`, the entry point to the library.

The client sends HTTP requests to the Discord REST API and handles rate
limits for you. Endpoint methods are not defined here; they live in the path
namespaces in :mod:`discord_limits.paths` (``client.channel``,
``client.guild``, ...), which all funnel into :meth:`DiscordClient._request`.

Notes
-----
For every call, :meth:`DiscordClient._request`:

1. Builds the headers.
2. Finds the request's :class:`~discord_limits.rate_limits.BucketHandler`,
   keyed by Discord's bucket hash plus the channel, guild or webhook the
   request is for, and waits until the bucket allows a request.
3. Waits out any global pause, then takes a slot from the global 50
   requests per second limiter (interaction endpoints skip both).
4. Records the response's ``X-RateLimit-*`` headers on the bucket, and
   raises the matching :mod:`~discord_limits.errors` exception for a 4xx or
   5xx status. A successful body is read straight away, still inside the
   bucket, so the connection goes back to the pool.
5. On a 429 the bucket (or, for a global 429, every request) is paused for
   ``retry_after`` and the request is retried. A 5xx is retried with
   exponential backoff unless the method is ``POST``. Both stop after
   ``max_attempts``.
6. Turns the JSON body into the model the path method asked for (see
   :mod:`discord_limits.objects`), or returns ``None`` for an empty body.
"""

import asyncio
import json as _json
import logging
import warnings
from sys import version_info as python_version
from urllib.parse import quote
from typing import (
    Any,
    Dict,
    Literal,
    Mapping,
    Optional,
    Sequence,
    TypeVar,
    Union,
    overload,
)

from aiohttp import ClientResponse, ClientSession, ContentTypeError, FormData
from aiohttp import __version__ as aiohttp_version

from . import __version__
from .errors import (
    ClientClosed,
    InvalidParams,
    MaxAttemptsReached,
    ServerError,
    TooManyRequests,
    _ErrorHandler,
)
from .file import File
from .flags import Permissions
from .objects.base import Model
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

# The model type a path method asks ``_request`` to build.
_M = TypeVar("_M", bound=Model)

# Methods that are safe to send again after a 5xx. Repeating any of these
# leaves Discord in the same state as sending it once (deleting a deleted
# message, or setting a field to the same value). POST isn't on the list: a
# 502 can come back after Discord has already created the message.
_RETRYABLE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "PATCH", "DELETE"})

# The most files Discord accepts on one message (or webhook/interaction
# message). Checked before sending, so the caller gets a clear error rather
# than a 400 from Discord.
_MAX_FILES = 10


def _to_json(value: Any) -> Any:
    """Replace any models in a request body with their JSON form.

    Parameters
    ----------
    value : Any
        A request body, or part of one.

    Returns
    -------
    Any
        The same structure with every :class:`~discord_limits.objects.Model`
        replaced by ``model.to_dict()`` and every
        :class:`~discord_limits.Permissions` by its string form. Dicts and lists are copied, so the
        caller's objects are never changed.
    """
    if isinstance(value, Model):
        return value.to_dict()
    if isinstance(value, Permissions):
        # Discord expects permission bitsets as strings of digits.
        return str(int(value))
    if isinstance(value, dict):
        return {k: _to_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_json(v) for v in value]
    return value


def _build_form(
    payload: Any, files: Sequence[File], form_fields: bool
) -> FormData:
    """Build a ``multipart/form-data`` body for an upload.

    Parameters
    ----------
    payload : Any
        The JSON body, or None.
    files : Sequence of File
        The files to upload.
    form_fields : bool
        Send each key of ``payload`` as a separate form field and the file
        as ``file`` (sticker uploads), rather than ``payload_json`` and
        ``files[n]``.

    Returns
    -------
    aiohttp.FormData
        The body, ready to send.
    """
    # quote_fields=False sends file names as UTF-8 rather than percent-
    # encoding them, so Discord shows "ü.png" instead of "%C3%BC.png".
    form = FormData(quote_fields=False)
    if form_fields:
        for key, value in (payload or {}).items():
            if value is not None:
                form.add_field(key, str(value))
        file = files[0]
        form.add_field(
            "file", file.data, filename=file.filename, content_type=file.content_type
        )
        return form

    if payload is not None:
        form.add_field(
            "payload_json", _json.dumps(payload), content_type="application/json"
        )
    for index, file in enumerate(files):
        form.add_field(
            f"files[{index}]",
            file.data,
            filename=file.filename,
            content_type=file.content_type,
        )
    return form


class RequestMetrics:
    """Simple counters describing a client's request activity.

    The request counters count calls, not HTTP attempts: a call that is
    retried twice and then succeeds adds 1 to :attr:`requests_total` and
    :attr:`requests_successful`, and 2 to :attr:`retries`.

    Attributes
    ----------
    requests_total : int
        Number of requests started.
    requests_processing : int
        Number of requests currently in progress, including any waiting on a
        rate limit.
    requests_successful : int
        Number of requests that ended with a successful response.
    requests_failed : int
        Number of requests that ended with an exception, including running
        out of attempts (:class:`~discord_limits.errors.MaxAttemptsReached`).
    retries : int
        Number of extra attempts made after a 429 or a 5xx.
    rate_limits_hit : int
        Number of 429 responses received.
    """

    def __init__(self) -> None:
        self.requests_total: int = 0
        self.requests_processing: int = 0
        self.requests_successful: int = 0
        self.requests_failed: int = 0
        self.retries: int = 0
        self.rate_limits_hit: int = 0

    def get_stats(self) -> Dict[str, int]:
        """Return the counters as a dict.

        Returns
        -------
        dict of str to int
            Keys ``"total"``, ``"processing"``, ``"successful"``,
            ``"failed"``, ``"retries"`` and ``"rate_limits"``.
        """
        return {
            "total": self.requests_total,
            "processing": self.requests_processing,
            "successful": self.requests_successful,
            "failed": self.requests_failed,
            "retries": self.retries,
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

        A new session is created on first use. After :meth:`close` this
        raises instead, so a closed client can't quietly open a session that
        nothing will ever close.

        Returns
        -------
        aiohttp.ClientSession
            The open session.

        Raises
        ------
        ClientClosed
            If the client has been closed.
        """
        if self._closed:
            raise ClientClosed("This client has been closed. Create a new one.")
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
            ``"failed"``, ``"retries"`` and ``"rate_limits"``. See
            :class:`RequestMetrics` for what each counts.
        """
        return self.metrics.get_stats()

    async def _perform(
        self,
        method: str,
        path: str,
        metadata: Optional[str],
        json: Optional[JSONDict],
        params: Optional[RequestParams],
        request_headers: RequestHeaders,
        files: Optional[Sequence[File]] = None,
        form_fields: bool = False,
    ) -> Any:
        """Make a single HTTP attempt under the bucket and global limits.

        Parameters
        ----------
        method : str
            The HTTP method.
        path : str
            The API path, e.g. ``"/channels/123/messages"``.
        metadata : str or None
            Extra text that separates otherwise identical requests into
            different buckets.
        json : dict or None
            The JSON body, if any.
        params : dict or None
            Query-string parameters, if any.
        request_headers : dict of str to str
            The complete request headers.
        files : Sequence of File, optional
            Files to upload as ``multipart/form-data``.
        form_fields : bool, optional
            Send ``json``'s keys as separate form fields (sticker uploads).

        Returns
        -------
        Any
            The decoded JSON body, the text of a non-JSON body, or ``None``
            if the body is empty.

        Raises
        ------
        ResponseError
            If the response is a 4xx or 5xx (a subclass matching the status).
        """
        session = self._session
        assert session is not None  # guaranteed by _ensure_session
        url = self._base_url + path

        # Looked up on every attempt: if the first attempt taught us the
        # route's bucket hash, a retry should use the bucket under its real key.
        bucket = self.rate_limits.get_bucket(method, path, metadata)

        # A form body can only be sent once, so build a new one each attempt.
        # The keyword arguments are the same for both request branches below.
        body: Dict[str, Any]
        if files:
            body = {"data": _build_form(json, files, form_fields)}
            # aiohttp writes the multipart Content-Type, with its boundary.
            request_headers = {
                k: v for k, v in request_headers.items() if k != "Content-Type"
            }
        else:
            body = {"json": json}

        # The bucket first, then the global limit. Taking a global slot only
        # once the bucket allows the request means waiting on a busy bucket
        # doesn't use up the global allowance.
        async with bucket:
            if path.startswith("/interactions/"):
                # Discord exempts interaction endpoints from the global limit.
                response = await session.request(
                    method, url, params=params, headers=request_headers, **body
                )
            else:
                # Wait out a global 429 pause, then take a global slot.
                await self.rate_limits._wait_global()
                async with self.rate_limits.global_limiter:
                    response = await session.request(
                        method, url, params=params, headers=request_headers, **body
                    )
            # Checked inside the block so the bucket's limits are recorded
            # before the next waiting request is let in.
            await self._check_response(response, bucket, method, path, metadata)
            # Read the body before letting the next request in. Until the
            # body has been read, aiohttp holds on to the connection.
            return await self._read_body(response)

    @staticmethod
    async def _read_body(response: ClientResponse) -> Any:
        """Read a successful response's body.

        Parameters
        ----------
        response : aiohttp.ClientResponse
            A response whose status is below 400.

        Returns
        -------
        Any
            The decoded JSON for a JSON body, the text for any other body,
            or ``None`` when there is no body (for example a 204 No Content).
        """
        if response.status == 204:
            # Most "do something" endpoints (delete, pin, add role, ...)
            # answer 204 with nothing to read.
            response.release()
            return None
        if response.content_type == "application/json":
            return await response.json()
        text = await response.text()
        return text or None

    # The overloads tell type checkers what each call returns: the model when
    # ``model`` is given, a list of it with ``many=True``, either one when
    # ``many`` is a plain bool only known at run time, otherwise Any.
    @overload
    async def _request(
        self,
        method: str,
        path: str,
        *,
        headers: Optional[Mapping[str, Optional[str]]] = None,
        json: Optional[Any] = None,
        params: Optional[RequestParams] = None,
        auth: bool = True,
        metadata: Optional[str] = None,
        files: Optional[Sequence[File]] = None,
        form_fields: bool = False,
        model: type[_M],
        many: Literal[False] = False,
    ) -> _M: ...

    @overload
    async def _request(
        self,
        method: str,
        path: str,
        *,
        headers: Optional[Mapping[str, Optional[str]]] = None,
        json: Optional[Any] = None,
        params: Optional[RequestParams] = None,
        auth: bool = True,
        metadata: Optional[str] = None,
        files: Optional[Sequence[File]] = None,
        form_fields: bool = False,
        model: type[_M],
        many: Literal[True],
    ) -> list[_M]: ...

    @overload
    async def _request(
        self,
        method: str,
        path: str,
        *,
        headers: Optional[Mapping[str, Optional[str]]] = None,
        json: Optional[Any] = None,
        params: Optional[RequestParams] = None,
        auth: bool = True,
        metadata: Optional[str] = None,
        files: Optional[Sequence[File]] = None,
        form_fields: bool = False,
        model: type[_M],
        many: bool,
    ) -> Union[_M, list[_M]]: ...

    @overload
    async def _request(
        self,
        method: str,
        path: str,
        *,
        headers: Optional[Mapping[str, Optional[str]]] = None,
        json: Optional[Any] = None,
        params: Optional[RequestParams] = None,
        auth: bool = True,
        metadata: Optional[str] = None,
        files: Optional[Sequence[File]] = None,
        form_fields: bool = False,
        model: None = None,
        many: bool = False,
    ) -> Any: ...

    async def _request(
        self,
        method: str,
        path: str,
        *,
        headers: Optional[Mapping[str, Optional[str]]] = None,
        json: Optional[Any] = None,
        params: Optional[RequestParams] = None,
        auth: bool = True,
        metadata: Optional[str] = None,
        files: Optional[Sequence[File]] = None,
        form_fields: bool = False,
        model: Optional[type[Model]] = None,
        many: bool = False,
    ) -> Any:
        """Send a request to the Discord API with rate limiting and retries.

        This is what every path method calls. It is internal; use the path
        namespaces (``client.channel`` and so on) instead.

        A 429 is retried once its cooldown ends (the bucket, or for a global
        429 the whole client, stays closed until then). A 5xx is retried with
        exponential backoff, but only for methods that are safe to repeat:
        a ``POST`` that failed with a 502 may still have been carried out by
        Discord, and retrying it could, for example, send a message twice.

        Parameters
        ----------
        method : str
            The HTTP method, e.g. ``"GET"``.
        path : str
            The API path relative to the versioned base URL, e.g.
            ``"/channels/123/messages"``.
        headers : Mapping of str to str or None, optional
            Extra headers. Entries whose value is ``None`` are dropped, which
            lets callers pass optional headers such as
            ``{"X-Audit-Log-Reason": reason}`` without checking ``reason``
            first. ``X-Audit-Log-Reason`` is URL-encoded, as Discord
            requires. The mapping is copied, not modified.
        json : dict, list or None, optional
            The JSON body. A few endpoints, such as bulk overwriting
            application commands, take a JSON array. Models anywhere in it
            (an :class:`~discord_limits.objects.Embed`, say) are turned into
            JSON with ``to_dict()``.
        params : dict or None, optional
            Query-string parameters. ``bool`` values are sent as ``"true"``
            or ``"false"``, and parameters whose value is ``None`` are left
            out.
        auth : bool, optional
            Whether to send the ``Authorization`` header. Default ``True``.
        metadata : str or None, optional
            Extra text that puts otherwise identical requests in different
            buckets.
        files : Sequence of File, optional
            Files to upload. The request is then sent as
            ``multipart/form-data``: the files as ``files[0]``,
            ``files[1]`` and so on, and ``json`` as the ``payload_json``
            part. The caller adds the matching ``attachments`` entries to
            ``json``. At most 10 files can be sent.
        form_fields : bool, optional
            Send each key of ``json`` as its own form field, and the single
            file as ``file``, instead of using ``payload_json``. Only
            sticker uploads work this way. Default ``False``.
        model : type of Model or None, optional
            The model to build from the response body. ``None`` (the
            default) returns the decoded JSON unchanged.
        many : bool, optional
            Whether the body is a JSON array of ``model`` objects. Default
            ``False``.

        Returns
        -------
        Any
            ``model.from_dict(body)``, a list of models with ``many=True``,
            or the decoded body when ``model`` is ``None``. ``None`` if the
            response had no body.

        Raises
        ------
        ClientClosed
            If the client has been closed.
        MaxAttemptsReached
            If every one of ``max_attempts`` attempts was rate limited or got
            a server error. The last error is the ``__cause__``.
        InvalidParams
            If ``auth`` is true but no token is set, or more than 10
            ``files`` are given.
        ResponseError
            For a 4xx response other than 429, or a 5xx response to a
            ``POST`` (a subclass matching the status).
        ModelError
            If the body is missing a field ``model`` requires.
        """
        if self._closed:
            raise ClientClosed("This client has been closed. Create a new one.")

        await self._ensure_session()

        # Let callers pass models (such as Embed) anywhere in the body.
        json = _to_json(json)

        # Build a fresh dict so the caller's mapping is never changed. Path
        # methods pass optional headers unconditionally (for example
        # ``X-Audit-Log-Reason`` when no reason was given), so entries whose
        # value is None are dropped: aiohttp refuses non-str header values.
        request_headers: RequestHeaders = {
            k: v for k, v in (headers or {}).items() if v is not None
        }

        if params:
            # aiohttp refuses bool and None query values. Discord expects the
            # words "true"/"false", so convert bools here once for every path,
            # and leave out parameters that weren't given (None), the same
            # way None headers are dropped above.
            params = {
                k: ("true" if v else "false") if isinstance(v, bool) else v
                for k, v in params.items()
                if v is not None
            }

        reason = request_headers.get("X-Audit-Log-Reason")
        if reason is not None:
            # Discord requires the audit log reason to be URL-encoded, and an
            # HTTP header can't carry non-ASCII text such as emoji anyway.
            # Stray leading/trailing whitespace (a trailing newline, say) is
            # stripped first so it isn't sent as "%0A".
            request_headers["X-Audit-Log-Reason"] = quote(reason.strip(), safe=" ")

        if files and len(files) > _MAX_FILES:
            # Checked up front, before any rate limit wait or HTTP attempt.
            raise InvalidParams(
                f"Discord accepts at most {_MAX_FILES} files per message; "
                f"got {len(files)}."
            )

        # The client's own headers go last and so override any caller value.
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

        self.metrics.requests_total += 1
        self.metrics.requests_processing += 1
        try:
            last_error: Optional[Exception] = None
            for attempt in range(self.max_attempts):
                if attempt:
                    self.metrics.retries += 1
                try:
                    data = await self._perform(
                        method,
                        path,
                        metadata,
                        json,
                        params,
                        request_headers,
                        files,
                        form_fields,
                    )
                except TooManyRequests as e:
                    # The bucket (or, for a global 429, the whole client) was
                    # closed for ``retry_after`` in _check_response, so the
                    # next attempt waits at that gate. No extra sleep here.
                    self.metrics.rate_limits_hit += 1
                    logger.warning(
                        "Rate limited on %s %s; retrying after %.2fs (scope: %s)",
                        method,
                        path,
                        e.retry_after,
                        "global" if e.is_global else (e.scope or "unknown"),
                    )
                    last_error = e
                except ServerError as e:
                    if method.upper() not in _RETRYABLE_METHODS:
                        raise
                    last_error = e
                    if attempt + 1 < self.max_attempts:
                        # Usually a short-lived Discord or Cloudflare problem.
                        # Back off exponentially: 1s, 2s, 4s, ... up to 30s.
                        backoff = min(2**attempt, 30)
                        logger.warning(
                            "Server error %s on %s %s; retrying in %.1fs",
                            e.status,
                            method,
                            path,
                            backoff,
                        )
                        await asyncio.sleep(backoff)
                else:
                    self.metrics.requests_successful += 1
                    if model is None or data is None:
                        return data
                    if many:
                        return [model.from_dict(item) for item in data]
                    return model.from_dict(data)

            raise MaxAttemptsReached(
                f"Gave up on {method} {path} after {self.max_attempts} attempts"
            ) from last_error
        except Exception:
            # Every way out other than success counts as a failure, including
            # running out of attempts.
            self.metrics.requests_failed += 1
            raise
        finally:
            self.metrics.requests_processing -= 1

    async def _check_response(
        self,
        response: ClientResponse,
        bucket: BucketHandler,
        method: str,
        path: str,
        metadata: Optional[str],
    ) -> None:
        """Record a response's rate-limit headers and raise on error statuses.

        Parameters
        ----------
        response : aiohttp.ClientResponse
            The response to inspect.
        bucket : BucketHandler
            The bucket the request was made on.
        method, path, metadata
            The request, used to record which bucket hash its route has.

        Raises
        ------
        ResponseError
            If the status is 400 or higher (a subclass matching the status).
            For a 429 the bucket, or for a global 429 every request, is
            paused for the cooldown first.
        """
        headers = response.headers  # aiohttp CIMultiDict: case-insensitive.

        bucket._update(headers)
        bucket_hash = headers.get("X-RateLimit-Bucket")
        if bucket_hash:
            self.rate_limits._learn_hash(method, path, metadata, bucket_hash, bucket)

        if response.status < 400:
            return

        # Error bodies carry Discord's error code and message, and a 429's
        # carries ``retry_after``. Only parse it if it claims to be JSON.
        try:
            body = (
                await response.json()
                if response.content_type == "application/json"
                else {}
            )
        except (ContentTypeError, ValueError):
            body = {}

        try:
            _ErrorHandler.raise_for_status(
                status=response.status, headers=headers, response=body
            )
        except TooManyRequests as e:
            # Pause before re-raising, so no other request gets in first.
            if e.is_global:
                # The global limit covers every route, so stop everything.
                self.rate_limits._lock_global(e.retry_after)
            else:
                bucket._lock_for(e.retry_after)
            raise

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

        Raises
        ------
        ClientClosed
            If the client has already been closed.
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
        """Close the client and its HTTP session.

        Safe to call more than once; later calls do nothing. A closed client
        can't be used again: requests raise
        :class:`~discord_limits.errors.ClientClosed`.
        """
        if self._closed:
            return
        self._closed = True
        # Stop the timers that re-open buckets after a 429.
        self.rate_limits._close()
        if self._session is not None and not self._session.closed:
            await self._session.close()
