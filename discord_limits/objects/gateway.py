"""Models describing how to connect to the gateway."""

from __future__ import annotations

from .base import Model, model

__all__ = ["GatewayBot", "SessionStartLimit"]


@model
class SessionStartLimit(Model):
    """How many more gateway sessions the bot may start today.

    See https://discord.com/developers/docs/events/gateway#session-start-limit-object

    Attributes
    ----------
    total : int
        Sessions allowed per day.
    remaining : int
        Sessions left before the limit resets.
    reset_after : int
        Milliseconds until the limit resets.
    max_concurrency : int
        How many shards may identify every 5 seconds.
    """

    total: int
    remaining: int
    reset_after: int
    max_concurrency: int = 1


@model
class GatewayBot(Model):
    """The gateway URL, plus the bot's recommended shard count and limits.

    See https://discord.com/developers/docs/events/gateway#get-gateway-bot

    Attributes
    ----------
    url : str
        The WebSocket URL to connect to, such as
        ``"wss://gateway.discord.gg"``.
    shards : int
        The number of shards Discord recommends.
    session_start_limit : SessionStartLimit
        How many more sessions may be started today.
    """

    url: str
    shards: int = 1
    session_start_limit: SessionStartLimit
