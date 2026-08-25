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

# Basic type aliases
TokenType = Literal["bot", "bearer", "user", None]
PathStr = str
BucketHash = str
JSONDict = Dict[str, Any]

RequestData = Union[Dict[str, Any], None]
RequestHeaders = Dict[str, str]
RequestParams = Dict[str, Any]


class RateLimitHeaders(TypedDict, total=False):
    """Type definition for Discord rate limit response headers"""

    limit: str  # X-RateLimit-Limit
    remaining: str  # X-RateLimit-Remaining
    reset: str  # X-RateLimit-Reset
    reset_after: str  # X-RateLimit-Reset-After
    bucket: str  # X-RateLimit-Bucket
    retry_after: str  # retry-after


class DiscordResponse(TypedDict, total=False):
    """Base type for Discord API responses"""

    code: int
    message: str


class ErrorResponse(DiscordResponse):
    """Type for Discord error responses"""

    errors: Dict[str, Any]


class BucketInfo(TypedDict):
    """Type for bucket rate limit information"""

    limit: Optional[int]
    remaining: Optional[int]
    reset: Optional[datetime]
    retry_after: Optional[float]
    bucket_hash: str


# Generic types for collections
T = TypeVar("T")
BucketType = TypeVar("BucketType", bound="BucketHandler")
