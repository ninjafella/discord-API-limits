from dataclasses import dataclass
from typing import Type, Dict, Optional, Any, Mapping


class InvalidParams(Exception):
    pass


class NoResponse(Exception):
    pass


class MaxAttemptsReached(Exception):
    pass


@dataclass
class ErrorContext:
    status: int
    message: str
    headers: Optional[Mapping[str, Any]] = None
    raw_response: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        self.headers = self.headers or {}
        self.raw_response = self.raw_response or {}


class ResponseError(Exception):
    def __init__(self, context: ErrorContext):
        self.status = context.status
        self.message = context.message
        self.headers = context.headers or {}
        self.raw_response = context.raw_response or {}
        # Surface Discord's JSON error code/message when present.
        self.code: Optional[int] = None
        if isinstance(self.raw_response, dict):
            self.code = self.raw_response.get("code")
            api_message = self.raw_response.get("message")
            if api_message:
                self.message = f"{context.message}: {api_message}"
        super().__init__(self.message)


class ServerError(ResponseError):
    """Base class for retryable 5xx responses from Discord."""

    pass


class InternalServerError(ServerError):
    pass


class GatewayUnavailable(ServerError):
    pass


class UnknownError(ResponseError):
    pass


class BadRequest(ResponseError):
    pass


class Unauthorized(ResponseError):
    pass


class Forbidden(ResponseError):
    pass


class NotFound(ResponseError):
    pass


class TooManyRequests(ResponseError):
    def __init__(self, context: ErrorContext):
        super().__init__(context)
        headers = context.headers or {}
        body = context.raw_response or {}

        # The authoritative wait for a 429 is the ``retry_after`` field in the
        # JSON body (float seconds). Fall back to the headers when the body is
        # unavailable. ``headers`` may be an aiohttp ``CIMultiDict`` (or a
        # plain dict); use a case-insensitive lookup either way.
        retry_after = body.get("retry_after") if isinstance(body, dict) else None
        if retry_after is None:
            retry_after = _get_ci(headers, "X-RateLimit-Reset-After")
        if retry_after is None:
            retry_after = _get_ci(headers, "Retry-After")
        try:
            self.retry_after = float(retry_after) if retry_after is not None else 0.0
        except (TypeError, ValueError):
            self.retry_after = 0.0

        # A global rate limit is signalled either by the body ``global`` flag,
        # the ``X-RateLimit-Global`` header, or an ``X-RateLimit-Scope`` of
        # ``global``.
        is_global = bool(body.get("global")) if isinstance(body, dict) else False
        is_global = is_global or _truthy(_get_ci(headers, "X-RateLimit-Global"))
        is_global = is_global or str(_get_ci(headers, "X-RateLimit-Scope") or "").lower() == "global"
        self.is_global = is_global


class OldMessageID(Exception):
    def __init__(self, message_id: int, msg: str):
        self.message = message_id
        super().__init__(msg)


def _get_ci(headers: Mapping[str, Any], key: str) -> Any:
    """Case-insensitive header lookup that works for plain dicts too."""
    if headers is None:
        return None
    # aiohttp's CIMultiDict already does case-insensitive ``get``.
    try:
        value = headers.get(key)
    except AttributeError:
        return None
    if value is not None:
        return value
    lowered = key.lower()
    for existing_key, existing_value in headers.items():
        if existing_key.lower() == lowered:
            return existing_value
    return None


def _truthy(value: Any) -> bool:
    return str(value).lower() in ("true", "1") if value is not None else False


class ErrorHandler:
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
        if status >= 400:
            context = ErrorContext(
                status=status,
                message=cls._error_messages.get(
                    status, f"Request failed with status {status}"
                ),
                headers=headers,
                raw_response=response or {},
            )
            # Any unmapped 5xx should still be treated as a retryable server error.
            error_class = cls._error_map.get(status)
            if error_class is None:
                error_class = ServerError if status >= 500 else UnknownError
            raise error_class(context)
