from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence, Union

from discord_limits.file import File, _attachments_for

from discord_limits.errors import InvalidParams
from discord_limits.objects import Attachment, Embed, Message, Webhook

if TYPE_CHECKING:
    from discord_limits import DiscordClient


class WebhookPaths:
    """Endpoints for creating, managing and executing webhooks.

    The ``*_with_token`` methods and the webhook message methods authenticate
    with the webhook's token in the URL, so they don't send the bot token.

    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    async def create_webhook(
        self,
        channel_id: int,
        name: str,
        reason: Optional[str] = None,
        avatar: Optional[str] = None,
    ) -> Webhook:
        """Create a webhook. Needs the ``MANAGE_WEBHOOKS`` permission.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to create the webhook in.
        name : str
            Name of the webhook (1-80 characters). It can't contain "clyde"
            or "discord".
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        avatar : str, optional
            The default avatar as image data, by default None

        Returns
        -------
        Webhook
            The webhook that was created.
        """
        path = f"/channels/{channel_id}/webhooks"
        payload: Dict[str, Any] = {
            "name": name,
        }
        if avatar is not None:
            payload["avatar"] = avatar

        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Webhook,
        )

    async def get_channel_webhooks(self, channel_id: int) -> List[Webhook]:
        """Get the webhooks of a channel. Needs the ``MANAGE_WEBHOOKS`` permission.

        Parameters
        ----------
        channel_id : int
            The ID of the channel to get the webhooks for.

        Returns
        -------
        List[Webhook]
            The channel's webhooks.
        """
        path = f"/channels/{channel_id}/webhooks"
        return await self._client._request("GET", path, model=Webhook, many=True)

    async def get_guild_webhooks(self, guild_id: int) -> List[Webhook]:
        """Get the webhooks of a guild. Needs the ``MANAGE_WEBHOOKS`` permission.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get the webhooks for.

        Returns
        -------
        List[Webhook]
            The guild's webhooks.
        """
        path = f"/guilds/{guild_id}/webhooks"
        return await self._client._request("GET", path, model=Webhook, many=True)

    async def get_webhook(self, webhook_id: int) -> Webhook:
        """Get a webhook.

        Needs the ``MANAGE_WEBHOOKS`` permission unless the application owns
        the webhook.

        Parameters
        ----------
        webhook_id : int
            The ID of the webhook to get.

        Returns
        -------
        Webhook
            The webhook.
        """
        path = f"/webhooks/{webhook_id}"
        return await self._client._request("GET", path, model=Webhook)

    async def get_webhook_with_token(
        self, webhook_id: int, webhook_token: str
    ) -> Webhook:
        """Get a webhook using its token instead of the bot token.

        Parameters
        ----------
        webhook_id : int
            The ID of the webhook to get.
        webhook_token : str
            The token of the webhook to get.

        Returns
        -------
        Webhook
            The webhook, without its ``user`` field.
        """
        path = f"/webhooks/{webhook_id}/{webhook_token}"
        return await self._client._request("GET", path, auth=False, model=Webhook)

    async def edit_webhook(
        self,
        webhook_id: int,
        name: Optional[str] = None,
        channel_id: Optional[int] = None,
        reason: Optional[str] = None,
        avatar: Optional[str] = None,
    ) -> Webhook:
        """Edit a webhook. Needs the ``MANAGE_WEBHOOKS`` permission.

        Parameters
        ----------
        webhook_id : int
            The ID of the webhook to edit.
        name : str, optional
            The default name of the webhook, by default None
        channel_id : int, optional
            The new channel ID this webhook should be moved to, by default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        avatar : str, optional
            The default avatar as image data, by default None

        Returns
        -------
        Webhook
            The updated webhook.
        """
        path = f"/webhooks/{webhook_id}"
        payload: Dict[str, Any] = {}
        if name is not None:
            payload["name"] = name
        if channel_id is not None:
            payload["channel_id"] = channel_id
        if avatar is not None:
            payload["avatar"] = avatar

        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Webhook,
        )

    async def edit_webhook_with_token(
        self,
        webhook_id: int,
        webhook_token: str,
        name: Optional[str] = None,
        reason: Optional[str] = None,
        avatar: Optional[str] = None,
    ) -> Webhook:
        """Edit a webhook using its token instead of the bot token.

        Unlike :meth:`edit_webhook`, this can't move the webhook to another
        channel.

        Parameters
        ----------
        webhook_id : int
            The ID of the webhook to edit.
        webhook_token : str
            The token of the webhook to edit.
        name : str, optional
            The default name of the webhook, by default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        avatar : str, optional
            The default avatar as image data, by default None

        Returns
        -------
        Webhook
            The updated webhook, without its ``user`` field.
        """
        path = f"/webhooks/{webhook_id}/{webhook_token}"
        payload: Dict[str, Any] = {}

        if name is not None:
            payload["name"] = name
        if avatar is not None:
            payload["avatar"] = avatar

        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            auth=False,
            headers={"X-Audit-Log-Reason": reason},
            model=Webhook,
        )

    async def delete_webhook(
        self, webhook_id: int, reason: Optional[str] = None
    ) -> None:
        """Delete a webhook. Needs the ``MANAGE_WEBHOOKS`` permission.

        Parameters
        ----------
        webhook_id : int
            The ID of the webhook to delete.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/webhooks/{webhook_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )

    async def delete_webhook_with_token(
        self, webhook_id: int, webhook_token: str, reason: Optional[str] = None
    ) -> None:
        """Delete a webhook using its token instead of the bot token.

        Parameters
        ----------
        webhook_id : int
            The ID of the webhook to delete.
        webhook_token : str
            The token of the webhook to delete.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/webhooks/{webhook_id}/{webhook_token}"
        await self._client._request(
            "DELETE", path, auth=False, headers={"X-Audit-Log-Reason": reason}
        )

    async def execute_webhook(
        self,
        webhook_id: int,
        webhook_token: str,
        wait: bool = False,
        thread_id: Optional[int] = None,
        content: Optional[str] = None,
        username: Optional[str] = None,
        avatar_url: Optional[str] = None,
        tts: bool = False,
        embeds: Optional[List[Union[Embed, Dict[str, Any]]]] = None,
        allowed_mentions: Any = None,
        components: Optional[List[Any]] = None,
        flags: Optional[int] = None,
        thread_name: Optional[str] = None,
        with_components: bool = False,
        applied_tags: Optional[List[int]] = None,
        poll: Optional[Dict[str, Any]] = None,
        files: Optional[Sequence[File]] = None,
    ) -> Optional[Message]:
        """Send a message through a webhook.

        Parameters
        ----------
        webhook_id : int
            The ID of the webhook to execute.
        webhook_token : str
            The token of the webhook to execute.
        wait : bool, optional
            Wait for Discord to confirm the message was sent and return it.
            Without it Discord answers 204 No Content, by default False
        thread_id : int, optional
            Send the message to this thread in the webhook's channel. The
            thread is unarchived, by default None
        content : str, optional
            The message contents (up to 2000 characters), by default None
        username : str, optional
            Override the default username of the webhook, by default None
        avatar_url : str, optional
            Override the default avatar of the webhook, by default None
        tts : bool, optional
            True if this is a TTS message, by default False
        embeds : List[Embed or dict], optional
            Embedded rich content (up to 10 embeds), as
            :class:`~discord_limits.objects.Embed` models or dicts, by default None
        allowed_mentions : Any, optional
            Allowed mentions for the message, by default None
        components : List[Any], optional
            The components to include with the message. Webhooks not owned by
            an application need ``with_components`` for these to be used,
            by default None
        flags : int, optional
            Message flags. Only ``SUPPRESS_EMBEDS``, ``SUPPRESS_NOTIFICATIONS``
            and ``IS_COMPONENTS_V2`` may be set, by default None
        thread_name : str, optional
            Create a thread with this name. Only for forum and media
            channels, by default None
        with_components : bool, optional
            Let a webhook that isn't owned by an application send
            non-interactive components, by default False
        applied_tags : List[int], optional
            Tag IDs to apply to a new forum or media thread, by default None
        poll : Dict[str, Any], optional
            A poll request object to attach, by default None
        files : Sequence[File], optional
            Files to upload with the message (see
            :class:`~discord_limits.File`), by default None

        Returns
        -------
        Message or None
            The message that was sent if ``wait`` is True, otherwise None.

        Raises
        ------
        InvalidParams
            If none of content, embeds, components, poll or thread_name is
            provided.
        """
        path = f"/webhooks/{webhook_id}/{webhook_token}"
        # Discord needs something to post; catch an empty message before the
        # request instead of getting a 400 back.
        if (
            content is None
            and embeds is None
            and components is None
            and poll is None
            and thread_name is None
            and not files
        ):
            raise InvalidParams(
                "content, embeds, components, poll, thread_name or files must "
                "be provided"
            )

        # Both query flags default to false on Discord's side, so only send
        # them when they are turned on.
        params: Dict[str, Any] = {}
        if wait:
            params["wait"] = wait
        if thread_id is not None:
            params["thread_id"] = thread_id
        if with_components:
            params["with_components"] = with_components

        payload: Dict[str, Any] = {}

        if content is not None:
            payload["content"] = content
        if username is not None:
            payload["username"] = username
        if avatar_url is not None:
            payload["avatar_url"] = avatar_url
        if tts is not None:
            payload["tts"] = tts
        if embeds is not None:
            payload["embeds"] = embeds
        if allowed_mentions is not None:
            payload["allowed_mentions"] = allowed_mentions
        if components is not None:
            payload["components"] = components
        if flags is not None:
            payload["flags"] = flags
        if thread_name is not None:
            payload["thread_name"] = thread_name
        if applied_tags is not None:
            payload["applied_tags"] = applied_tags
        if poll is not None:
            payload["poll"] = poll

        if files:
            # Each uploaded file needs a matching attachments entry.
            payload["attachments"] = _attachments_for(
                files, payload.get("attachments")
            )
        if not wait:
            # 204 No Content: there is no message to return.
            await self._client._request(
                "POST", path, json=payload, files=files, params=params, auth=False
            )
            return None
        return await self._client._request(
            "POST", path, json=payload, files=files, params=params, auth=False, model=Message
        )

    async def get_webhook_message(
        self,
        webhook_id: int,
        webhook_token: str,
        message_id: int,
        thread_id: Optional[int] = None,
    ) -> Message:
        """Get a message the webhook sent.

        Parameters
        ----------
        webhook_id : int
            The ID of the webhook that sent the message.
        webhook_token : str
            The token of the webhook.
        message_id : int
            The ID of the message to get.
        thread_id : int, optional
            The ID of the thread the message is in, by default None

        Returns
        -------
        Message
            The message.
        """
        path = f"/webhooks/{webhook_id}/{webhook_token}/messages/{message_id}"
        params: Dict[str, Any] = {}
        if thread_id is not None:
            params["thread_id"] = thread_id
        return await self._client._request(
            "GET", path, params=params, auth=False, model=Message
        )

    async def edit_webhook_message(
        self,
        webhook_id: int,
        webhook_token: str,
        message_id: int,
        thread_id: Optional[int] = None,
        content: Optional[str] = None,
        embeds: Optional[List[Union[Embed, Dict[str, Any]]]] = None,
        allowed_mentions: Any = None,
        components: Optional[List[Any]] = None,
        with_components: bool = False,
        attachments: Optional[Sequence[Union[Attachment, Dict[str, Any]]]] = None,
        files: Optional[Sequence[File]] = None,
    ) -> Message:
        """Edit a message the webhook sent.

        Parameters
        ----------
        webhook_id : int
            The ID of the webhook that sent the message.
        webhook_token : str
            The token of the webhook.
        message_id : int
            The ID of the message to edit.
        thread_id : int, optional
            ID of the thread the message is in, by default None
        content : str, optional
            The message contents (up to 2000 characters), by default None
        embeds : List[Embed or dict], optional
            Embedded rich content (up to 10 embeds), as
            :class:`~discord_limits.objects.Embed` models or dicts, by default None
        allowed_mentions : Any, optional
            Allowed mentions for the message, by default None
        components : List[Any], optional
            The components to include with the message, by default None
        with_components : bool, optional
            Let a webhook that isn't owned by an application send
            non-interactive components, by default False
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
        path = f"/webhooks/{webhook_id}/{webhook_token}/messages/{message_id}"

        params: Dict[str, Any] = {}
        if thread_id is not None:
            params["thread_id"] = thread_id
        if with_components:
            params["with_components"] = with_components

        # Only send fields the caller specified; these edit fields are nullable,
        # so sending null would wipe existing content/embeds/components.
        payload: Dict[str, Any] = {}
        if content is not None:
            payload["content"] = content
        if embeds is not None:
            payload["embeds"] = embeds
        if allowed_mentions is not None:
            payload["allowed_mentions"] = allowed_mentions
        if components is not None:
            payload["components"] = components
        if attachments is not None:
            payload["attachments"] = attachments
        if files:
            # Each uploaded file needs a matching attachments entry.
            payload["attachments"] = _attachments_for(
                files, payload.get("attachments")
            )
        return await self._client._request(
            "PATCH", path, json=payload, files=files, params=params, auth=False, model=Message
        )

    async def delete_webhook_message(
        self,
        webhook_id: int,
        webhook_token: str,
        message_id: int,
        thread_id: Optional[int] = None,
    ) -> None:
        """Delete a message the webhook sent.

        Parameters
        ----------
        webhook_id : int
            The ID of the webhook that sent the message.
        webhook_token : str
            The token of the webhook.
        message_id : int
            The ID of the message to delete.
        thread_id : int, optional
            ID of the thread the message is in, by default None
        """
        path = f"/webhooks/{webhook_id}/{webhook_token}/messages/{message_id}"
        params: Dict[str, Any] = {}
        if thread_id is not None:
            params["thread_id"] = thread_id
        await self._client._request("DELETE", path, params=params, auth=False)
