"""Tests for snowflake helpers."""

import datetime

import pytest

from discord_limits import helpers
from discord_limits.errors import OldMessageID

DISCORD_EPOCH_MS = 1420070400000


def _snowflake_for(dt: datetime.datetime) -> int:
    ms = int(dt.timestamp() * 1000)
    return (ms - DISCORD_EPOCH_MS) << 22


def test_snowflake_time_epoch():
    # A snowflake of 0 corresponds to the Discord epoch, 2015-01-01 UTC.
    result = helpers.snowflake_time(0)
    assert result == datetime.datetime(
        2015, 1, 1, tzinfo=datetime.timezone.utc
    )
    assert result.tzinfo is datetime.timezone.utc


def test_snowflake_time_is_monotonic():
    assert helpers.snowflake_time(1 << 22) > helpers.snowflake_time(0)


def test_snowflake_time_known_value():
    # 175928847299117063 is a documented example -> 2016-04-30 11:18:25.796 UTC
    result = helpers.snowflake_time(175928847299117063)
    assert result.year == 2016
    assert result.month == 4
    assert result.day == 30


def test_bulk_delete_rejects_old_messages():
    old_dt = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=30)
    with pytest.raises(OldMessageID):
        helpers.check_bulk_delete_ids([_snowflake_for(old_dt)])


def test_bulk_delete_allows_recent_messages():
    recent_dt = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)
    # Should not raise.
    helpers.check_bulk_delete_ids([_snowflake_for(recent_dt)])


def test_bulk_delete_reports_offending_id():
    old_dt = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=30)
    offending = _snowflake_for(old_dt)
    with pytest.raises(OldMessageID) as exc_info:
        helpers.check_bulk_delete_ids([offending])
    assert exc_info.value.message_id == offending
