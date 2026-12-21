"""Tests for the error mapping and 429 parsing."""

import pytest
from multidict import CIMultiDict

from discord_limits.errors import (
    BadRequest,
    ErrorContext,
    _ErrorHandler,
    Forbidden,
    GatewayUnavailable,
    InternalServerError,
    NotFound,
    ResponseError,
    ServerError,
    TooManyRequests,
    Unauthorized,
    UnknownError,
)


@pytest.mark.parametrize(
    "status,expected",
    [
        (400, BadRequest),
        (401, Unauthorized),
        (403, Forbidden),
        (404, NotFound),
        (429, TooManyRequests),
        (500, InternalServerError),
        (502, GatewayUnavailable),
        (503, GatewayUnavailable),
        (504, GatewayUnavailable),
    ],
)
def test_status_maps_to_expected_error(status, expected):
    with pytest.raises(expected):
        _ErrorHandler.raise_for_status(status=status, headers={}, response={})


def test_unmapped_4xx_is_unknown_error():
    with pytest.raises(UnknownError):
        _ErrorHandler.raise_for_status(status=418, headers={}, response={})


def test_unmapped_5xx_is_retryable_server_error():
    with pytest.raises(ServerError):
        _ErrorHandler.raise_for_status(status=599, headers={}, response={})


def test_5xx_errors_are_server_errors():
    # 500/502/503/504 should all be catchable as the retryable ServerError base.
    for status in (500, 502, 503, 504):
        with pytest.raises(ServerError):
            _ErrorHandler.raise_for_status(status=status, headers={}, response={})


def test_status_below_400_does_not_raise():
    # Should simply return without raising.
    _ErrorHandler.raise_for_status(status=200, headers={}, response={})
    _ErrorHandler.raise_for_status(status=204, headers={}, response={})


def test_api_message_and_code_are_surfaced():
    with pytest.raises(Forbidden) as exc_info:
        _ErrorHandler.raise_for_status(
            status=403,
            headers={},
            response={"message": "Missing Permissions", "code": 50013},
        )
    err = exc_info.value
    assert err.code == 50013
    assert "Missing Permissions" in str(err)
    assert err.status == 403


def test_too_many_requests_retry_after_from_body():
    ctx = ErrorContext(
        status=429,
        message="Too Many Requests",
        headers={},
        raw_response={"retry_after": 0.75, "global": False},
    )
    err = TooManyRequests(ctx)
    assert err.retry_after == 0.75
    assert err.is_global is False


def test_too_many_requests_retry_after_from_header_when_no_body():
    err = TooManyRequests(
        ErrorContext(
            status=429,
            message="Too Many Requests",
            headers={"X-RateLimit-Reset-After": "2.5"},
            raw_response={},
        )
    )
    assert err.retry_after == 2.5


def test_too_many_requests_retry_after_case_insensitive_header():
    # A plain dict with canonical casing must still be found by the parser.
    err = TooManyRequests(
        ErrorContext(
            status=429,
            message="Too Many Requests",
            headers={"Retry-After": "3"},
            raw_response={},
        )
    )
    assert err.retry_after == 3.0


def test_too_many_requests_global_from_body():
    err = TooManyRequests(
        ErrorContext(
            status=429,
            message="x",
            headers={},
            raw_response={"retry_after": 1, "global": True},
        )
    )
    assert err.is_global is True


def test_too_many_requests_global_from_header():
    err = TooManyRequests(
        ErrorContext(
            status=429,
            message="x",
            headers=CIMultiDict({"X-RateLimit-Global": "true"}),
            raw_response={},
        )
    )
    assert err.is_global is True


def test_too_many_requests_global_from_scope():
    err = TooManyRequests(
        ErrorContext(
            status=429,
            message="x",
            headers={"X-RateLimit-Scope": "global"},
            raw_response={},
        )
    )
    assert err.is_global is True


def test_too_many_requests_defaults_when_nothing_present():
    err = TooManyRequests(
        ErrorContext(status=429, message="x", headers={}, raw_response={})
    )
    assert err.retry_after == 0.0
    assert err.is_global is False


def test_response_error_is_exception():
    assert issubclass(ResponseError, Exception)
    assert issubclass(TooManyRequests, ResponseError)
    assert issubclass(InternalServerError, ServerError)
