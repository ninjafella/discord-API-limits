"""Small utility functions for working with Discord IDs.

Discord IDs are *snowflakes*: 64-bit integers whose top 42 bits are a
millisecond timestamp counted from the Discord epoch (2015-01-01 00:00 UTC).
That means the creation time of any user, message, channel and so on can be
read straight from its ID without an API call.
"""

import datetime
from .errors import OldMessageID

__all__ = ["snowflake_time", "check_bulk_delete_ids"]

# Note: the Discord epoch, 1420070400000 ms, is 2015-01-01T00:00:00Z.


def snowflake_time(id: int, /) -> datetime.datetime:
    """Return the creation time encoded in a snowflake ID.

    .. versionchanged:: 2.0
        The ``id`` parameter is now positional-only.

    Parameters
    ----------
    id : int
        The snowflake ID.

    Returns
    -------
    datetime.datetime
        A timezone-aware UTC datetime for when the snowflake was created.

    Examples
    --------
    >>> snowflake_time(175928847299117063)
    datetime.datetime(2016, 4, 30, 11, 18, 25, 796000, tzinfo=datetime.timezone.utc)
    """
    # The low 22 bits hold worker/process/increment data; shifting them off
    # leaves milliseconds since the Discord epoch. Add the epoch to get Unix
    # milliseconds, then divide to get seconds.
    timestamp = ((id >> 22) + 1420070400000) / 1000
    return datetime.datetime.fromtimestamp(timestamp, tz=datetime.timezone.utc)


def check_bulk_delete_ids(message_ids: list[int]):
    """Check that every message is young enough to be bulk deleted.

    Discord's bulk-delete endpoint refuses messages that are 14 days old or
    older. Calling this first gives a clear error instead of a generic
    400 Bad Request.

    Parameters
    ----------
    message_ids : list of int
        The message IDs to check. Strings of digits are accepted too; each
        value is passed through ``int()``.

    Raises
    ------
    OldMessageID
        On the first message ID that is 14 days old or older.
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    for message in message_ids:
        if (now - snowflake_time(int(message))) >= datetime.timedelta(days=14):
            raise OldMessageID(
                message,
                f"The message ID {message} is older than 14 days and cannot be deleted in bulk.",
            )
