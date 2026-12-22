"""Gateway opcodes and close codes."""

from __future__ import annotations

import enum

__all__ = ["CloseCode", "OpCode"]


class OpCode(enum.IntEnum):
    """The ``op`` field of a gateway payload: what kind of message it is.

    See https://docs.discord.com/developers/topics/opcodes-and-status-codes#gateway-gateway-opcodes
    """

    #: Received: an event, such as ``MESSAGE_CREATE``.
    DISPATCH = 0
    #: Both ways: a heartbeat. Discord can ask for one at any time.
    HEARTBEAT = 1
    #: Sent: start a new session.
    IDENTIFY = 2
    #: Sent: change the bot's status and activity.
    PRESENCE_UPDATE = 3
    #: Sent: join, move between or leave voice channels.
    VOICE_STATE_UPDATE = 4
    #: Sent: carry on a session after reconnecting.
    RESUME = 6
    #: Received: reconnect and resume.
    RECONNECT = 7
    #: Sent: ask for a server's members.
    REQUEST_GUILD_MEMBERS = 8
    #: Received: the session can't be used. ``d`` says if it can be resumed.
    INVALID_SESSION = 9
    #: Received first, with the heartbeat interval.
    HELLO = 10
    #: Received: a heartbeat was received.
    HEARTBEAT_ACK = 11
    #: Sent: ask for soundboard sounds.
    REQUEST_SOUNDBOARD_SOUNDS = 31
    #: Sent: ask for extra channel information, such as voice channel statuses.
    REQUEST_CHANNEL_INFO = 43


class CloseCode(enum.IntEnum):
    """Close codes Discord uses when it ends a gateway connection.

    See https://docs.discord.com/developers/topics/opcodes-and-status-codes#gateway-gateway-close-event-codes
    """

    UNKNOWN_ERROR = 4000
    UNKNOWN_OPCODE = 4001
    DECODE_ERROR = 4002
    NOT_AUTHENTICATED = 4003
    AUTHENTICATION_FAILED = 4004
    ALREADY_AUTHENTICATED = 4005
    INVALID_SEQ = 4007
    RATE_LIMITED = 4008
    SESSION_TIMED_OUT = 4009
    INVALID_SHARD = 4010
    SHARDING_REQUIRED = 4011
    INVALID_API_VERSION = 4012
    INVALID_INTENTS = 4013
    DISALLOWED_INTENTS = 4014


# Close codes where reconnecting can't help: the bot's setup has to change.
FATAL_CLOSE_CODES: dict[int, str] = {
    CloseCode.AUTHENTICATION_FAILED: "the token is invalid",
    CloseCode.INVALID_SHARD: "the shard sent when identifying is invalid",
    CloseCode.SHARDING_REQUIRED: "the bot is in too many servers and must shard",
    CloseCode.INVALID_API_VERSION: "the gateway API version is invalid",
    CloseCode.INVALID_INTENTS: "the intents are invalid",
    CloseCode.DISALLOWED_INTENTS: (
        "a privileged intent was requested that isn't enabled for the bot in "
        "the Developer Portal"
    ),
}

# Close codes after which the session is gone: reconnect with a new IDENTIFY
# rather than a RESUME.
NO_RESUME_CLOSE_CODES = frozenset({CloseCode.INVALID_SEQ, CloseCode.SESSION_TIMED_OUT})
