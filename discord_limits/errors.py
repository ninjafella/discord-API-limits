from dataclasses import dataclass
from typing import Type, Dict, Optional, Any


# class DiscordClientError(Exception):
#    pass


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
    headers: Optional[Dict[str, Any]] = None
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
        super().__init__(self.message)


class InternalServerError(ResponseError):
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
        self.retry_after = float(self.headers.get("retry-after", 0))


class OldMessageID(Exception):
    def __init__(self, message_id: int, msg: str):
        self.message = message_id
        super().__init__(msg)


class ErrorHandler:
    _error_map: Dict[int, Type[ResponseError]] = {
        400: BadRequest,
        401: Unauthorized,
        403: Forbidden,
        404: NotFound,
        429: TooManyRequests,
        500: InternalServerError,
    }

    _error_messages: Dict[int, str] = {
        400: "Bad Request",
        401: "Unauthorized",
        403: "Forbidden",
        404: "Not Found",
        429: "Too Many Requests",
        500: "Internal Server Error",
    }

    @classmethod
    def raise_for_status(
        cls,
        status: int,
        headers: Dict[str, Any],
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
            error_class = cls._error_map.get(status, UnknownError)
            raise error_class(context)
