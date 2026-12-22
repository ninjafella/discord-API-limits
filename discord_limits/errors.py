"""Exceptions raised by ``discord_limits``.

There are two families of exception:

* **Library errors** raised before or around a request:
  :class:`InvalidParams`, :class:`NoResponse`, :class:`MaxAttemptsReached`,
  :class:`ClientClosed` and :class:`OldMessageID`.
* **HTTP errors** raised when Discord answers with a 4xx or 5xx status. They
  all derive from :class:`ResponseError`, which carries the status code,
  headers and parsed JSON body. 5xx errors additionally derive from
  :class:`ServerError`. The client retries those automatically with
  exponential backoff, but only for requests that are safe to repeat (not
  ``POST``).

Examples
--------
Catch a missing-permissions error and inspect Discord's error code::

    from discord_limits.errors import Forbidden

    try:
        await client.channel.create_message(channel_id, content="hi")
    except Forbidden as e:
        print(e.status, e.code, e.message)  # 403 50013 "Forbidden: Missing Permissions"
"""

from dataclasses import dataclass
from typing import Type, Dict, Optional, Any, Mapping

__all__ = [
    "InvalidParams",
    "NoResponse",
    "MaxAttemptsReached",
    "ClientClosed",
    "ErrorContext",
    "ResponseError",
    "ServerError",
    "InternalServerError",
    "GatewayUnavailable",
    "UnknownError",
    "BadRequest",
    "Unauthorized",
    "Forbidden",
    "NotFound",
    "TooManyRequests",
    "OldMessageID",
    "GatewayClosed",
]


class InvalidParams(Exception):
    """Raised when the client or a path method is given invalid arguments.

    Examples include an ``api_version`` below 6, calling an endpoint that
    needs authentication when no token is set, or passing an unsupported
    combination of options to a path method.
    """

    pass


class NoResponse(Exception):
    """Raised when a request completes without producing a response object."""

    pass


class MaxAttemptsReached(Exception):
    """Raised when a request has been retried ``max_attempts`` times.

    Requests that receive a 429 (rate limited) or a 5xx (server error) are
    retried automatically. Once the number of attempts reaches the client's
    ``max_attempts`` this exception is raised instead of trying again. The
    last error is available as ``__cause__``.
    """

    pass


class ClientClosed(Exception):
    """Raised when a request is made on a client that has been closed.

    A closed client can't be reopened. Create a new
    :class:`~discord_limits.DiscordClient` instead.
    """

    pass


@dataclass
class ErrorContext:
    """The details of a failed HTTP response, used to build a :class:`ResponseError`.

    Parameters
    ----------
    status : int
        The HTTP status code.
    message : str
        A human-readable description, usually the standard reason phrase
        for ``status`` (e.g. ``"Not Found"``).
    headers : Mapping[str, Any] or None, optional
        The response headers. ``None`` is replaced with an empty dict.
    raw_response : dict or None, optional
        The parsed JSON body of the response. ``None`` is replaced with an
        empty dict.
    """

    status: int
    message: str
    headers: Optional[Mapping[str, Any]] = None
    raw_response: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        """Replace ``None`` headers and body with empty dicts."""
        self.headers = self.headers or {}
        self.raw_response = self.raw_response or {}


class ResponseError(Exception):
    """Base class for every error raised because of a 4xx or 5xx response.

    Catch this to handle any HTTP error from Discord in one place.

    Parameters
    ----------
    context : ErrorContext
        The details of the failed response.

    Attributes
    ----------
    status : int
        The HTTP status code.
    message : str
        The reason phrase, followed by Discord's own error message when the
        body contained one, e.g. ``"Forbidden: Missing Permissions"``. This
        is also the exception's string form.
    headers : Mapping[str, Any]
        The response headers.
    raw_response : dict
        The parsed JSON body (empty if the body wasn't JSON).
    code : int or None
        Discord's JSON error code (for example ``50013`` for "Missing
        Permissions"), or ``None`` if the body didn't include one. See
        Discord's "JSON Error Codes" documentation for the full list.
    """

    def __init__(self, context: ErrorContext):
        self.status = context.status
        self.message = context.message
        self.headers = context.headers or {}
        self.raw_response = context.raw_response or {}
        # Surface Discord's JSON error code/message when present. Discord's
        # message is far more useful than the bare reason phrase, so it is
        # appended to ``message`` (and therefore to ``str(exc)``).
        self.code: Optional[int] = None
        if isinstance(self.raw_response, dict):
            self.code = self.raw_response.get("code")
            api_message = self.raw_response.get("message")
            if api_message:
                self.message = f"{context.message}: {api_message}"
        super().__init__(self.message)


class ServerError(ResponseError):
    """Base class for 5xx responses from Discord.

    These are treated as temporary: the client retries them automatically
    with exponential backoff (1s, 2s, 4s, ... capped at 30s) until
    ``max_attempts`` is reached, at which point :class:`MaxAttemptsReached`
    is raised. Any 5xx status without a more specific class is raised as a
    plain ``ServerError``.
    """

    pass


class InternalServerError(ServerError):
    """Raised for a 500 Internal Server Error response."""

    pass


class GatewayUnavailable(ServerError):
    """Raised for 502 Bad Gateway, 503 Service Unavailable or 504 Gateway Timeout."""

    pass


class UnknownError(ResponseError):
    """Raised for a 4xx status that has no more specific exception class."""

    pass


class BadRequest(ResponseError):
    """Raised for a 400 Bad Request response.

    Usually means the request body or parameters were invalid. Discord's
    ``errors`` object describing which fields were wrong is available in
    :attr:`raw_response`.
    """

    pass


class Unauthorized(ResponseError):
    """Raised for a 401 Unauthorized response (missing or invalid token)."""

    pass


class Forbidden(ResponseError):
    """Raised for a 403 Forbidden response (the token lacks permission)."""

    pass


class NotFound(ResponseError):
    """Raised for a 404 Not Found response (the resource doesn't exist)."""

    pass


class TooManyRequests(ResponseError):
    """Raised for a 429 Too Many Requests response.

    The client catches this internally, waits ``retry_after`` seconds and
    retries, so users only see it indirectly (as :class:`MaxAttemptsReached`
    if the retries run out).

    Parameters
    ----------
    context : ErrorContext
        The details of the failed response.

    Attributes
    ----------
    retry_after : float
        How many seconds to wait before retrying. Taken from the JSON body's
        ``retry_after`` field, falling back to the ``X-RateLimit-Reset-After``
        header and then the ``Retry-After`` header. ``0.0`` if none of them
        is present or parseable.
    is_global : bool
        ``True`` if this was the global rate limit rather than a per-route
        bucket limit. The client then pauses *every* request, not just this
        route's.
    scope : str or None
        Discord's ``X-RateLimit-Scope`` header: ``"user"`` (this bot's
        per-route limit), ``"global"`` (this bot's global limit) or
        ``"shared"`` (a limit on the resource itself, shared with everyone
        using it). Shared 429s don't count towards Discord's invalid-request
        limit. None if the header wasn't sent.
    """

    def __init__(self, context: ErrorContext):
        super().__init__(context)
        headers = context.headers or {}
        body = context.raw_response or {}

        # The authoritative wait for a 429 is the ``retry_after`` field in the
        # JSON body (float seconds). Fall back to the headers when the body is
        # unavailable (e.g. a 429 from Cloudflare rather than Discord).
        # ``headers`` may be an aiohttp ``CIMultiDict`` or a plain dict, so a
        # case-insensitive lookup is used either way.
        retry_after = body.get("retry_after") if isinstance(body, dict) else None
        if retry_after is None:
            retry_after = _get_ci(headers, "X-RateLimit-Reset-After")
        if retry_after is None:
            retry_after = _get_ci(headers, "Retry-After")
        try:
            self.retry_after = float(retry_after) if retry_after is not None else 0.0
        except (TypeError, ValueError):
            self.retry_after = 0.0

        # A global rate limit is signalled by any of: the body ``global``
        # flag, the ``X-RateLimit-Global`` header, or an ``X-RateLimit-Scope``
        # of ``global``.
        is_global = bool(body.get("global")) if isinstance(body, dict) else False
        is_global = is_global or _truthy(_get_ci(headers, "X-RateLimit-Global"))
        scope = _get_ci(headers, "X-RateLimit-Scope")
        self.scope = str(scope).lower() if scope is not None else None
        is_global = is_global or self.scope == "global"
        self.is_global = is_global


class OldMessageID(Exception):
    """Raised when a message is too old to be bulk deleted.

    Discord's bulk-delete endpoint rejects messages older than 14 days.
    :func:`discord_limits.helpers.check_bulk_delete_ids` raises this before
    the request is sent.

    Parameters
    ----------
    message_id : int
        The ID of the offending message.
    msg : str
        The error message.

    Attributes
    ----------
    message_id : int
        The ID of the offending message.
    """

    def __init__(self, message_id: int, msg: str):
        self.message_id = message_id
        super().__init__(msg)


def _get_ci(headers: Mapping[str, Any], key: str) -> Any:
    """Look up a header case-insensitively. Works for plain dicts too.

    Parameters
    ----------
    headers : Mapping[str, Any] or None
        The headers to search. aiohttp's ``CIMultiDict`` is already
        case-insensitive; plain dicts are scanned.
    key : str
        The header name.

    Returns
    -------
    Any
        The header value, or ``None`` if it isn't present.
    """
    if headers is None:
        return None
    # aiohttp's CIMultiDict already does case-insensitive ``get``, so try the
    # fast path first.
    try:
        value = headers.get(key)
    except AttributeError:
        return None
    if value is not None:
        return value
    # Fall back to a linear scan for plain dicts with differently-cased keys.
    lowered = key.lower()
    for existing_key, existing_value in headers.items():
        if existing_key.lower() == lowered:
            return existing_value
    return None


def _truthy(value: Any) -> bool:
    """Interpret a header value as a boolean.

    Parameters
    ----------
    value : Any
        The header value. ``"true"`` and ``"1"`` (any case) count as true.

    Returns
    -------
    bool
        ``True`` for a truthy header value, ``False`` otherwise (including
        ``None``).
    """
    return str(value).lower() in ("true", "1") if value is not None else False


class _ErrorHandler:
    """Map HTTP status codes to exceptions and raise them.

    Internal: the client calls :meth:`raise_for_status` on every response.
    """

    # Status code -> exception class. Statuses not listed fall back to
    # ``ServerError`` (5xx) or ``UnknownError`` (4xx) in ``raise_for_status``.
    _error_map: Dict[int, Type[ResponseError]] = {
        400: BadRequest,
        401: Unauthorized,
        403: Forbidden,
        404: NotFound,
        429: TooManyRequests,
        500: InternalServerError,
        502: GatewayUnavailable,
        503: GatewayUnavailable,
        504: GatewayUnavailable,
    }

    # Status code -> reason phrase used as the base of the exception message.
    _error_messages: Dict[int, str] = {
        400: "Bad Request",
        401: "Unauthorized",
        403: "Forbidden",
        404: "Not Found",
        429: "Too Many Requests",
        500: "Internal Server Error",
        502: "Bad Gateway",
        503: "Service Unavailable",
        504: "Gateway Timeout",
    }

    @classmethod
    def raise_for_status(
        cls,
        status: int,
        headers: Mapping[str, Any],
        response: Optional[Dict] = None,
    ):
        """Raise the matching :class:`ResponseError` subclass for a 4xx/5xx status.

        Does nothing for statuses below 400.

        Parameters
        ----------
        status : int
            The HTTP status code.
        headers : Mapping[str, Any]
            The response headers.
        response : dict or None, optional
            The parsed JSON body of the response.

        Raises
        ------
        ResponseError
            The subclass mapped to ``status``; for an unmapped status,
            :class:`ServerError` if it is 5xx or :class:`UnknownError` if 4xx.
        """
        if status >= 400:
            context = ErrorContext(
                status=status,
                message=cls._error_messages.get(
                    status, f"Request failed with status {status}"
                ),
                headers=headers,
                raw_response=response or {},
            )
            # Any unmapped 5xx should still be treated as a retryable server
            # error, so the client's retry logic kicks in.
            error_class = cls._error_map.get(status)
            if error_class is None:
                error_class = ServerError if status >= 500 else UnknownError
            raise error_class(context)


class GatewayClosed(Exception):
    """Raised when Discord closes the gateway connection for good.

    Most disconnects are handled for you by reconnecting and resuming. This
    is only raised for close codes where trying again can't help, such as an
    invalid token (4004) or asking for privileged intents the bot hasn't
    been given (4014).

    Parameters
    ----------
    code : int
        The WebSocket close code.
    reason : str
        What the code means.

    Attributes
    ----------
    code : int
        The WebSocket close code.
    reason : str
        What the code means.
    """

    def __init__(self, code: int, reason: str) -> None:
        self.code = code
        self.reason = reason
        super().__init__(f"Gateway closed with code {code}: {reason}")
