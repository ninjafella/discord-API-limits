"""Smaller server resources: bans, previews, widgets, templates and more."""

from __future__ import annotations

import datetime
from dataclasses import field
from typing import Any

from .base import Model, Snowflake, model
from .emoji import Emoji
from .sticker import Sticker
from .user import User

__all__ = [
    "Ban",
    "BulkBan",
    "GuildPreview",
    "GuildTemplate",
    "GuildWidget",
    "GuildWidgetSettings",
    "Integration",
    "VanityURL",
    "VoiceRegion",
    "WelcomeScreen",
    "WelcomeScreenChannel",
]


@model
class Ban(Model):
    """A ban in a server.

    See https://discord.com/developers/docs/resources/guild#ban-object

    Attributes
    ----------
    reason : str or None
        The reason given for the ban.
    user : User
        The banned user.
    """

    reason: str | None = None
    user: User


@model
class BulkBan(Model):
    """The result of banning several users at once.

    See https://discord.com/developers/docs/resources/guild#bulk-guild-ban

    Attributes
    ----------
    banned_users : list of int
        IDs of the users who were banned.
    failed_users : list of int
        IDs of the users who couldn't be banned, including users who were
        already banned.
    """

    banned_users: list[Snowflake] = field(default_factory=list)
    failed_users: list[Snowflake] = field(default_factory=list)


@model
class GuildPreview(Model):
    """Public information about a discoverable server.

    See https://discord.com/developers/docs/resources/guild#guild-preview-object

    Attributes
    ----------
    id : int
        The server's ID.
    name : str
        The server's name.
    icon, splash, discovery_splash : str or None
        Image hashes.
    emojis : list of Emoji
        The server's custom emojis.
    features : list of str
        The server's enabled features, such as ``"COMMUNITY"``.
    approximate_member_count : int
        Roughly how many members the server has.
    approximate_presence_count : int
        Roughly how many members are online.
    description : str or None
        The server's description.
    stickers : list of Sticker
        The server's custom stickers.
    """

    id: Snowflake
    name: str = ""
    icon: str | None = None
    splash: str | None = None
    discovery_splash: str | None = None
    emojis: list[Emoji] = field(default_factory=list)
    features: list[str] = field(default_factory=list)
    approximate_member_count: int = 0
    approximate_presence_count: int = 0
    description: str | None = None
    stickers: list[Sticker] = field(default_factory=list)


@model
class GuildWidgetSettings(Model):
    """Whether a server's widget is enabled, and which channel it invites to.

    See https://discord.com/developers/docs/resources/guild#guild-widget-settings-object

    Attributes
    ----------
    enabled : bool
        Whether the widget is enabled.
    channel_id : int or None
        The channel the widget's invite points at.
    """

    enabled: bool = False
    channel_id: Snowflake | None = None


@model
class GuildWidget(Model):
    """The public data shown in a server's widget.

    See https://discord.com/developers/docs/resources/guild#guild-widget-object

    Attributes
    ----------
    id : int
        The server's ID.
    name : str
        The server's name.
    instant_invite : str or None
        An invite URL, if the widget has an invite channel.
    channels : list of dict
        Voice and stage channels everyone can join (id, name, position).
    members : list of dict
        Up to 100 online members. IDs and names are anonymised.
    presence_count : int
        How many members are online.
    """

    id: Snowflake
    name: str = ""
    instant_invite: str | None = None
    channels: list[dict[str, Any]] = field(default_factory=list)
    members: list[dict[str, Any]] = field(default_factory=list)
    presence_count: int = 0


@model
class WelcomeScreenChannel(Model):
    """A channel suggested on a server's welcome screen.

    See https://discord.com/developers/docs/resources/guild#welcome-screen-object-welcome-screen-channel-structure

    Attributes
    ----------
    channel_id : int
        The channel.
    description : str
        Why the channel is worth a look.
    emoji_id : int or None
        A custom emoji shown next to it.
    emoji_name : str or None
        The emoji's name, or the Unicode emoji itself.
    """

    channel_id: Snowflake
    description: str = ""
    emoji_id: Snowflake | None = None
    emoji_name: str | None = None


@model
class WelcomeScreen(Model):
    """The screen shown to new members of a Community server.

    See https://discord.com/developers/docs/resources/guild#welcome-screen-object

    Attributes
    ----------
    description : str or None
        The server description shown on the screen.
    welcome_channels : list of WelcomeScreenChannel
        Up to 5 suggested channels.
    """

    description: str | None = None
    welcome_channels: list[WelcomeScreenChannel] = field(default_factory=list)


@model
class GuildTemplate(Model):
    """A snapshot of a server's setup that new servers can be made from.

    See https://discord.com/developers/docs/resources/guild-template#guild-template-object

    Attributes
    ----------
    code : str
        The template's code, used in its link.
    name : str
        The template's name.
    description : str or None
        The template's description.
    usage_count : int
        How many servers have been made from it.
    creator_id : int
        Who made the template.
    creator : User or None
        The user who made the template.
    created_at, updated_at : datetime.datetime
        When the template was made and last synced.
    source_guild_id : int
        The server the template was made from.
    serialized_source_guild : dict
        The saved copy of the server's settings, roles and channels.
    is_dirty : bool or None
        Whether the server has changed since the template was last synced.
    """

    code: str
    name: str = ""
    description: str | None = None
    usage_count: int = 0
    creator_id: Snowflake
    creator: User | None = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    source_guild_id: Snowflake
    serialized_source_guild: dict[str, Any] = field(default_factory=dict)
    is_dirty: bool | None = None


@model
class Integration(Model):
    """A connection between a server and something else, such as a bot.

    See https://discord.com/developers/docs/resources/guild#integration-object

    Attributes
    ----------
    id : int
        The integration's ID.
    name : str
        The integration's name.
    type : str
        ``"twitch"``, ``"youtube"``, ``"discord"`` or
        ``"guild_subscription"``.
    enabled : bool
        Whether it's switched on.
    syncing : bool or None
        Whether it's syncing. Not sent for bots.
    role_id : int or None
        The role given to subscribers. Not sent for bots.
    enable_emoticons : bool or None
        Whether Twitch emoticons are synced.
    expire_behavior : int or None
        What happens when a subscription ends: 0 remove the role, 1 kick.
    expire_grace_period : int or None
        Days of grace before the expire behaviour applies.
    user : User or None
        The user the integration belongs to.
    account : dict
        The external account (``id`` and ``name``).
    synced_at : datetime.datetime or None
        When it last synced.
    subscriber_count : int or None
        How many subscribers it has.
    revoked : bool or None
        Whether it has been revoked.
    application : dict or None
        The bot or app, for Discord integrations.
    scopes : list of str
        The OAuth2 scopes the app was authorised with.
    """

    id: Snowflake
    name: str = ""
    type: str = ""
    enabled: bool = False
    syncing: bool | None = None
    role_id: Snowflake | None = None
    enable_emoticons: bool | None = None
    expire_behavior: int | None = None
    expire_grace_period: int | None = None
    user: User | None = None
    account: dict[str, Any] = field(default_factory=dict)
    synced_at: datetime.datetime | None = None
    subscriber_count: int | None = None
    revoked: bool | None = None
    application: dict[str, Any] | None = None
    scopes: list[str] = field(default_factory=list)


@model
class VanityURL(Model):
    """A server's custom invite link.

    See https://discord.com/developers/docs/resources/guild#get-guild-vanity-url

    Attributes
    ----------
    code : str or None
        The invite code, as in ``discord.gg/<code>``. None if the server has
        no vanity URL.
    uses : int
        How many times it has been used.
    """

    code: str | None = None
    uses: int = 0


@model
class VoiceRegion(Model):
    """A voice server region.

    See https://discord.com/developers/docs/resources/voice#voice-region-object

    Attributes
    ----------
    id : str
        The region's ID, such as ``"rotterdam"``. Used as a channel's
        ``rtc_region``.
    name : str
        The region's name.
    optimal : bool
        Whether it's the closest region to the current user's client.
    deprecated : bool
        Whether the region is being retired.
    custom : bool
        Whether it's a special region, for events and the like.
    """

    id: str
    name: str = ""
    optimal: bool = False
    deprecated: bool = False
    custom: bool = False
