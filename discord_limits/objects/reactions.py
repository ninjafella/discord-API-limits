"""Models for the reaction gateway events."""

from __future__ import annotations

from dataclasses import field

from .base import Model, Snowflake, model
from .emoji import Emoji
from .guild import Member

__all__ = ["MessageReactionAdd", "MessageReactionRemove"]


@model
class MessageReactionAdd(Model):
    """The ``MESSAGE_REACTION_ADD`` gateway event: someone added a reaction.

    Needs the ``GUILD_MESSAGE_REACTIONS`` (or ``DIRECT_MESSAGE_REACTIONS``)
    intent.

    Attributes
    ----------
    user_id : int
        Who reacted.
    channel_id : int
        The channel the message is in.
    message_id : int
        The message reacted to.
    emoji : Emoji
        The emoji used. Only ``id``, ``name`` and ``animated`` are set.
    guild_id : int or None
        The server, if the message is in one.
    member : Member or None
        The reacting member, if in a server.
    message_author_id : int or None
        Who sent the message reacted to.
    burst : bool
        True for a super reaction.
    burst_colors : list of str
        Hex colours for the super reaction animation.
    type : int
        0 for a normal reaction, 1 for a super reaction.
    """

    user_id: Snowflake
    channel_id: Snowflake
    message_id: Snowflake
    emoji: Emoji
    guild_id: Snowflake | None = None
    member: Member | None = None
    message_author_id: Snowflake | None = None
    burst: bool = False
    burst_colors: list[str] = field(default_factory=list)
    type: int = 0


@model
class MessageReactionRemove(Model):
    """The ``MESSAGE_REACTION_REMOVE`` gateway event: someone removed a reaction.

    Attributes
    ----------
    user_id : int
        Who removed their reaction.
    channel_id : int
        The channel the message is in.
    message_id : int
        The message the reaction was on.
    emoji : Emoji
        The emoji removed. Only ``id``, ``name`` and ``animated`` are set.
    guild_id : int or None
        The server, if the message is in one.
    burst : bool
        True if it was a super reaction.
    type : int
        0 for a normal reaction, 1 for a super reaction.
    """

    user_id: Snowflake
    channel_id: Snowflake
    message_id: Snowflake
    emoji: Emoji
    guild_id: Snowflake | None = None
    burst: bool = False
    type: int = 0
