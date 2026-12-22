"""The :class:`Guild` (server), :class:`Role` and :class:`Member` models."""

from __future__ import annotations

import datetime
from dataclasses import field
from typing import Any

from ..flags import Permissions
from ..permissions import base_permissions, channel_permissions
from .base import Model, Snowflake, model
from .channel import Channel
from .emoji import Emoji
from .user import CDN, User

__all__ = ["Guild", "Member", "Role"]


@model
class Role(Model):
    """A role in a server.

    See https://discord.com/developers/docs/topics/permissions#role-object

    Attributes
    ----------
    id : int
        The role's ID. The ``@everyone`` role has the same ID as the server.
    name : str
        The role's name.
    color : int
        The role colour as an integer, 0 for none. Discord now prefers
        :attr:`colors`, but still sends this.
    colors : dict or None
        ``primary_color``, ``secondary_color`` and ``tertiary_color``, for
        gradient and holographic role colours.
    hoist : bool
        Whether members with this role are listed separately.
    icon : str or None
        The role icon hash.
    unicode_emoji : str or None
        The role's Unicode emoji icon.
    position : int
        Position in the role list. Higher means more senior.
    permissions : Permissions
        The permissions the role grants (see :class:`~discord_limits.Permissions`).
    managed : bool
        Whether an integration (such as a bot) manages the role.
    mentionable : bool
        Whether anyone can mention the role.
    tags : dict or None
        Extra details, such as the bot a managed role belongs to. Kept as a
        raw dict because Discord sends some tags as ``null`` to mean "true".
    flags : int
        Role flags, as a bitset.
    """

    id: Snowflake
    name: str
    color: int = 0
    colors: dict[str, Any] | None = None
    hoist: bool = False
    icon: str | None = None
    unicode_emoji: str | None = None
    position: int = 0
    permissions: Permissions = Permissions(0)
    managed: bool = False
    mentionable: bool = False
    tags: dict[str, Any] | None = None
    flags: int = 0

    @property
    def mention(self) -> str:
        """A string that mentions this role in a message.

        Returns
        -------
        str
            For example ``"<@&668872691549470735>"``.
        """
        return f"<@&{self.id}>"

    @property
    def is_default(self) -> bool:
        """Whether this is the ``@everyone`` role.

        Returns
        -------
        bool
            True if the role is named ``@everyone`` and sits at position 0.
            :attr:`Guild.default_role` is more reliable when you have the
            guild, since it checks the ID.
        """
        return self.name == "@everyone" and self.position == 0


@model
class Member(Model):
    """A user's membership of a server.

    ``user`` is missing on the members attached to ``MESSAGE_CREATE`` and
    ``MESSAGE_UPDATE`` events, because the message's ``author`` already holds
    it.

    See https://discord.com/developers/docs/resources/guild#guild-member-object

    Attributes
    ----------
    user : User or None
        The user this membership belongs to.
    nick : str or None
        The member's server nickname.
    avatar : str or None
        The member's server-specific avatar hash.
    banner : str or None
        The member's server-specific banner hash.
    roles : list of int
        IDs of the member's roles. Doesn't include ``@everyone``.
    joined_at : datetime.datetime or None
        When the user joined the server. None for guest members of a voice
        channel.
    premium_since : datetime.datetime or None
        When the member started boosting the server.
    deaf : bool
        Whether the member is server-deafened in voice.
    mute : bool
        Whether the member is server-muted in voice.
    flags : int
        Member flags, as a bitset.
    pending : bool
        Whether the member still has to pass the server's membership
        screening.
    permissions : Permissions or None
        The member's total permissions in the channel. Only set on
        interactions.
    communication_disabled_until : datetime.datetime or None
        When the member's timeout ends, if they're timed out.
    avatar_decoration_data : dict or None
        The member's server-specific avatar decoration.
    guild_id : int or None
        The server's ID. Only set on gateway member events such as
        ``GUILD_MEMBER_ADD``.
    """

    user: User | None = None
    nick: str | None = None
    avatar: str | None = None
    banner: str | None = None
    roles: list[Snowflake] = field(default_factory=list)
    joined_at: datetime.datetime | None = None
    premium_since: datetime.datetime | None = None
    deaf: bool = False
    mute: bool = False
    flags: int = 0
    pending: bool = False
    permissions: Permissions | None = None
    communication_disabled_until: datetime.datetime | None = None
    avatar_decoration_data: dict[str, Any] | None = None
    guild_id: Snowflake | None = None

    @property
    def display_name(self) -> str:
        """The name Discord shows for this member in the server.

        Returns
        -------
        str
            The nickname if set, then the user's global display name, then
            their username. An empty string if :attr:`user` is missing and
            there's no nickname.
        """
        if self.nick:
            return self.nick
        return self.user.display_name if self.user else ""

    @property
    def mention(self) -> str:
        """A string that mentions this member in a message.

        Returns
        -------
        str
            The same as :attr:`User.mention`, or an empty string if
            :attr:`user` is missing.
        """
        return self.user.mention if self.user else ""

    @property
    def is_timed_out(self) -> bool:
        """Whether the member is currently timed out.

        Returns
        -------
        bool
            True if :attr:`communication_disabled_until` is in the future.
        """
        until = self.communication_disabled_until
        return until is not None and until > datetime.datetime.now(
            datetime.timezone.utc
        )


@model
class Guild(Model):
    """A Discord server.

    Many endpoints return a partial guild. For example
    ``GET /users/@me/guilds`` gives only ``id``, ``name``, ``icon``,
    ``owner``, ``permissions`` and ``features``, so nearly every field has a
    default.

    See https://discord.com/developers/docs/resources/guild#guild-object

    Attributes
    ----------
    id : int
        The server's ID.
    name : str
        The server's name.
    icon : str or None
        The icon hash. Use :attr:`icon_url` for a usable URL.
    splash : str or None
        The invite background image hash.
    discovery_splash : str or None
        The Server Discovery background image hash.
    owner : bool or None
        Whether the current user owns the server. Only set by
        ``GET /users/@me/guilds``.
    owner_id : int or None
        The owner's user ID.
    permissions : Permissions or None
        The current user's permissions in the server. Only set by
        ``GET /users/@me/guilds``.
    afk_channel_id : int or None
        The voice channel inactive members get moved to.
    afk_timeout : int
        Seconds of inactivity before members get moved to the AFK channel.
    widget_enabled : bool
        Whether the server widget is turned on.
    widget_channel_id : int or None
        The channel the widget's invite points to.
    verification_level : int
        How strict joining is, from 0 (none) to 4 (very high).
    default_message_notifications : int
        0 for all messages, 1 for only mentions.
    explicit_content_filter : int
        Which members' media gets scanned, from 0 (nobody) to 2 (everyone).
    roles : list of Role
        The server's roles, including ``@everyone``.
    emojis : list of Emoji
        The server's custom emojis.
    features : list of str
        Enabled feature flags, such as ``"COMMUNITY"``.
    mfa_level : int
        1 if moderators need two-factor authentication, otherwise 0.
    application_id : int or None
        The application that created the server, if a bot did.
    system_channel_id : int or None
        Where welcome and boost messages are posted.
    system_channel_flags : int
        Which system messages are turned off, as a bitset.
    rules_channel_id : int or None
        The rules channel of a Community server.
    max_presences : int or None
        Maximum online members. None except for the very largest servers.
    max_members : int or None
        Maximum members.
    vanity_url_code : str or None
        The custom invite code, e.g. ``"googly"`` for discord.gg/googly.
    description : str or None
        The server description.
    banner : str or None
        The banner image hash.
    premium_tier : int
        Boost level, from 0 to 3.
    premium_subscription_count : int or None
        Number of boosts.
    preferred_locale : str
        The server's language, used for Discovery and messages from Discord.
    public_updates_channel_id : int or None
        Where Discord sends notices to Community server moderators.
    max_video_channel_users : int or None
        Maximum users in a video call.
    approximate_member_count : int or None
        Approximate members. Only set when requested with ``with_counts``.
    approximate_presence_count : int or None
        Approximate online members. Only set when requested with
        ``with_counts``.
    nsfw_level : int
        The server's age-restriction level.
    safety_alerts_channel_id : int or None
        Where Discord sends safety alerts.
    joined_at : datetime.datetime or None
        When the bot joined. Only set on the ``GUILD_CREATE`` gateway event.
    large : bool or None
        Whether the server counts as large. Only on ``GUILD_CREATE``.
    unavailable : bool
        True if the server is down for an outage. Only on ``GUILD_CREATE``
        and ``GUILD_DELETE``.
    member_count : int or None
        Total members. Only on ``GUILD_CREATE``.
    members : list of Member
        Some of the members. Only on ``GUILD_CREATE``.
    channels : list of Channel
        Every channel. Only on ``GUILD_CREATE``.
    threads : list of Channel
        Every active thread the bot can see. Only on ``GUILD_CREATE``.
    """

    id: Snowflake
    name: str = ""
    icon: str | None = None
    splash: str | None = None
    discovery_splash: str | None = None
    owner: bool | None = None
    owner_id: Snowflake | None = None
    permissions: Permissions | None = None
    afk_channel_id: Snowflake | None = None
    afk_timeout: int = 0
    widget_enabled: bool = False
    widget_channel_id: Snowflake | None = None
    verification_level: int = 0
    default_message_notifications: int = 0
    explicit_content_filter: int = 0
    roles: list[Role] = field(default_factory=list)
    emojis: list[Emoji] = field(default_factory=list)
    features: list[str] = field(default_factory=list)
    mfa_level: int = 0
    application_id: Snowflake | None = None
    system_channel_id: Snowflake | None = None
    system_channel_flags: int = 0
    rules_channel_id: Snowflake | None = None
    max_presences: int | None = None
    max_members: int | None = None
    vanity_url_code: str | None = None
    description: str | None = None
    banner: str | None = None
    premium_tier: int = 0
    premium_subscription_count: int | None = None
    preferred_locale: str = "en-US"
    public_updates_channel_id: Snowflake | None = None
    max_video_channel_users: int | None = None
    approximate_member_count: int | None = None
    approximate_presence_count: int | None = None
    nsfw_level: int = 0
    safety_alerts_channel_id: Snowflake | None = None

    # Extra fields only sent in the gateway's GUILD_CREATE event.
    joined_at: datetime.datetime | None = None
    large: bool | None = None
    unavailable: bool = False
    member_count: int | None = None
    members: list[Member] = field(default_factory=list)
    channels: list[Channel] = field(default_factory=list)
    threads: list[Channel] = field(default_factory=list)

    @property
    def icon_url(self) -> str | None:
        """The URL of the server's icon.

        Returns
        -------
        str or None
            A ``.gif`` URL for animated icons, ``.png`` otherwise, or None if
            the server has no icon.
        """
        if not self.icon:
            return None
        ext = "gif" if self.icon.startswith("a_") else "png"
        return f"{CDN}/icons/{self.id}/{self.icon}.{ext}"

    def get_role(self, role_id: int) -> Role | None:
        """Find one of the server's roles by ID.

        Parameters
        ----------
        role_id : int
            The ID of the role to find.

        Returns
        -------
        Role or None
            The role, or None if it isn't in :attr:`roles`.
        """
        return next((r for r in self.roles if r.id == role_id), None)

    @property
    def default_role(self) -> Role | None:
        """The ``@everyone`` role.

        Returns
        -------
        Role or None
            The role sharing the server's ID, or None if :attr:`roles` wasn't
            included in the payload.
        """
        return self.get_role(self.id)

    def permissions_for(
        self,
        member: Member,
        channel: Channel | None = None,
        *,
        parent: Channel | None = None,
        user_id: int | None = None,
    ) -> Permissions:
        """Work out what a member can do in this server, or in one channel.

        A shortcut for :func:`discord_limits.permissions.base_permissions`
        and :func:`discord_limits.permissions.channel_permissions`. This
        guild must include its :attr:`roles`.

        Parameters
        ----------
        member : Member
            The member.
        channel : Channel, optional
            A channel in this server. Leave out for server-wide permissions.
        parent : Channel, optional
            The parent channel, required when ``channel`` is a thread.
        user_id : int, optional
            The member's user ID, needed only when ``member.user`` is
            missing (as on members attached to message events).

        Returns
        -------
        Permissions
            The member's permissions.

        Examples
        --------
        >>> me = await client.user.get_current_user_guild_member(guild.id)
        >>> Permissions.MANAGE_ROLES in guild.permissions_for(me)
        True
        """
        if channel is None:
            return base_permissions(self, member, user_id=user_id)
        return channel_permissions(
            self, member, channel, parent=parent, user_id=user_id
        )
