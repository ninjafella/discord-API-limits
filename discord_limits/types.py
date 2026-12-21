"""Type aliases and ``TypedDict`` definitions used across ``discord_limits``.

These exist to make signatures self-describing for type checkers and IDE
autocomplete. At runtime they are plain ``str``/``dict`` types.

Attributes
----------
TokenType : typing.Literal
    The accepted values for a client's ``token_type``: ``"bot"``,
    ``"bearer"``, ``"user"`` or ``None``.
PathStr : type
    Alias of ``str``. A *bucket path*, the key the client builds for a
    request before its bucket is known, e.g. ``"GET:/channels/123/messages"``.
BucketHash : type
    Alias of ``str``. The opaque bucket identifier Discord sends in the
    ``X-RateLimit-Bucket`` header.
JSONDict : type
    Alias of ``Dict[str, Any]``. A JSON object sent as a request body.
RequestData : type
    Alias of ``Optional[Dict[str, Any]]``. A request body that may be absent.
RequestHeaders : type
    Alias of ``Dict[str, str]``. HTTP headers for a request.
RequestParams : type
    Alias of ``Dict[str, Any]``. Query-string parameters for a request.
"""

from typing import (
    Dict,
    Optional,
    Any,
    Union,
    Literal,
    TypedDict,
    TypeVar,
    TYPE_CHECKING,
)
from datetime import datetime

if TYPE_CHECKING:
    from .rate_limits import BucketHandler

__all__ = [
    "TokenType",
    "PathStr",
    "BucketHash",
    "JSONDict",
    "RequestData",
    "RequestHeaders",
    "RequestParams",
    "RateLimitHeaders",
    "DiscordResponse",
    "ErrorResponse",
    "BucketInfo",
]

# Basic type aliases
TokenType = Literal["bot", "bearer", "user", None]
PathStr = str
BucketHash = str
JSONDict = Dict[str, Any]

RequestData = Union[Dict[str, Any], None]
RequestHeaders = Dict[str, str]
RequestParams = Dict[str, Any]


class RateLimitHeaders(TypedDict, total=False):
    """The rate-limit headers Discord sends on a response.

    All keys are optional and every value is a string, exactly as it
    appears in the HTTP header.

    Attributes
    ----------
    limit : str
        ``X-RateLimit-Limit``: requests allowed per window.
    remaining : str
        ``X-RateLimit-Remaining``: requests left in the current window.
    reset : str
        ``X-RateLimit-Reset``: Unix timestamp (seconds, may be fractional)
        at which the bucket refills.
    reset_after : str
        ``X-RateLimit-Reset-After``: seconds until the bucket refills.
    bucket : str
        ``X-RateLimit-Bucket``: the bucket hash.
    retry_after : str
        ``Retry-After``: seconds to wait after a 429.
    """

    limit: str  # X-RateLimit-Limit
    remaining: str  # X-RateLimit-Remaining
    reset: str  # X-RateLimit-Reset
    reset_after: str  # X-RateLimit-Reset-After
    bucket: str  # X-RateLimit-Bucket
    retry_after: str  # retry-after


class DiscordResponse(TypedDict, total=False):
    """Common fields of a Discord error body.

    Attributes
    ----------
    code : int
        Discord's JSON error code.
    message : str
        Discord's human-readable error message.
    """

    code: int
    message: str


class ErrorResponse(DiscordResponse):
    """A Discord error body, including the per-field ``errors`` object.

    Attributes
    ----------
    errors : dict
        Nested description of which request fields were invalid (sent with
        400 Bad Request responses).
    """

    errors: Dict[str, Any]


class BucketInfo(TypedDict):
    """A snapshot of a :class:`~discord_limits.rate_limits.BucketHandler`'s state.

    Attributes
    ----------
    limit : int or None
        Requests allowed per window.
    remaining : int or None
        Requests left in the current window.
    reset : datetime.datetime or None
        When the bucket refills.
    retry_after : float or None
        The most recent 429 cooldown, in seconds.
    bucket_hash : str
        The bucket hash.
    """

    limit: Optional[int]
    remaining: Optional[int]
    reset: Optional[datetime]
    retry_after: Optional[float]
    bucket_hash: str


# Generic type variables (currently unused within the library).
_T = TypeVar("_T")
_BucketType = TypeVar("_BucketType", bound="BucketHandler")
