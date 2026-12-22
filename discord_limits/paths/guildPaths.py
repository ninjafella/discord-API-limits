"""Endpoints under ``/guilds``: guilds, members, bans, roles, scheduled events
and templates.

Every method returns a typed model from :mod:`discord_limits.objects` (or
``None`` for endpoints that answer ``204 No Content``).
"""

import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional, TypeVar, Union

from discord_limits.errors import InvalidParams
from discord_limits.objects import (
    Ban,
    BulkBan,
    Channel,
    Guild,
    GuildPreview,
    GuildTemplate,
    GuildWidget,
    GuildWidgetSettings,
    Integration,
    Invite,
    Member,
    Role,
    ScheduledEvent,
    ScheduledEventUser,
    ThreadList,
    VanityURL,
    VoiceRegion,
    WelcomeScreen,
)

if TYPE_CHECKING:
    from discord_limits import DiscordClient

# Kept for backwards compatibility: older code may import this name. New
# signatures accept ``str`` or :class:`datetime.datetime` directly.
ISO8601_timestamp = TypeVar("ISO8601_timestamp", str, bytes)

# A timestamp the caller may give either pre-formatted or as a datetime.
_Timestamp = Union[str, datetime.datetime]


def _iso(value: _Timestamp) -> str:
    """Return ``value`` as an ISO 8601 string, the format Discord expects.

    Parameters
    ----------
    value : str or datetime.datetime
        A timestamp. Strings are assumed to already be ISO 8601 and are sent
        unchanged.

    Returns
    -------
    str
        The ISO 8601 timestamp.
    """
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    return value


class GuildPaths:
    """Endpoints for guilds and the resources that live inside them.

    Reached through ``client.guild``. Covers the guild itself, its channels
    list, members, bans, roles, pruning, invites, integrations, the widget,
    the welcome screen, voice states, scheduled events and templates.

    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    async def get_guild(self, guild_id: int, with_counts: bool = True) -> Guild:
        """Get a guild by ID.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get.
        with_counts : bool, optional
            When true, the guild's ``approximate_member_count`` and
            ``approximate_presence_count`` are filled in, by default True.
            (Discord's own default is false.)

        Returns
        -------
        Guild
            The guild.
        """
        path = f"/guilds/{guild_id}"
        params = {"with_counts": with_counts}
        return await self._client._request("GET", path, params=params, model=Guild)

    async def get_guild_preview(self, guild_id: int) -> GuildPreview:
        """Get a guild preview by ID.

        If the current user is not in the guild, the guild must be
        discoverable.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get.

        Returns
        -------
        GuildPreview
            The guild's public preview.
        """
        path = f"/guilds/{guild_id}/preview"
        return await self._client._request("GET", path, model=GuildPreview)

    async def edit_guild(
        self, guild_id: int, reason: Optional[str] = None, **options: Any
    ) -> Guild:
        """Edit a guild's settings. Requires ``MANAGE_GUILD``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to edit.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        **options : Any
            The guild fields to change. Accepted keys: ``name``,
            ``verification_level``, ``default_message_notifications``,
            ``explicit_content_filter``, ``afk_channel_id``, ``afk_timeout``
            (60, 300, 900, 1800 or 3600), ``icon``, ``owner_id``,
            ``splash``, ``discovery_splash``, ``banner``,
            ``system_channel_id``, ``system_channel_flags``,
            ``rules_channel_id``, ``public_updates_channel_id``,
            ``preferred_locale``, ``features``, ``description``,
            ``premium_progress_bar_enabled`` and
            ``safety_alerts_channel_id``. ``region`` is still accepted but
            is deprecated by Discord (set ``rtc_region`` on voice channels
            instead). Keys whose value is None are left out.

        Returns
        -------
        Guild
            The updated guild.
        """
        path = f"/guilds/{guild_id}"

        payload: Dict[str, Any] = {}

        valid_keys = (
            "name",
            "region",
            "verification_level",
            "default_message_notifications",
            "explicit_content_filter",
            "afk_channel_id",
            "afk_timeout",
            "owner_id",
            "system_channel_id",
            "system_channel_flags",
            "rules_channel_id",
            "public_updates_channel_id",
            "preferred_locale",
            "features",
            "description",
            "premium_progress_bar_enabled",
            "icon",
            "banner",
            "splash",
            "discovery_splash",
            "safety_alerts_channel_id",
        )
        payload.update(
            {k: v for k, v in options.items() if k in valid_keys and v is not None}
        )

        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Guild,
        )

    async def get_guild_channels(self, guild_id: int) -> List[Channel]:
        """Get a guild's channels.

        Threads are not included (see :meth:`get_active_threads`), nor are
        channels the current user cannot view.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get channels for.

        Returns
        -------
        list of Channel
            The guild's channels.
        """
        path = f"/guilds/{guild_id}/channels"
        return await self._client._request("GET", path, model=Channel, many=True)

    async def create_channel(
        self, guild_id: int, name: str, *, reason: Optional[str] = None, **options: Any
    ) -> Channel:
        """Create a channel in a guild. Requires ``MANAGE_CHANNELS``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to create a channel in.
        name : str
            The channel name (1-100 characters).
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        **options : Any
            Other channel settings. Accepted keys: ``type``, ``topic``
            (0-1024 characters), ``bitrate``, ``user_limit``,
            ``rate_limit_per_user`` (0-21600), ``position``,
            ``permission_overwrites``, ``parent_id``, ``nsfw``,
            ``rtc_region``, ``video_quality_mode``,
            ``default_auto_archive_duration``, ``default_reaction_emoji``,
            ``available_tags``, ``default_sort_order``,
            ``default_forum_layout``, ``default_thread_rate_limit_per_user``
            and ``flags``. Keys whose value is None are left out.

        Returns
        -------
        Channel
            The new channel.
        """
        path = f"/guilds/{guild_id}/channels"

        payload: Dict[str, Any] = {
            "name": name,
        }

        valid_keys = (
            "type",
            "topic",
            "bitrate",
            "user_limit",
            "rate_limit_per_user",
            "position",
            "permission_overwrites",
            "parent_id",
            "nsfw",
            "rtc_region",
            "video_quality_mode",
            "default_auto_archive_duration",
            "default_reaction_emoji",
            "available_tags",
            "default_sort_order",
            "default_forum_layout",
            "default_thread_rate_limit_per_user",
            "flags",
        )
        payload.update(
            {k: v for k, v in options.items() if k in valid_keys and v is not None}
        )

        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Channel,
        )

    async def edit_channel_position(
        self,
        guild_id: int,
        channel_id: int,
        position: int,
        sync_permissions: bool,
        parent_id: int,
        reason: Optional[str] = None,
    ) -> None:
        """Move a channel in the guild's channel list. Requires ``MANAGE_CHANNELS``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to edit the channel position in.
        channel_id : int
            The ID of the channel to move.
        position : int
            The new position of the channel.
        sync_permissions : bool
            Whether to sync the channel's permission overwrites with its new
            parent category.
        parent_id : int
            The ID of the new parent category for the channel.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/guilds/{guild_id}/channels"

        # Discord expects a JSON *array* of position changes, even for one
        # channel. A bare object is rejected.
        payload: List[Dict[str, Any]] = [
            {
                "id": channel_id,
                "position": position,
                "lock_permissions": sync_permissions,
                "parent_id": parent_id,
            }
        ]

        await self._client._request(
            "PATCH", path, json=payload, headers={"X-Audit-Log-Reason": reason}
        )

    async def get_active_threads(self, guild_id: int) -> ThreadList:
        """Get all active threads in a guild, public and private.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get active threads for.

        Returns
        -------
        ThreadList
            The active threads, plus a thread member object for each thread
            the current user has joined. ``has_more`` is always False here.
        """
        path = f"/guilds/{guild_id}/threads/active"
        return await self._client._request("GET", path, model=ThreadList)

    async def get_member(self, guild_id: int, member_id: int) -> Member:
        """Get a member in a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get a member from.
        member_id : int
            The user ID of the member to get.

        Returns
        -------
        Member
            The guild member.
        """
        path = f"/guilds/{guild_id}/members/{member_id}"
        return await self._client._request("GET", path, model=Member)

    async def get_members(
        self, guild_id: int, limit: int = 1, after: Optional[int] = None
    ) -> List[Member]:
        """Get a page of a guild's members, sorted by user ID.

        Needs the ``GUILD_MEMBERS`` privileged intent to be enabled for the
        application.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get members from.
        limit : int, optional
            Max number of members to return (1-1000), by default 1
        after : int, optional
            The highest user ID in the previous page, by default None

        Returns
        -------
        list of Member
            The guild members.

        Raises
        ------
        InvalidParams
            If the limit is not between 1 and 1000.
        """
        # Discord's documented range for this endpoint.
        if 1 > limit or limit > 1000:
            raise InvalidParams("limit must be between 1 and 1000")

        path = f"/guilds/{guild_id}/members"

        params: Dict[str, Any] = {
            "limit": limit,
        }
        if after is not None:
            params["after"] = after

        return await self._client._request(
            "GET", path, params=params, model=Member, many=True
        )

    async def search_guild_members(
        self, guild_id: int, query: str, limit: int = 1
    ) -> List[Member]:
        """Search a guild's members by username or nickname prefix.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to search for members in.
        query : str
            The text that usernames and nicknames must start with.
        limit : int, optional
            Max number of members to return (1-1000), by default 1

        Returns
        -------
        list of Member
            The matching guild members.

        Raises
        ------
        InvalidParams
            If the limit is not between 1 and 1000.
        """
        # Discord's documented range for this endpoint.
        if 1 > limit or limit > 1000:
            raise InvalidParams("limit must be between 1 and 1000")

        path = f"/guilds/{guild_id}/members/search"

        params: Dict[str, Any] = {
            "limit": limit,
            "query": query,
        }
        return await self._client._request(
            "GET", path, params=params, model=Member, many=True
        )

    async def add_guild_member(
        self,
        guild_id: int,
        user_id: int,
        access_token: str,
        nick: Optional[str] = None,
        roles: Optional[List[int]] = None,
        mute: bool = False,
        deaf: bool = False,
    ) -> Optional[Member]:
        """Add a user to a guild with an OAuth2 access token.

        The bot must be in the guild and have ``CREATE_INSTANT_INVITE``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to add a member to.
        user_id : int
            The ID of the user to add.
        access_token : str
            An OAuth2 access token for the user, granted with the
            ``guilds.join`` scope.
        nick : str, optional
            Value to set the user's nickname to (needs
            ``MANAGE_NICKNAMES``), by default None
        roles : List[int], optional
            Role IDs to give the member (needs ``MANAGE_ROLES``), by default None
        mute : bool, optional
            Whether the user is muted in voice channels, by default False
        deaf : bool, optional
            Whether the user is deafened in voice channels, by default False

        Returns
        -------
        Member or None
            The new member, or None if the user was already in the guild
            (Discord answers 204 No Content in that case).
        """
        path = f"/guilds/{guild_id}/members/{user_id}"

        payload: Dict[str, Any] = {
            "access_token": access_token,
            "mute": mute,
            "deaf": deaf,
        }

        if nick is not None:
            payload["nick"] = nick
        if roles is not None:
            payload["roles"] = roles

        # 201 carries a member; 204 has no body, which the client turns into None.
        return await self._client._request("PUT", path, json=payload, model=Member)

    async def modify_guild_member(
        self,
        user_id: int,
        guild_id: int,
        nick: Optional[str] = None,
        roles: Optional[List[int]] = None,
        mute: Optional[bool] = None,
        deafen: Optional[bool] = None,
        channel_id: Optional[int] = None,
        timeout: Optional[_Timestamp] = None,
        reason: Optional[str] = None,
        flags: Optional[int] = None,
    ) -> Member:
        """Modify a member in a guild.

        Only the arguments that are not None are sent.

        Parameters
        ----------
        user_id : int
            The ID of the user to modify.
        guild_id : int
            The ID of the guild to modify the member in.
        nick : str, optional
            Value to set the user's nickname to (needs ``MANAGE_NICKNAMES``), by default None
        roles : List[int], optional
            The member's complete list of role IDs (needs ``MANAGE_ROLES``), by default None
        mute : bool, optional
            Whether the user is muted in voice channels (needs
            ``MUTE_MEMBERS``). Fails if the user is not in a voice channel, by default None
        deafen : bool, optional
            Whether the user is deafened in voice channels (needs
            ``DEAFEN_MEMBERS``). Fails if the user is not in a voice channel, by default None
        channel_id : int, optional
            ID of the voice channel to move the user to (needs
            ``MOVE_MEMBERS``), by default None
        timeout : str or datetime.datetime, optional
            When the user's timeout will expire, at most 28 days ahead (needs
            ``MODERATE_MEMBERS``). Sent as ``communication_disabled_until``
            in ISO 8601, by default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        flags : int, optional
            Guild member flags to set, by default None

        Returns
        -------
        Member
            The updated member.
        """
        path = f"/guilds/{guild_id}/members/{user_id}"
        payload: Dict[str, Any] = {}
        if nick is not None:
            payload["nick"] = nick
        if roles is not None:
            payload["roles"] = roles
        if mute is not None:
            payload["mute"] = mute
        if deafen is not None:
            payload["deaf"] = deafen
        if channel_id is not None:
            payload["channel_id"] = channel_id
        if timeout is not None:
            payload["communication_disabled_until"] = _iso(timeout)
        if flags is not None:
            payload["flags"] = flags

        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Member,
        )

    async def modify_current_member(
        self, guild_id: int, nick: Optional[str], reason: Optional[str] = None
    ) -> Member:
        """Change the current user's nickname in a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to modify the member in.
        nick : str or None
            Value to set the nickname to (needs ``CHANGE_NICKNAME``). None
            removes the nickname.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        Member
            The current user's updated member object.
        """
        path = f"/guilds/{guild_id}/members/@me"
        payload: Dict[str, Any] = {"nick": nick}
        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Member,
        )

    async def add_role(
        self, guild_id: int, user_id: int, role_id: int, reason: Optional[str] = None
    ) -> None:
        """Add a role to a member in a guild. Requires ``MANAGE_ROLES``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild that the user is in.
        user_id : int
            The ID of the user to add a role to.
        role_id : int
            The ID of the role to add.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/guilds/{guild_id}/members/{user_id}/roles/{role_id}"
        await self._client._request("PUT", path, headers={"X-Audit-Log-Reason": reason})

    async def remove_role(
        self, guild_id: int, user_id: int, role_id: int, reason: Optional[str] = None
    ) -> None:
        """Remove a role from a member in a guild. Requires ``MANAGE_ROLES``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild that the user is in.
        user_id : int
            The ID of the user to remove a role from.
        role_id : int
            The ID of the role to remove.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/guilds/{guild_id}/members/{user_id}/roles/{role_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )

    async def kick(
        self, user_id: int, guild_id: int, reason: Optional[str] = None
    ) -> None:
        """Kick a member from a guild. Requires ``KICK_MEMBERS``.

        Parameters
        ----------
        user_id : int
            The ID of the user to kick.
        guild_id : int
            The ID of the guild to kick the member from.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/guilds/{guild_id}/members/{user_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )

    async def get_bans(
        self,
        guild_id: int,
        limit: int = 1000,
        before: Optional[int] = None,
        after: Optional[int] = None,
    ) -> List[Ban]:
        """Get a page of a guild's bans, sorted by user ID.

        Requires ``BAN_MEMBERS`` or ``VIEW_AUDIT_LOG``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get bans from.
        limit : int, optional
            The number of bans to return (1-1000), by default 1000
        before : int, optional
            Consider only users before this user ID, by default None
        after : int, optional
            Consider only users after this user ID, by default None. If
            ``before`` is also given, Discord ignores ``after``.

        Returns
        -------
        list of Ban
            The bans.

        Raises
        ------
        InvalidParams
            If the limit is not between 1 and 1000.
        """
        # Discord caps a page at 1000 bans.
        if 1 > limit or limit > 1000:
            raise InvalidParams("limit must be between 1 and 1000")

        path = f"/guilds/{guild_id}/bans"
        params: Dict[str, Any] = {
            "limit": limit,
        }
        if before is not None:
            params["before"] = before
        if after is not None:
            params["after"] = after

        return await self._client._request(
            "GET", path, params=params, model=Ban, many=True
        )

    async def get_ban(self, user_id: int, guild_id: int) -> Ban:
        """Get the ban for one user. Requires ``BAN_MEMBERS`` or ``VIEW_AUDIT_LOG``.

        Parameters
        ----------
        user_id : int
            The ID of the banned user.
        guild_id : int
            The ID of the guild to get the ban from.

        Returns
        -------
        Ban
            The ban. Discord answers 404 if the user is not banned.
        """
        path = f"/guilds/{guild_id}/bans/{user_id}"
        return await self._client._request("GET", path, model=Ban)

    async def ban(
        self,
        user_id: int,
        guild_id: int,
        delete_message_days: int = 0,
        reason: Optional[str] = None,
        delete_message_seconds: Optional[int] = None,
    ) -> None:
        """Ban a user from a guild. Requires ``BAN_MEMBERS``.

        Parameters
        ----------
        user_id : int
            The ID of the user to ban.
        guild_id : int
            The ID of the guild to ban the user from.
        delete_message_days : int, optional
            Number of days of the user's messages to delete (0-7), by default 0.
            Deprecated by Discord in favour of ``delete_message_seconds``; it
            is converted to seconds before sending.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        delete_message_seconds : int, optional
            Number of seconds of the user's messages to delete (0-604800,
            i.e. up to 7 days). Takes precedence over
            ``delete_message_days`` when provided.

        Raises
        ------
        InvalidParams
            If the message deletion window is out of range.
        """
        if delete_message_seconds is None:
            if 0 > delete_message_days or delete_message_days > 7:
                raise InvalidParams("delete_message_days must be between 0 and 7")
            # Only send the non-deprecated field.
            delete_message_seconds = delete_message_days * 86400
        if 0 > delete_message_seconds or delete_message_seconds > 604800:
            raise InvalidParams("delete_message_seconds must be between 0 and 604800")

        path = f"/guilds/{guild_id}/bans/{user_id}"

        payload: Dict[str, Any] = {
            "delete_message_seconds": delete_message_seconds,
        }

        await self._client._request(
            "PUT", path, json=payload, headers={"X-Audit-Log-Reason": reason}
        )

    async def bulk_ban(
        self,
        guild_id: int,
        user_ids: List[int],
        delete_message_seconds: Optional[int] = None,
        reason: Optional[str] = None,
    ) -> BulkBan:
        """Ban up to 200 users from a guild in one request.

        Requires ``BAN_MEMBERS`` and ``MANAGE_GUILD``. If none of the users
        could be banned, Discord answers with an error instead.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to ban the users from.
        user_ids : List[int]
            The IDs of the users to ban (1-200).
        delete_message_seconds : int, optional
            Number of seconds of the users' messages to delete (0-604800),
            by default None (Discord's default is 0).
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        BulkBan
            Which users were banned and which could not be.

        Raises
        ------
        InvalidParams
            If there are no users or more than 200, or the message deletion
            window is out of range.
        """
        # Discord accepts at most 200 users per bulk ban.
        if not user_ids or len(user_ids) > 200:
            raise InvalidParams("user_ids must contain between 1 and 200 IDs")

        path = f"/guilds/{guild_id}/bulk-ban"
        payload: Dict[str, Any] = {"user_ids": list(user_ids)}
        if delete_message_seconds is not None:
            if 0 > delete_message_seconds or delete_message_seconds > 604800:
                raise InvalidParams(
                    "delete_message_seconds must be between 0 and 604800"
                )
            payload["delete_message_seconds"] = delete_message_seconds

        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=BulkBan,
        )

    async def unban(
        self, user_id: int, guild_id: int, *, reason: Optional[str] = None
    ) -> None:
        """Remove a user's ban from a guild. Requires ``BAN_MEMBERS``.

        Parameters
        ----------
        user_id : int
            The ID of the user to unban.
        guild_id : int
            The ID of the guild to unban the user from.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/guilds/{guild_id}/bans/{user_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )

    async def get_roles(self, guild_id: int) -> List[Role]:
        """Get all roles in a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get roles from.

        Returns
        -------
        list of Role
            The guild's roles.
        """
        path = f"/guilds/{guild_id}/roles"
        return await self._client._request("GET", path, model=Role, many=True)

    async def get_role(self, guild_id: int, role_id: int) -> Role:
        """Get one role in a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the role is in.
        role_id : int
            The ID of the role to get.

        Returns
        -------
        Role
            The role.
        """
        path = f"/guilds/{guild_id}/roles/{role_id}"
        return await self._client._request("GET", path, model=Role)

    async def create_role(
        self,
        guild_id: int,
        name: Optional[str] = None,
        permissions: Optional[str] = None,
        colour: Optional[int] = None,
        hoist: Optional[bool] = None,
        unicode_emoji: Optional[str] = None,
        mentionable: Optional[bool] = None,
        reason: Optional[str] = None,
        icon: Optional[str] = None,
        colors: Optional[Dict[str, Any]] = None,
    ) -> Role:
        """Create a role in a guild. Requires ``MANAGE_ROLES``.

        Every argument is optional; Discord fills in defaults (a role named
        "new role" with the ``@everyone`` permissions).

        Parameters
        ----------
        guild_id : int
            The ID of the guild to create a role in.
        name : str, optional
            Name of the role (max 100 characters), by default None
        permissions : str, optional
            Bitwise value of the enabled permissions, as a string, by default None
        colour : int, optional
            RGB colour value, sent as ``color``, by default None. Deprecated
            by Discord in favour of ``colors``.
        hoist : bool, optional
            Whether the role should be displayed separately in the sidebar, by default None
        unicode_emoji : str, optional
            The role's unicode emoji (needs the ``ROLE_ICONS`` guild
            feature), by default None
        mentionable : bool, optional
            Whether the role should be mentionable, by default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        icon : str, optional
            The role's icon as image data (needs the ``ROLE_ICONS`` guild
            feature), by default None
        colors : dict, optional
            A role colors object (``primary_color``, ``secondary_color``,
            ``tertiary_color``), by default None

        Returns
        -------
        Role
            The new role.
        """
        path = f"/guilds/{guild_id}/roles"
        payload: Dict[str, Any] = {}
        if name is not None:
            payload["name"] = name
        if permissions is not None:
            payload["permissions"] = permissions
        if colour is not None:
            payload["color"] = colour
        if colors is not None:
            payload["colors"] = colors
        if hoist is not None:
            payload["hoist"] = hoist
        if unicode_emoji is not None:
            payload["unicode_emoji"] = unicode_emoji
        if mentionable is not None:
            payload["mentionable"] = mentionable
        if icon is not None:
            payload["icon"] = icon
        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Role,
        )

    async def move_role_position(
        self, guild_id: int, role_id: int, position: int, reason: Optional[str] = None
    ) -> List[Role]:
        """Move a role to a new position in a guild. Requires ``MANAGE_ROLES``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to move a role in.
        role_id : int
            The ID of the role to move.
        position : int
            The new position of the role.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        list of Role
            All of the guild's roles, after the move.
        """
        path = f"/guilds/{guild_id}/roles"
        # Discord expects a JSON *array* of position changes, even for one role.
        payload: List[Dict[str, Any]] = [{"id": role_id, "position": position}]
        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Role,
            many=True,
        )

    async def edit_role(
        self, guild_id: int, role_id: int, reason: Optional[str] = None, **fields: Any
    ) -> Role:
        """Edit a role in a guild. Requires ``MANAGE_ROLES``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to edit a role in.
        role_id : int
            The ID of the role to edit.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        **fields : Any
            The role fields to change. Accepted keys: ``name``,
            ``permissions``, ``colors``, ``hoist``, ``unicode_emoji``,
            ``mentionable`` and ``icon``. ``color`` is still accepted but
            is deprecated by Discord in favour of ``colors``. A value of
            None is sent and clears that field.

        Returns
        -------
        Role
            The updated role.
        """
        path = f"/guilds/{guild_id}/roles/{role_id}"
        valid_keys = (
            "name",
            "permissions",
            "color",
            "colors",
            "hoist",
            "unicode_emoji",
            "mentionable",
            "icon",
        )
        payload = {k: v for k, v in fields.items() if k in valid_keys}
        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Role,
        )

    async def delete_role(
        self, guild_id: int, role_id: int, reason: Optional[str] = None
    ) -> None:
        """Delete a role from a guild. Requires ``MANAGE_ROLES``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to delete a role from.
        role_id : int
            The ID of the role to delete.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/guilds/{guild_id}/roles/{role_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )

    async def estimate_pruned_members(
        self, guild_id: int, days: int = 7, roles: Optional[List[int]] = None
    ) -> Optional[int]:
        """Count the members a prune would remove, without removing them.

        Requires ``MANAGE_GUILD`` and ``KICK_MEMBERS``. By default only
        members without roles are counted.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get the prune estimate for.
        days : int, optional
            Number of days of inactivity to count (1-30), by default 7
        roles : List[int], optional
            Also count members who have any of these roles, by default None

        Returns
        -------
        int or None
            How many members would be pruned.

        Raises
        ------
        InvalidParams
            If the days parameter is not between 1 and 30.
        """
        # Discord's documented range for prune.
        if 1 > days or days > 30:
            raise InvalidParams("days must be between 1 and 30")

        path = f"/guilds/{guild_id}/prune"

        params: Dict[str, Any] = {
            "days": days,
        }
        if roles:
            # GET prune count takes a comma-delimited list of snowflakes.
            params["include_roles"] = ",".join(str(role) for role in roles)

        # Discord wraps the count: {"pruned": int}.
        data = await self._client._request("GET", path, params=params)
        return data["pruned"]

    async def prune_members(
        self,
        guild_id: int,
        days: int = 7,
        compute_prune_count: bool = False,
        roles: Optional[List[int]] = None,
        reason: Optional[str] = None,
    ) -> Optional[int]:
        """Remove inactive members from a guild.

        Requires ``MANAGE_GUILD`` and ``KICK_MEMBERS``. By default only
        members without roles are pruned.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to prune members from.
        days : int, optional
            Number of days of inactivity to prune (1-30), by default 7
        compute_prune_count : bool, optional
            Whether Discord should count the pruned members, by default
            False. Discord recommends False for large guilds, where counting
            is slow. (Discord's own default is True.)
        roles : List[int], optional
            Also prune members who have any of these roles, by default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        int or None
            How many members were pruned, or None when
            ``compute_prune_count`` is False.

        Raises
        ------
        InvalidParams
            If the days parameter is not between 1 and 30.
        """
        # Discord's documented range for prune.
        if 1 > days or days > 30:
            raise InvalidParams("days must be between 1 and 30")

        path = f"/guilds/{guild_id}/prune"

        payload: Dict[str, Any] = {
            "days": days,
            "compute_prune_count": compute_prune_count,
        }
        if roles:
            # Begin Guild Prune (POST) takes an array of snowflakes.
            payload["include_roles"] = list(roles)

        # Discord wraps the count: {"pruned": int | null}.
        data = await self._client._request(
            "POST", path, json=payload, headers={"X-Audit-Log-Reason": reason}
        )
        return data["pruned"]

    async def get_voice_regions(self, guild_id: int) -> List[VoiceRegion]:
        """Get the voice regions available to a guild.

        Unlike the global list, this includes VIP regions when the guild has
        the ``VIP_REGIONS`` feature.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get voice regions for.

        Returns
        -------
        list of VoiceRegion
            The voice regions.
        """
        path = f"/guilds/{guild_id}/regions"
        return await self._client._request("GET", path, model=VoiceRegion, many=True)

    async def get_guild_invites(self, guild_id: int) -> List[Invite]:
        """Get a guild's invites. Requires ``MANAGE_GUILD`` or ``VIEW_AUDIT_LOG``.

        Invite metadata (uses, max age, ...) is only included with
        ``MANAGE_GUILD``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get invites for.

        Returns
        -------
        list of Invite
            The guild's invites.
        """
        path = f"/guilds/{guild_id}/invites"
        return await self._client._request("GET", path, model=Invite, many=True)

    async def get_guild_integrations(self, guild_id: int) -> List[Integration]:
        """Get a guild's integrations. Requires ``MANAGE_GUILD``.

        Discord returns at most 50 integrations.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get integrations for.

        Returns
        -------
        list of Integration
            The guild's integrations.
        """
        path = f"/guilds/{guild_id}/integrations"
        return await self._client._request("GET", path, model=Integration, many=True)

    async def delete_guild_integration(
        self, guild_id: int, integration_id: int, *, reason: Optional[str] = None
    ) -> None:
        """Delete an integration from a guild. Requires ``MANAGE_GUILD``.

        Any webhooks the integration created and, for a bot, the bot itself
        are removed too.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to delete an integration from.
        integration_id : int
            The ID of the integration to delete.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/guilds/{guild_id}/integrations/{integration_id}"

        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )

    async def get_guild_widget_settings(self, guild_id: int) -> GuildWidgetSettings:
        """Get a guild's widget settings. Requires ``MANAGE_GUILD``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get widget settings for.

        Returns
        -------
        GuildWidgetSettings
            Whether the widget is enabled and its invite channel.
        """
        path = f"/guilds/{guild_id}/widget"
        return await self._client._request("GET", path, model=GuildWidgetSettings)

    async def edit_widget(
        self,
        guild_id: int,
        enabled: bool,
        channel_id: Optional[int],
        reason: Optional[str] = None,
    ) -> GuildWidgetSettings:
        """Edit a guild's widget settings. Requires ``MANAGE_GUILD``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to edit widget settings for.
        enabled : bool
            Whether the widget is enabled.
        channel_id : int or None
            The ID of the channel the widget's invite points to, or None for
            no invite.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        GuildWidgetSettings
            The updated widget settings.
        """
        path = f"/guilds/{guild_id}/widget"
        payload: Dict[str, Any] = {
            "enabled": enabled,
            "channel_id": channel_id,
        }
        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=GuildWidgetSettings,
        )

    async def get_guild_widget(self, guild_id: int) -> GuildWidget:
        """Get a guild's public widget (``widget.json``).

        The widget must be enabled.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get the widget for.

        Returns
        -------
        GuildWidget
            The widget, with its online members and voice channels.
        """
        path = f"/guilds/{guild_id}/widget.json"
        return await self._client._request("GET", path, model=GuildWidget)

    async def get_vanity_code(self, guild_id: int) -> VanityURL:
        """Get a guild's vanity invite. Requires ``MANAGE_GUILD``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get the vanity URL for.

        Returns
        -------
        VanityURL
            The vanity code (None if the guild has none) and how many times
            it has been used.
        """
        path = f"/guilds/{guild_id}/vanity-url"
        return await self._client._request("GET", path, model=VanityURL)

    async def get_guild_welcome_screen(self, guild_id: int) -> WelcomeScreen:
        """Get a guild's welcome screen.

        ``MANAGE_GUILD`` is needed if the welcome screen is not enabled.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get the welcome screen for.

        Returns
        -------
        WelcomeScreen
            The welcome screen.
        """
        path = f"/guilds/{guild_id}/welcome-screen"
        return await self._client._request("GET", path, model=WelcomeScreen)

    async def edit_guild_welcome_screen(
        self,
        guild_id: int,
        enabled: Optional[bool] = None,
        welcome_channels: Optional[List[Any]] = None,
        description: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> WelcomeScreen:
        """Edit a guild's welcome screen. Requires ``MANAGE_GUILD``.

        Only the arguments that are not None are sent, so the others keep
        their current values.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to edit the welcome screen for.
        enabled : bool, optional
            Whether the welcome screen is enabled, by default None
        welcome_channels : List[Any], optional
            Welcome screen channel objects (``channel_id``, ``description``,
            ``emoji_id``, ``emoji_name``) shown on the screen, by default None
        description : str, optional
            The server description to show in the welcome screen, by default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        WelcomeScreen
            The updated welcome screen.
        """
        path = f"/guilds/{guild_id}/welcome-screen"

        # Every field is nullable on Discord's side, so sending None would
        # clear it. Leave unset fields out instead.
        payload: Dict[str, Any] = {}
        if enabled is not None:
            payload["enabled"] = enabled
        if welcome_channels is not None:
            payload["welcome_channels"] = welcome_channels
        if description is not None:
            payload["description"] = description

        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=WelcomeScreen,
        )

    async def edit_voice_state(
        self,
        guild_id: int,
        channel_id: int,
        suppress: Optional[bool] = None,
        request_to_speak_timestamp: Optional[_Timestamp] = None,
    ) -> None:
        """Edit the current user's voice state in a stage channel.

        The current user must already have joined ``channel_id``, and it
        must be a stage channel.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to edit the voice state in.
        channel_id : int
            The ID of the stage channel the current user is in.
        suppress : bool, optional
            Toggles the user's suppress state. Unsuppressing yourself needs
            ``MUTE_MEMBERS``, by default None
        request_to_speak_timestamp : str or datetime.datetime, optional
            Sets the user's request to speak (needs ``REQUEST_TO_SPEAK``).
            Any present or future time; sent as ISO 8601, by default None
        """
        path = f"/guilds/{guild_id}/voice-states/@me"
        payload: Dict[str, Any] = {
            "channel_id": channel_id,
        }
        if suppress is not None:
            payload["suppress"] = suppress
        if request_to_speak_timestamp is not None:
            payload["request_to_speak_timestamp"] = _iso(request_to_speak_timestamp)
        await self._client._request("PATCH", path, json=payload)

    async def edit_users_voice_state(
        self,
        guild_id: int,
        user_id: int,
        channel_id: int,
        suppress: Optional[bool] = None,
    ) -> None:
        """Edit another user's voice state in a stage channel.

        Requires ``MUTE_MEMBERS``. The user must already have joined
        ``channel_id``, and it must be a stage channel.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to edit the voice state in.
        user_id : int
            The ID of the user to edit the voice state for.
        channel_id : int
            The ID of the stage channel the user is in.
        suppress : bool, optional
            Toggles the user's suppress state, by default None
        """
        path = f"/guilds/{guild_id}/voice-states/{user_id}"
        payload: Dict[str, Any] = {
            "channel_id": channel_id,
        }
        if suppress is not None:
            payload["suppress"] = suppress
        await self._client._request("PATCH", path, json=payload)

    # ------------------------------------------------------------------
    # Guild scheduled events
    # ------------------------------------------------------------------

    async def get_scheduled_events(
        self, guild_id: int, with_user_count: bool
    ) -> List[ScheduledEvent]:
        """Get a guild's scheduled events.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get the scheduled events for.
        with_user_count : bool
            Whether to include the number of users subscribed to each event.

        Returns
        -------
        list of ScheduledEvent
            The guild's scheduled events.
        """
        path = f"/guilds/{guild_id}/scheduled-events"
        params = {"with_user_count": with_user_count}
        return await self._client._request(
            "GET", path, params=params, model=ScheduledEvent, many=True
        )

    async def create_guild_scheduled_event(
        self, guild_id: int, reason: Optional[str] = None, **payload: Any
    ) -> ScheduledEvent:
        """Create a scheduled event in a guild.

        A guild can have at most 100 scheduled or active events.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to create the scheduled event in.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        **payload : Any
            The event's fields. Accepted keys: ``name`` (1-100 characters,
            required), ``privacy_level`` (required, 2), ``entity_type``
            (required; 1 stage, 2 voice, 3 external),
            ``scheduled_start_time`` (ISO 8601, required), ``channel_id``
            (required for stage and voice events), ``entity_metadata``
            (``{"location": ...}``, required for external events),
            ``scheduled_end_time`` (required for external events),
            ``description`` (1-1000 characters), ``image`` and
            ``recurrence_rule``.

        Returns
        -------
        ScheduledEvent
            The new scheduled event.
        """
        path = f"/guilds/{guild_id}/scheduled-events"
        valid_keys = (
            "channel_id",
            "entity_metadata",
            "name",
            "privacy_level",
            "scheduled_start_time",
            "scheduled_end_time",
            "description",
            "entity_type",
            "image",
            "recurrence_rule",
        )
        payload = {k: v for k, v in payload.items() if k in valid_keys}

        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=ScheduledEvent,
        )

    async def get_scheduled_event(
        self, guild_id: int, guild_scheduled_event_id: int, with_user_count: bool
    ) -> ScheduledEvent:
        """Get one scheduled event in a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the scheduled event is in.
        guild_scheduled_event_id : int
            The ID of the scheduled event to get.
        with_user_count : bool
            Whether to include the number of users subscribed to the event.

        Returns
        -------
        ScheduledEvent
            The scheduled event.
        """
        path = f"/guilds/{guild_id}/scheduled-events/{guild_scheduled_event_id}"
        params = {"with_user_count": with_user_count}
        return await self._client._request(
            "GET", path, params=params, model=ScheduledEvent
        )

    async def edit_scheduled_event(
        self,
        guild_id: int,
        guild_scheduled_event_id: int,
        *,
        reason: Optional[str] = None,
        **payload: Any,
    ) -> ScheduledEvent:
        """Edit a scheduled event in a guild.

        Changing ``status`` is how an event is started (1 to 2), ended (2 to
        3) or cancelled (1 to 4). Completed and cancelled events can't be
        changed.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the scheduled event is in.
        guild_scheduled_event_id : int
            The ID of the scheduled event to edit.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        **payload : Any
            The fields to change. Accepted keys: ``channel_id``,
            ``entity_metadata``, ``name``, ``privacy_level``,
            ``scheduled_start_time``, ``scheduled_end_time``, ``status``,
            ``description``, ``entity_type``, ``image`` and
            ``recurrence_rule``. Switching to an external event needs
            ``channel_id=None``, ``entity_metadata`` with a location, and
            ``scheduled_end_time``.

        Returns
        -------
        ScheduledEvent
            The updated scheduled event.
        """
        path = f"/guilds/{guild_id}/scheduled-events/{guild_scheduled_event_id}"
        valid_keys = (
            "channel_id",
            "entity_metadata",
            "name",
            "privacy_level",
            "scheduled_start_time",
            "scheduled_end_time",
            "status",
            "description",
            "entity_type",
            "image",
            "recurrence_rule",
        )
        payload = {k: v for k, v in payload.items() if k in valid_keys}

        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=ScheduledEvent,
        )

    async def delete_scheduled_event(
        self, guild_id: int, guild_scheduled_event_id: int, reason: Optional[str] = None
    ) -> None:
        """Delete a scheduled event from a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the scheduled event is in.
        guild_scheduled_event_id : int
            The ID of the scheduled event to delete.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/guilds/{guild_id}/scheduled-events/{guild_scheduled_event_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )

    async def get_scheduled_event_users(
        self,
        guild_id: int,
        guild_scheduled_event_id: int,
        limit: int,
        with_member: bool,
        before: Optional[int] = None,
        after: Optional[int] = None,
    ) -> List[ScheduledEventUser]:
        """Get a page of the users subscribed to a scheduled event.

        Users are sorted by user ID.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the scheduled event is in.
        guild_scheduled_event_id : int
            The ID of the scheduled event to get the users for.
        limit : int
            Number of users to return (1-100).
        with_member : bool
            Whether to include each user's guild member data, if they are
            in the guild.
        before : int, optional
            Consider only users before this user ID, by default None
        after : int, optional
            Consider only users after this user ID, by default None. If
            ``before`` is also given, Discord ignores ``after``.

        Returns
        -------
        list of ScheduledEventUser
            The subscribed users.

        Raises
        ------
        InvalidParams
            If the limit is not between 1 and 100.
        """
        # Discord caps a page at 100 users.
        if 1 > limit or limit > 100:
            raise InvalidParams("limit must be between 1 and 100")

        path = f"/guilds/{guild_id}/scheduled-events/{guild_scheduled_event_id}/users"

        params: Dict[str, Any] = {
            "limit": limit,
            "with_member": with_member,
        }

        if before is not None:
            params["before"] = before
        if after is not None:
            params["after"] = after

        return await self._client._request(
            "GET", path, params=params, model=ScheduledEventUser, many=True
        )

    # ------------------------------------------------------------------
    # Guild templates
    # ------------------------------------------------------------------

    async def get_template(self, code: str) -> GuildTemplate:
        """Get a guild template by its code.

        Parameters
        ----------
        code : str
            The code of the template to get.

        Returns
        -------
        GuildTemplate
            The template.
        """
        path = f"/guilds/templates/{code}"
        return await self._client._request("GET", path, model=GuildTemplate)

    async def get_guild_templates(self, guild_id: int) -> List[GuildTemplate]:
        """Get a guild's templates. Requires ``MANAGE_GUILD``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get the templates for.

        Returns
        -------
        list of GuildTemplate
            The guild's templates.
        """
        path = f"/guilds/{guild_id}/templates"
        return await self._client._request("GET", path, model=GuildTemplate, many=True)

    async def create_template(
        self, guild_id: int, name: str, description: Optional[str] = None
    ) -> GuildTemplate:
        """Create a template from a guild's current state. Requires ``MANAGE_GUILD``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to create the template for.
        name : str
            Name of the template (1-100 characters). Longer names are cut
            to 100 characters.
        description : str, optional
            Description for the template (0-120 characters). Longer
            descriptions are cut to 120 characters, by default None

        Returns
        -------
        GuildTemplate
            The new template.
        """
        path = f"/guilds/{guild_id}/templates"
        # Truncate rather than let Discord reject the request.
        payload: Dict[str, Any] = {
            "name": name[:100],
        }
        if description is not None:
            payload["description"] = description[:120]
        return await self._client._request(
            "POST", path, json=payload, model=GuildTemplate
        )

    async def sync_template(self, guild_id: int, code: str) -> GuildTemplate:
        """Update a template to match the guild's current state.

        Requires ``MANAGE_GUILD``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the template belongs to.
        code : str
            The code of the template to sync.

        Returns
        -------
        GuildTemplate
            The synced template.
        """
        path = f"/guilds/{guild_id}/templates/{code}"
        return await self._client._request("PUT", path, model=GuildTemplate)

    async def edit_template(
        self, guild_id: int, code: str, name: str, description: Optional[str] = None
    ) -> GuildTemplate:
        """Edit a template's name and description. Requires ``MANAGE_GUILD``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the template belongs to.
        code : str
            The code of the template to edit.
        name : str
            Name of the template (1-100 characters). Longer names are cut
            to 100 characters.
        description : str, optional
            Description for the template (0-120 characters). Longer
            descriptions are cut to 120 characters, by default None

        Returns
        -------
        GuildTemplate
            The updated template.
        """
        path = f"/guilds/{guild_id}/templates/{code}"
        # Truncate rather than let Discord reject the request.
        payload: Dict[str, Any] = {
            "name": name[:100],
        }
        if description is not None:
            payload["description"] = description[:120]
        return await self._client._request(
            "PATCH", path, json=payload, model=GuildTemplate
        )

    async def delete_template(self, guild_id: int, code: str) -> GuildTemplate:
        """Delete a guild template. Requires ``MANAGE_GUILD``.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the template belongs to.
        code : str
            The code of the template to delete.

        Returns
        -------
        GuildTemplate
            The deleted template.
        """
        path = f"/guilds/{guild_id}/templates/{code}"
        return await self._client._request("DELETE", path, model=GuildTemplate)
