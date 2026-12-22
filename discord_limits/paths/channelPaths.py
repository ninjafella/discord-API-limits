import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence, Union
from urllib.parse import quote

from discord_limits import helpers
from discord_limits.errors import InvalidParams
from discord_limits.flags import Permissions
from discord_limits.file import File, _attachments_for

from ..objects import (
    Attachment,
    Channel,
    Embed,
    FollowedChannel,
    Invite,
    Message,
    MessagePins,
    ThreadList,
    ThreadMember,
    User,
)

if TYPE_CHECKING:
    from discord_limits import DiscordClient

# A point in time Discord expects as an ISO 8601 string. Either pass a
# ``datetime.datetime`` (converted for you) or an already formatted string.
Timestamp = Union[datetime.datetime, str]


def _iso8601(value: Timestamp) -> str:
    """Return ``value`` as an ISO 8601 string for a query parameter.

    Parameters
    ----------
    value : datetime.datetime or str
        A datetime, or a string that is already ISO 8601.

    Returns
    -------
    str
        The ISO 8601 form of ``value``.
    """
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    return value


class ChannelPaths:
    """Endpoints for channels, messages, reactions, pins and threads.

    Reach these through ``client.channel`` rather than building this class
    yourself. Every method sends one request to Discord and returns the
    response converted to a model from :mod:`discord_limits.objects`, or
    ``None`` when Discord answers with 204 No Content.

    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    async def get_channel(self, channel_id: int) -> Channel:
        """Get a channel by ID.

        For a thread, the result also includes the current user's thread
        member object (``member``) if they have joined it.

        Parameters
        ----------
        channel_id : int
            The ID of the channel you wish to get information about.

        Returns
        -------
        Channel
            The channel.
        """
        path = f"/channels/{channel_id}"
        return await self._client._request("GET", path, model=Channel)

    async def edit_channel(
        self, channel_id: int, *, reason: Optional[str] = None, **options: Any
    ) -> Channel:
        """Update a channel's settings.

        Which options are allowed depends on the channel type (guild channel,
        group DM or thread); see Discord's "Modify Channel" docs. Every
        option is sent to Discord as given, so new fields work without a
        library update.

        Parameters
        ----------
        channel_id : int
            The ID of the channel you wish to edit.
        reason : Optional[str], optional
            A reason for this edit that will be displayed in the audit log, by default None
        options : Any
            The fields to change, for example ``name`` (1-100 characters),
            ``topic`` (0-1024 characters, 0-4096 for forum and media
            channels), ``rate_limit_per_user`` (0-21600 seconds) or
            ``applied_tags`` (up to 5, threads in forum/media channels only).

        Returns
        -------
        Channel
            The updated channel.
        """
        path = f"/channels/{channel_id}"
        payload = dict(options)
        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Channel,
        )

    async def delete_channel(
        self, channel_id: int, reason: Optional[str] = None
    ) -> Channel:
        """Delete a channel, or close a private message.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to be deleted/closed.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        Channel
            The channel that was deleted or closed.
        """
        path = f"/channels/{channel_id}"
        return await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}, model=Channel
        )

    async def get_channel_messages(
        self,
        channel_id: int,
        limit: int = 50,
        before: Optional[int] = None,
        after: Optional[int] = None,
        around: Optional[int] = None,
    ) -> List[Message]:
        """Get messages from a channel, newest first.

        Only one of ``before``, ``after`` and ``around`` may be given.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to get message from
        limit : int, optional
            Max number of messages to return (1-100), by default 50
        before : int, optional
            Get messages before this message ID, by default None
        after : int, optional
            Get messages after this message ID, by default None
        around : int, optional
            Get messages around this message ID, by default None

        Returns
        -------
        List[Message]
            The messages, newest first.

        Raises
        ------
        InvalidParams
            The limit is not between 1 and 100, or more than one of
            ``before``, ``after`` and ``around`` was given.
        """
        if 1 > limit or limit > 100:
            raise InvalidParams("limit must be between 1 and 100")
        # Discord documents the three anchors as mutually exclusive.
        if sum(x is not None for x in (before, after, around)) > 1:
            raise InvalidParams("only one of before, after and around may be given")
        path = f"/channels/{channel_id}/messages"

        params: Dict[str, Any] = {
            "limit": limit,
        }

        if before is not None:
            params["before"] = before
        if after is not None:
            params["after"] = after
        if around is not None:
            params["around"] = around

        return await self._client._request(
            "GET", path, params=params, model=Message, many=True
        )

    async def get_message(self, channel_id: int, message_id: int) -> Message:
        """Get a message from a channel.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to get message from.
        message_id : int
            The ID of the message that is to be retrieved.

        Returns
        -------
        Message
            The message.
        """
        path = f"/channels/{channel_id}/messages/{message_id}"
        return await self._client._request("GET", path, model=Message)

    async def create_message(
        self,
        channel_id: int,
        content: Optional[str] = None,
        tts: Optional[bool] = None,
        embeds: Optional[List[Union[Embed, Dict[str, Any]]]] = None,
        allowed_mentions: Optional[dict] = None,
        message_reference: Optional[dict] = None,
        components: Optional[List[dict]] = None,
        sticker_ids: Optional[List[int]] = None,
        flags: Optional[int] = None,
        nonce: Optional[Any] = None,
        enforce_nonce: Optional[bool] = None,
        attachments: Optional[List[dict]] = None,
        poll: Optional[dict] = None,
        files: Optional[Sequence[File]] = None,
    ) -> Message:
        """Post a message to a guild text or DM channel.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to send a message to.
        content : str, optional
            Message contents (up to 2000 characters), by default None
        tts : bool, optional
            True if this is a TTS message, by default None
        embeds : List[Embed or dict], optional
            Up to 10 embeds (6000 characters in total), as
            :class:`~discord_limits.objects.Embed` models or dicts, by default None
        allowed_mentions : dict, optional
            Allowed mentions for the message, by default None
        message_reference : dict, optional
            Include to make your message a reply or a forward, by default None.
            A forward needs nothing else.
        components : List[dict], optional
            An array of components to include with the message, by default None
        sticker_ids : List[int], optional
            IDs of up to 3 stickers in the server to send in the message, by default None
        flags : int, optional
            Message flags; only SUPPRESS_EMBEDS, SUPPRESS_NOTIFICATIONS,
            IS_VOICE_MESSAGE and IS_COMPONENTS_V2 can be set, by default None
        nonce : int or str, optional
            Up to 25 characters, used to check the message was sent, by default None
        enforce_nonce : bool, optional
            If True and a message with the same nonce was sent by this user in
            the last few minutes, that message is returned instead of a new
            one being created, by default None
        attachments : List[dict], optional
            Attachment objects with filename and description, by default None
        poll : dict, optional
            A poll request object, by default None
        files : Sequence[File], optional
            Files to upload with the message (see
            :class:`~discord_limits.File`), by default None

        Returns
        -------
        Message
            The message that was sent.

        Raises
        ------
        InvalidParams
            None of content, embeds, sticker_ids, components, poll,
            attachments or message_reference was provided.
        """
        # Discord rejects an empty message. A forward (message_reference
        # alone) is the one case that needs no content of its own.
        if all(
            x is None
            for x in (
                content,
                embeds,
                sticker_ids,
                components,
                poll,
                attachments,
                message_reference,
                files,
            )
        ):
            raise InvalidParams(
                "content, embeds, sticker_ids, components, poll, attachments, "
                "message_reference or files must be provided"
            )
        path = f"/channels/{channel_id}/messages"

        payload: Dict[str, Any] = {}

        if content is not None:
            payload["content"] = content
        if tts is not None:
            payload["tts"] = tts
        if embeds is not None:
            payload["embeds"] = embeds
        if allowed_mentions is not None:
            payload["allowed_mentions"] = allowed_mentions
        if message_reference is not None:
            payload["message_reference"] = message_reference
        if components is not None:
            payload["components"] = components
        if sticker_ids is not None:
            payload["sticker_ids"] = sticker_ids
        if flags is not None:
            payload["flags"] = flags
        if nonce is not None:
            payload["nonce"] = nonce
        if enforce_nonce is not None:
            payload["enforce_nonce"] = enforce_nonce
        if attachments is not None:
            payload["attachments"] = attachments
        if poll is not None:
            payload["poll"] = poll

        if files:
            # Each uploaded file needs a matching attachments entry.
            payload["attachments"] = _attachments_for(
                files, payload.get("attachments")
            )
        return await self._client._request("POST", path, json=payload, files=files, model=Message)

    async def crosspost_message(self, channel_id: int, message_id: int) -> Message:
        """Crosspost a message in an announcement channel to following channels.

        Parameters
        ----------
        channel_id : int
            The ID of the channel the message to be crossposted is in.
        message_id : int
            The ID of the message to be crossposted.

        Returns
        -------
        Message
            The crossposted message.
        """
        path = f"/channels/{channel_id}/messages/{message_id}/crosspost"
        return await self._client._request("POST", path, model=Message)

    async def add_reaction(self, channel_id: int, message_id: int, emoji: str) -> None:
        """Create a reaction for a message.

        Parameters
        ----------
        channel_id : int
            The ID of the channel the message is in.
        message_id : int
            The ID of the message to add a reaction to.
        emoji : str
            The emoji to react with: a unicode emoji, or ``name:id`` for a
            custom emoji. It is URL-encoded for you.
        """
        path = f"/channels/{channel_id}/messages/{message_id}/reactions/{quote(str(emoji))}/@me"
        await self._client._request("PUT", path)

    async def remove_own_reaction(
        self, channel_id: int, message_id: int, emoji: str
    ) -> None:
        """Remove a reaction the current user made from a message.

        Parameters
        ----------
        channel_id : int
            The ID of the channel the message is in.
        message_id : int
            The ID of the message to remove a reaction from.
        emoji : str
            The emoji to remove.
        """
        path = f"/channels/{channel_id}/messages/{message_id}/reactions/{quote(str(emoji))}/@me"
        await self._client._request("DELETE", path)

    async def remove_reaction(
        self, channel_id: int, message_id: int, emoji: str, member_id: int
    ) -> None:
        """Remove another user's reaction from a message.

        Parameters
        ----------
        channel_id : int
            The ID of the channel the message is in.
        message_id : int
            The ID of the message to remove a reaction from.
        emoji : str
            The emoji to remove.
        member_id : int
            The ID of the member thats reaction will be removed.
        """
        path = f"/channels/{channel_id}/messages/{message_id}/reactions/{quote(str(emoji))}/{member_id}"
        await self._client._request("DELETE", path)

    async def get_reactions(
        self,
        channel_id: int,
        message_id: int,
        emoji: str,
        limit: int = 25,
        after: Optional[int] = None,
        type: Optional[int] = None,
    ) -> List[User]:
        """Get a list of users that reacted with this emoji.

        Parameters
        ----------
        channel_id : int
            The ID of the channel the message is in.
        message_id : int
            The ID of the message to get reactions from.
        emoji : str
            The emoji to get reactions for.
        limit : int, optional
            Max number of users to return (1-100), by default 25
        after : int, optional
            Get users after this user ID, by default None
        type : int, optional
            The type of reaction: 0 for normal, 1 for burst (super reactions).
            Discord uses 0 if not given, by default None

        Returns
        -------
        List[User]
            The users who reacted.

        Raises
        ------
        InvalidParams
            The limit is not between 1 and 100, or type is not 0 or 1.
        """
        if 1 > limit or limit > 100:
            raise InvalidParams("limit must be between 1 and 100")
        if type is not None and type not in (0, 1):
            raise InvalidParams("type must be 0 (normal) or 1 (burst)")
        path = f"/channels/{channel_id}/messages/{message_id}/reactions/{quote(str(emoji))}"
        params: Dict[str, Any] = {
            "limit": limit,
        }
        if after is not None:
            params["after"] = after
        if type is not None:
            params["type"] = type

        return await self._client._request(
            "GET", path, params=params, model=User, many=True
        )

    async def clear_reactions(self, channel_id: int, message_id: int) -> None:
        """Delete all reactions on a message.

        Parameters
        ----------
        channel_id : int
            The ID of the channel the message is in.
        message_id : int
            The ID of the message to clear reactions from.
        """
        path = f"/channels/{channel_id}/messages/{message_id}/reactions"
        await self._client._request("DELETE", path)

    async def clear_single_reaction(
        self, channel_id: int, message_id: int, emoji: str
    ) -> None:
        """Delete all the reactions for a given emoji on a message.

        Parameters
        ----------
        channel_id : int
            The ID of the channel the message is in.
        message_id : int
            The ID of the message to clear reactions from.
        emoji : str
            The emoji to clear reactions for.
        """
        path = f"/channels/{channel_id}/messages/{message_id}/reactions/{quote(str(emoji))}"
        await self._client._request("DELETE", path)

    async def edit_message(
        self,
        channel_id: int,
        message_id: int,
        content: Optional[str] = None,
        embeds: Optional[List[Union[Embed, Dict[str, Any]]]] = None,
        allowed_mentions: Optional[dict] = None,
        components: Optional[List[Any]] = None,
        flags: Optional[int] = None,
        attachments: Optional[Sequence[Union[Attachment, Dict[str, Any]]]] = None,
        files: Optional[Sequence[File]] = None,
    ) -> Message:
        """Edit a previously sent message.

        Only the author can edit content; other users with MANAGE_MESSAGES
        can only change the flags.

        Parameters
        ----------
        channel_id : int
            The ID of the channel the message is in.
        message_id : int
            The ID of the message to edit.
        content : str, optional
            Message contents (up to 2000 characters), by default None
        embeds : List[Embed or dict], optional
            Up to 10 embeds, replacing the current ones, as
            :class:`~discord_limits.objects.Embed` models or dicts, by default None
        allowed_mentions : dict, optional
            Allowed mentions for the message, by default None
        components : List[Any], optional
            An array of components to include with the message, by default None
        flags : int, optional
            Message flags. Only SUPPRESS_EMBEDS can be set or unset, and
            IS_COMPONENTS_V2 can only be set. Include every flag that is
            already set, by default None
        attachments : List[Attachment or dict], optional
            Every existing attachment to keep, as the message's
            :class:`~discord_limits.objects.Attachment` models or dicts (at
            least their ``id``). The list *replaces* the message's
            attachments: any left out are deleted. Leave as None to keep them
            all, unless ``files`` is given (see below), by default None
        files : Sequence[File], optional
            New files to upload (see :class:`~discord_limits.File`), added
            after ``attachments``. Sending files always sends an
            ``attachments`` list, so the message's current attachments are
            deleted unless they're passed in ``attachments`` too, for
            example ``attachments=message.attachments``, by default None

        Returns
        -------
        Message
            The edited message.
        """
        path = f"/channels/{channel_id}/messages/{message_id}"
        payload: Dict[str, Any] = {}

        if content is not None:
            payload["content"] = content
        if embeds is not None:
            payload["embeds"] = embeds
        if allowed_mentions is not None:
            payload["allowed_mentions"] = allowed_mentions
        if components is not None:
            payload["components"] = components
        if flags is not None:
            payload["flags"] = flags
        if attachments is not None:
            payload["attachments"] = attachments
        if files:
            # Each uploaded file needs a matching attachments entry.
            payload["attachments"] = _attachments_for(
                files, payload.get("attachments")
            )

        return await self._client._request(
            "PATCH", path, json=payload, files=files, model=Message
        )

    async def delete_message(
        self, channel_id: int, message_id: int, reason: Optional[str] = None
    ) -> None:
        """Delete a message.

        Parameters
        ----------
        channel_id : int
            The ID of the channel the message is in.
        message_id : int
            The ID of the message to delete.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/channels/{channel_id}/messages/{message_id}"

        # Special case certain sub-rate limits
        # https://github.com/discord/discord-api-docs/issues/1092
        # https://github.com/discord/discord-api-docs/issues/1295
        difference = datetime.datetime.now(datetime.timezone.utc) - helpers.snowflake_time(
            int(message_id)
        )
        metadata = None
        if difference <= datetime.timedelta(seconds=10):
            metadata = "sub-10-seconds"
        elif difference >= datetime.timedelta(days=14):
            metadata = "older-than-two-weeks"

        await self._client._request(
            "DELETE",
            path,
            headers={"X-Audit-Log-Reason": reason},
            metadata=metadata,
        )

    async def bulk_delete_messages(
        self, channel_id: int, message_ids: List[int], reason: Optional[str] = None
    ) -> None:
        """Delete 2 to 100 messages in one request.

        Messages 14 days old or older can't be bulk deleted.

        Parameters
        ----------
        channel_id : int
            The ID of the channel the messages are in.
        message_ids : List[int]
            The IDs of the messages to delete (2-100, no duplicates).
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Raises
        ------
        OldMessageID
            A message is 14 days old or older.
        InvalidParams
            Fewer than 2 or more than 100 IDs were given.
        """
        helpers.check_bulk_delete_ids(message_ids)
        # Discord answers 400 outside this range; use delete_message for one.
        if not 2 <= len(message_ids) <= 100:
            raise InvalidParams("message_ids must contain between 2 and 100 IDs")
        path = f"/channels/{channel_id}/messages/bulk-delete"
        payload = {
            "messages": message_ids,
        }
        await self._client._request(
            "POST", path, json=payload, headers={"X-Audit-Log-Reason": reason}
        )

    async def edit_channel_permissions(
        self,
        channel_id: int,
        overwrite_id: int,
        allow: Union[Permissions, int, str],
        deny: Union[Permissions, int, str],
        type: int,
        reason: Optional[str] = None,
    ) -> None:
        """Edit the channel permission overwrites for a user or role in a channel.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to edit permissions for.
        overwrite_id : int
            The ID of the user or role to edit permissions for.
        allow : Permissions, int or str
            The permissions to allow, as :class:`~discord_limits.Permissions`
            or a bitset.
        deny : Permissions, int or str
            The permissions to deny.
        type : int
            0 for a role or 1 for a member
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/channels/{channel_id}/permissions/{overwrite_id}"
        # Discord takes permission bitsets as strings of digits.
        payload = {"allow": str(int(allow)), "deny": str(int(deny)), "type": type}
        await self._client._request(
            "PUT", path, json=payload, headers={"X-Audit-Log-Reason": reason}
        )

    async def get_channel_invites(self, channel_id: int) -> List[Invite]:
        """Get a list of invites for a channel.

        Needs the MANAGE_CHANNELS permission.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to get invites for.

        Returns
        -------
        List[Invite]
            The channel's invites, including their metadata (uses and so on).
        """
        path = f"/channels/{channel_id}/invites"
        return await self._client._request("GET", path, model=Invite, many=True)

    async def create_channel_invite(
        self,
        channel_id: int,
        *,
        reason: Optional[str] = None,
        max_age: int = 0,
        max_uses: int = 0,
        temporary: bool = False,
        unique: bool = True,
        target_type: Optional[int] = None,
        target_user_id: Optional[int] = None,
        target_application_id: Optional[int] = None,
        role_ids: Optional[List[int]] = None,
    ) -> Invite:
        """Create a new invite for a channel.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to create an invite for.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        max_age : int, optional
            Seconds until the invite expires (0-604800, 0 for never), by
            default 0. Note this differs from Discord's own default of 86400
            (24 hours).
        max_uses : int, optional
            Max number of uses (0-100, 0 for unlimited), by default 0
        temporary : bool, optional
            Whether this invite only grants temporary membership, by default False
        unique : bool, optional
            If true, don't try to reuse a similar invite, by default True
        target_type : int, optional
            The type of target for this voice channel invite (1 stream,
            2 embedded application), by default None
        target_user_id : int, optional
            The id of the user whose stream to display for this invite, by default None
        target_application_id : int, optional
            The id of the embedded application to open for this invite, by default None
        role_ids : List[int], optional
            Roles to give users who join with this invite. Needs
            MANAGE_ROLES, and the roles can't have more permissions than
            the creator, by default None

        Returns
        -------
        Invite
            The new invite.

        Raises
        ------
        InvalidParams
            max_age is not between 0 and 604800, or max_uses is not between
            0 and 100.
        """
        # Ranges from Discord's docs: up to 7 days and up to 100 uses.
        if not 0 <= max_age <= 604800:
            raise InvalidParams("max_age must be between 0 and 604800")
        if not 0 <= max_uses <= 100:
            raise InvalidParams("max_uses must be between 0 and 100")
        path = f"/channels/{channel_id}/invites"
        payload: Dict[str, Any] = {
            "max_age": max_age,
            "max_uses": max_uses,
            "temporary": temporary,
            "unique": unique,
        }

        if target_type:
            payload["target_type"] = target_type

        if target_user_id:
            payload["target_user_id"] = target_user_id

        if target_application_id:
            payload["target_application_id"] = str(target_application_id)

        if role_ids is not None:
            payload["role_ids"] = role_ids

        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Invite,
        )

    async def delete_channel_permissions(
        self, channel_id: int, overwrite_id: int, reason: Optional[str] = None
    ) -> None:
        """Delete a channel permission overwrite for a user or role in a channel.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to delete permissions for.
        overwrite_id : int
            The ID of the user or role to delete permissions for.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/channels/{channel_id}/permissions/{overwrite_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )

    async def follow_news_channel(
        self, channel_id: int, webhook_channel_id: int, reason: Optional[str] = None
    ) -> FollowedChannel:
        """Follow an announcement channel to send its messages to a target channel.

        Needs the MANAGE_WEBHOOKS permission in the target channel.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to follow.
        webhook_channel_id : int
            ID of target channel.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        FollowedChannel
            The followed channel and the webhook created in the target channel.
        """
        path = f"/channels/{channel_id}/followers"
        payload = {
            "webhook_channel_id": webhook_channel_id,
        }
        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=FollowedChannel,
        )

    async def start_typing(self, channel_id: int) -> None:
        """Post a typing indicator for the specified channel.

        The indicator stops after 10 seconds or when a message is sent.
        Discord suggests bots only use this for commands that take a while.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to start the typing indicator in.
        """
        path = f"/channels/{channel_id}/typing"
        await self._client._request("POST", path)

    async def get_pinned_messages(
        self,
        channel_id: int,
        before: Optional[Timestamp] = None,
        limit: Optional[int] = None,
    ) -> MessagePins:
        """Get a page of the pinned messages in a channel, newest pin first.

        Uses ``GET /channels/{id}/messages/pins``; the old
        ``GET /channels/{id}/pins`` is deprecated by Discord.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to get pinned messages for.
        before : datetime.datetime or str, optional
            Only return pins made before this time (an ISO 8601 string if a
            str). Pass the last item's ``pinned_at`` to get the next page,
            by default None
        limit : int, optional
            Max number of pins to return (1-50). Discord uses 50 if not
            given, by default None

        Returns
        -------
        MessagePins
            The pins, and whether there are more.

        Raises
        ------
        InvalidParams
            The limit is not between 1 and 50.
        """
        if limit is not None and not 1 <= limit <= 50:
            raise InvalidParams("limit must be between 1 and 50")
        path = f"/channels/{channel_id}/messages/pins"
        params: Dict[str, Any] = {}
        if before is not None:
            params["before"] = _iso8601(before)
        if limit is not None:
            params["limit"] = limit
        return await self._client._request(
            "GET", path, params=params, model=MessagePins
        )

    async def pin_message(
        self, channel_id: int, message_id: int, reason: Optional[str] = None
    ) -> None:
        """Pin a message in a channel.

        Needs the PIN_MESSAGES permission.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to pin the message in.
        message_id : int
            The ID of the message to pin.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        # The old /channels/{id}/pins/{message_id} path is deprecated.
        path = f"/channels/{channel_id}/messages/pins/{message_id}"
        await self._client._request(
            "PUT", path, headers={"X-Audit-Log-Reason": reason}
        )

    async def unpin_message(
        self, channel_id: int, message_id: int, reason: Optional[str] = None
    ) -> None:
        """Unpin a message in a channel.

        Needs the PIN_MESSAGES permission.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to unpin the message in.
        message_id : int
            The ID of the message to unpin.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        # The old /channels/{id}/pins/{message_id} path is deprecated.
        path = f"/channels/{channel_id}/messages/pins/{message_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )

    async def add_group_recipient(
        self,
        channel_id: int,
        user_id: int,
        access_token: str,
        nickname: Optional[str] = None,
    ) -> None:
        """Add a recipient to a Group DM using their access token.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to add the recipient to.
        user_id : int
            The ID of the user to add as a recipient.
        access_token : str
            OAuth2 access token of the user, granted with the ``gdm.join`` scope.
        nickname : str, optional
            Nickname of the user being added, by default None
        """
        path = f"/channels/{channel_id}/recipients/{user_id}"
        payload: Dict[str, Any] = {"access_token": access_token}
        if nickname is not None:
            payload["nick"] = nickname
        await self._client._request("PUT", path, json=payload)

    async def remove_group_recipient(self, channel_id: int, user_id: int) -> None:
        """Remove a recipient from a Group DM.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to remove the recipient from.
        user_id : int
            The ID of the user to remove as a recipient.
        """
        path = f"/channels/{channel_id}/recipients/{user_id}"
        await self._client._request("DELETE", path)

    async def start_thread_from_message(
        self,
        channel_id: int,
        message_id: int,
        *,
        name: str,
        auto_archive_duration: Optional[int] = None,
        rate_limit_per_user: Optional[int] = None,
        reason: Optional[str] = None,
    ) -> Channel:
        """Create a new thread from an existing message.

        Not available in forum or media channels; use
        :meth:`start_thread_in_forum` there.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to start the thread in.
        message_id : int
            The ID of the message to start the thread from.
        name : str
            1-100 character channel name.
        auto_archive_duration : int, optional
            Minutes of inactivity before the thread is archived: 60, 1440,
            4320 or 10080. Discord uses the channel's default if not given,
            by default None
        rate_limit_per_user : int, optional
            Seconds a user has to wait before sending another message
            (0-21600), by default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        Channel
            The new thread.
        """
        path = f"/channels/{channel_id}/messages/{message_id}/threads"
        payload: Dict[str, Any] = {"name": name}
        if auto_archive_duration is not None:
            payload["auto_archive_duration"] = auto_archive_duration
        if rate_limit_per_user is not None:
            payload["rate_limit_per_user"] = rate_limit_per_user

        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Channel,
        )

    async def start_thread_without_message(
        self,
        channel_id: int,
        name: str,
        auto_archive_duration: int,
        type: int,
        invitable: bool = True,
        rate_limit_per_user: Optional[int] = None,
        reason: Optional[str] = None,
    ) -> Channel:
        """Create a new thread that isn't attached to a message.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to start the thread in.
        name : str
            1-100 character channel name.
        auto_archive_duration : int
            Minutes of inactivity before the thread is archived: 60, 1440,
            4320 or 10080.
        type : int
            The type of thread to create: 10 announcement, 11 public or
            12 private thread.
        invitable : bool, optional
            Whether non-moderators can add other non-moderators to a thread.
            Only used for private threads, by default True
        rate_limit_per_user : int, optional
            Seconds a user has to wait before sending another message
            (0-21600), by default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        Channel
            The new thread.
        """
        path = f"/channels/{channel_id}/threads"
        payload: Dict[str, Any] = {
            "name": name,
            "auto_archive_duration": auto_archive_duration,
            "type": type,
            "invitable": invitable,
        }
        if rate_limit_per_user is not None:
            payload["rate_limit_per_user"] = rate_limit_per_user

        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Channel,
        )

    async def start_thread_in_forum(
        self,
        channel_id: int,
        name: str,
        auto_archive_duration: int,
        message: dict,
        rate_limit_per_user: Optional[int] = None,
        reason: Optional[str] = None,
        applied_tags: Optional[List[int]] = None,
        files: Optional[Sequence[File]] = None,
    ) -> Channel:
        """Create a new thread (a post) in a forum or media channel.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to start the thread in.
        name : str
            1-100 character channel name. Longer names are cut to 100.
        auto_archive_duration : int
            Minutes of inactivity before the thread is archived: 60, 1440,
            4320 or 10080.
        message : dict
            The first message of the post: ``content``, ``embeds``,
            ``allowed_mentions``, ``components``, ``sticker_ids``,
            ``attachments`` and ``flags``. Every key is sent to Discord as given.
        rate_limit_per_user : int, optional
            Seconds a user has to wait before sending another message
            (0-21600), by default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        applied_tags : List[int], optional
            IDs of the channel's tags to apply to the post, by default None
        files : Sequence[File], optional
            Files to upload with the first message (see
            :class:`~discord_limits.File`), by default None

        Returns
        -------
        Channel
            The new thread. Its :attr:`~discord_limits.objects.Channel.message`
            holds the thread's first message.

        Raises
        ------
        InvalidParams
            Invalid params were given.
        """
        path = f"/channels/{channel_id}/threads"
        if not files and all(
            message.get(k) is None
            for k in ("content", "embeds", "sticker_ids", "components")
        ):
            raise InvalidParams(
                "content, embeds, sticker_ids, components or files must be "
                "provided for the message"
            )
        if auto_archive_duration not in (60, 1440, 4320, 10080):
            raise InvalidParams(
                "auto_archive_duration must equal to 60, 1440, 4320 or 10080"
            )
        if rate_limit_per_user is not None and (
            0 > rate_limit_per_user or rate_limit_per_user > 21600
        ):
            raise InvalidParams("rate_limit_per_user must be between 0 and 21600")
        payload: Dict[str, Any] = {
            "name": name[:100],
            "auto_archive_duration": auto_archive_duration,
        }
        if rate_limit_per_user is not None:
            payload["rate_limit_per_user"] = rate_limit_per_user
        if applied_tags is not None:
            payload["applied_tags"] = applied_tags
        payload["message"] = dict(message)
        if files:
            # The attachments entries belong to the first message.
            payload["message"]["attachments"] = _attachments_for(
                files, payload["message"].get("attachments")
            )
        return await self._client._request(
            "POST",
            path,
            json=payload,
            files=files,
            headers={"X-Audit-Log-Reason": reason},
            model=Channel,
        )

    async def join_thread(self, channel_id: int) -> None:
        """Add the current user to a thread.

        The thread must not be archived.

        Parameters
        ----------
        channel_id : int
            The ID of the thread to join.
        """
        path = f"/channels/{channel_id}/thread-members/@me"
        await self._client._request("PUT", path)

    async def add_user_to_thread(self, channel_id: int, user_id: int) -> None:
        """Add another member to a thread.

        Parameters
        ----------
        channel_id : int
            The ID of the thread to add a user to.
        user_id : int
            The ID of the user to add to the thread.
        """
        path = f"/channels/{channel_id}/thread-members/{user_id}"
        await self._client._request("PUT", path)

    async def leave_thread(self, channel_id: int) -> None:
        """Remove the current user from a thread.

        Parameters
        ----------
        channel_id : int
            The ID of the thread to leave.
        """
        path = f"/channels/{channel_id}/thread-members/@me"
        await self._client._request("DELETE", path)

    async def remove_user_from_thread(self, channel_id: int, user_id: int) -> None:
        """Remove a member from a thread.

        Needs MANAGE_THREADS, or to be the creator of a private thread.

        Parameters
        ----------
        channel_id : int
            The ID of the thread to remove a user from.
        user_id : int
            The ID of the user to remove from the thread.
        """
        path = f"/channels/{channel_id}/thread-members/{user_id}"
        await self._client._request("DELETE", path)

    async def get_thread_member(
        self, channel_id: int, user_id: int, with_member: Optional[bool] = None
    ) -> ThreadMember:
        """Get a thread member.

        Discord answers 404 if the user is not in the thread.

        Parameters
        ----------
        channel_id : int
            The ID of the thread to get a member from.
        user_id : int
            The ID of the user to get from the thread.
        with_member : bool, optional
            Whether to include the guild member object as ``member``,
            by default None

        Returns
        -------
        ThreadMember
            The thread member.
        """
        path = f"/channels/{channel_id}/thread-members/{user_id}"
        params: Dict[str, Any] = {}
        if with_member is not None:
            params["with_member"] = with_member
        return await self._client._request(
            "GET", path, params=params, model=ThreadMember
        )

    async def get_thread_members(
        self,
        channel_id: int,
        with_member: Optional[bool] = None,
        after: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> List[ThreadMember]:
        """Get the members of a thread.

        Needs the GUILD_MEMBERS privileged intent. Results are only paged
        (``after``/``limit``) when ``with_member`` is True.

        Parameters
        ----------
        channel_id : int
            The ID of the thread to get members from.
        with_member : bool, optional
            Whether to include each guild member object as ``member``,
            by default None
        after : int, optional
            Get thread members after this user ID, by default None
        limit : int, optional
            Max number of thread members to return (1-100). Discord uses 100
            if not given, by default None

        Returns
        -------
        List[ThreadMember]
            The thread's members.

        Raises
        ------
        InvalidParams
            The limit is not between 1 and 100.
        """
        if limit is not None and not 1 <= limit <= 100:
            raise InvalidParams("limit must be between 1 and 100")
        path = f"/channels/{channel_id}/thread-members"
        params: Dict[str, Any] = {}
        if with_member is not None:
            params["with_member"] = with_member
        if after is not None:
            params["after"] = after
        if limit is not None:
            params["limit"] = limit
        return await self._client._request(
            "GET", path, params=params, model=ThreadMember, many=True
        )

    async def get_public_archived_threads(
        self,
        channel_id: int,
        before: Optional[Timestamp] = None,
        limit: int = 50,
    ) -> ThreadList:
        """Get the archived public threads in a channel, newest archive first.

        Needs the READ_MESSAGE_HISTORY permission.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to get archived threads from.
        before : datetime.datetime or str, optional
            Only return threads archived before this time (an ISO 8601
            string if a str), by default None
        limit : int, optional
            Max number of threads to return, by default 50

        Returns
        -------
        ThreadList
            The threads, the current user's thread members for any of them
            they've joined, and whether there are more.
        """
        path = f"/channels/{channel_id}/threads/archived/public"

        params: Dict[str, Any] = {}
        if before:
            params["before"] = _iso8601(before)
        params["limit"] = limit
        return await self._client._request(
            "GET", path, params=params, model=ThreadList
        )

    async def get_private_archived_threads(
        self, channel_id: int, before: Optional[Timestamp] = None, limit: int = 50
    ) -> ThreadList:
        """Get the archived private threads in a channel, newest archive first.

        Needs the READ_MESSAGE_HISTORY and MANAGE_THREADS permissions.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to get archived threads from.
        before : datetime.datetime or str, optional
            Only return threads archived before this time (an ISO 8601
            string if a str), by default None
        limit : int, optional
            Max number of threads to return, by default 50

        Returns
        -------
        ThreadList
            The threads, the current user's thread members for any of them
            they've joined, and whether there are more.
        """
        path = f"/channels/{channel_id}/threads/archived/private"

        params: Dict[str, Any] = {}
        if before:
            params["before"] = _iso8601(before)
        params["limit"] = limit
        return await self._client._request(
            "GET", path, params=params, model=ThreadList
        )

    async def get_joined_private_archived_threads(
        self, channel_id: int, before: Optional[int] = None, limit: int = 50
    ) -> ThreadList:
        """Get the archived private threads in a channel that the current user has joined.

        Sorted by thread ID, newest first. Unlike the other archived-thread
        listings, ``before`` is a thread ID here, not a timestamp.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to get joined archived threads from.
        before : int, optional
            Only return threads with an ID lower than this, by default None
        limit : int, optional
            Max number of threads to return, by default 50

        Returns
        -------
        ThreadList
            The threads, the current user's thread members for them, and
            whether there are more.
        """
        path = f"/channels/{channel_id}/users/@me/threads/archived/private"
        params: Dict[str, Any] = {}
        if before:
            params["before"] = before
        params["limit"] = limit
        return await self._client._request(
            "GET", path, params=params, model=ThreadList
        )
