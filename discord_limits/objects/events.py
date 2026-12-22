"""Models for gateway event payloads that aren't ordinary API objects.

Most gateway events carry a normal object, such as a :class:`Message` for
``MESSAGE_CREATE``. The events here carry something else: just the IDs of a
deleted message, or a role together with the server it belongs to.
"""

from __future__ import annotations

from dataclasses import field
from typing import Any

from .base import Model, Snowflake, model
from .guild import Role
from .user import User

__all__ = [
    "GuildBan",
    "GuildMemberRemove",
    "GuildRoleDelete",
    "GuildRoleEvent",
    "MessageDelete",
    "MessageDeleteBulk",
    "Ready",
    "UnavailableGuild",
]


@model
class UnavailableGuild(Model):
    """A server the bot is in but hasn't received the details of yet.

    ``READY`` lists every server like this, and a ``GUILD_CREATE`` follows
    for each one as it becomes available. ``GUILD_DELETE`` also sends one,
    when the bot leaves a server or the server has an outage.

    See https://discord.com/developers/docs/resources/guild#unavailable-guild-object

    Attributes
    ----------
    id : int
        The server's ID.
    unavailable : bool
        True during an outage. In ``GUILD_DELETE``, missing (False) means the
        bot was removed from the server.
    """

    id: Snowflake
    unavailable: bool = False


@model
class Ready(Model):
    """The ``READY`` event: the connection is set up and the session started.

    See https://discord.com/developers/docs/events/gateway-events#ready

    Attributes
    ----------
    v : int
        The API version.
    user : User
        The bot's own user.
    guilds : list of UnavailableGuild
        The servers the bot is in. Their details arrive in ``GUILD_CREATE``.
    session_id : str
        The session ID, used to resume.
    resume_gateway_url : str
        The URL to reconnect to when resuming.
    shard : list of int or None
        ``[shard_id, num_shards]`` if the connection is sharded.
    application : dict
        The application's ``id`` and ``flags``.
    """

    v: int = 10
    user: User
    guilds: list[UnavailableGuild] = field(default_factory=list)
    session_id: str
    resume_gateway_url: str = ""
    shard: list[int] | None = None
    application: dict[str, Any] = field(default_factory=dict)


@model
class MessageDelete(Model):
    """The ``MESSAGE_DELETE`` event.

    Only the IDs are sent. Keep your own cache of messages if you need to
    know what a deleted message said.

    Attributes
    ----------
    id : int
        The deleted message's ID.
    channel_id : int
        The channel it was in.
    guild_id : int or None
        The server it was in. None in DMs.
    """

    id: Snowflake
    channel_id: Snowflake
    guild_id: Snowflake | None = None


@model
class MessageDeleteBulk(Model):
    """The ``MESSAGE_DELETE_BULK`` event, sent when messages are bulk deleted.

    Attributes
    ----------
    ids : list of int
        The deleted messages' IDs.
    channel_id : int
        The channel they were in.
    guild_id : int or None
        The server they were in.
    """

    ids: list[Snowflake] = field(default_factory=list)
    channel_id: Snowflake
    guild_id: Snowflake | None = None


@model
class GuildMemberRemove(Model):
    """The ``GUILD_MEMBER_REMOVE`` event: someone left or was removed.

    Attributes
    ----------
    guild_id : int
        The server they left.
    user : User
        The user who left.
    """

    guild_id: Snowflake
    user: User


@model
class GuildBan(Model):
    """The ``GUILD_BAN_ADD`` and ``GUILD_BAN_REMOVE`` events.

    Attributes
    ----------
    guild_id : int
        The server.
    user : User
        The user who was banned or unbanned.
    """

    guild_id: Snowflake
    user: User


@model
class GuildRoleEvent(Model):
    """The ``GUILD_ROLE_CREATE`` and ``GUILD_ROLE_UPDATE`` events.

    Attributes
    ----------
    guild_id : int
        The server the role is in.
    role : Role
        The new or updated role.
    """

    guild_id: Snowflake
    role: Role


@model
class GuildRoleDelete(Model):
    """The ``GUILD_ROLE_DELETE`` event.

    Attributes
    ----------
    guild_id : int
        The server the role was in.
    role_id : int
        The deleted role's ID.
    """

    guild_id: Snowflake
    role_id: Snowflake
