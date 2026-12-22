from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence, Union

from discord_limits.file import File, _attachments_for

from discord_limits.objects import Attachment, Embed, InteractionCallbackResponse, Message

if TYPE_CHECKING:
    from discord_limits import DiscordClient


class InteractionsPaths:
    """Endpoints for responding to interactions and managing follow-up messages.

    Apart from the initial callback, these work like the webhook message
    endpoints, using the application ID and the interaction token. An
    interaction token stays valid for 15 minutes.

    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    async def create_interaction_response(
        self,
        interaction_id: int,
        interaction_token: str,
        type: int,
        data: Optional[Dict[str, Any]] = None,
        *,
        with_response: bool = False,
        files: Optional[Sequence[File]] = None,
    ) -> Optional[InteractionCallbackResponse]:
        """Respond to an interaction.

        Parameters
        ----------
        interaction_id : int
            The ID of the interaction to respond to.
        interaction_token : str
            The token of the interaction to respond to.
        type : int
            The interaction callback type.
        data : Dict[str, Any], optional
            The callback data, e.g. the message to send, by default None
        with_response : bool, optional
            Ask Discord to return the callback response object instead of
            204 No Content, by default False
        files : Sequence[File], optional
            Files to upload with a message response (see
            :class:`~discord_limits.File`), by default None

        Returns
        -------
        InteractionCallbackResponse or None
            The callback response if ``with_response`` is True, otherwise None.
        """
        path = f"/interactions/{interaction_id}/{interaction_token}/callback"
        payload: Dict[str, Any] = {"type": type}
        if data is not None:
            payload["data"] = dict(data)
        if files:
            # The attachments entries go inside the callback's data.
            message = payload.setdefault("data", {})
            message["attachments"] = _attachments_for(files, message.get("attachments"))

        if not with_response:
            # Discord answers 204 No Content by default.
            await self._client._request("POST", path, json=payload, files=files)
            return None
        return await self._client._request(
            "POST",
            path,
            json=payload,
            files=files,
            params={"with_response": with_response},
            model=InteractionCallbackResponse,
        )

    async def get_original_interaction_response(
        self, application_id: int, interaction_token: str
    ) -> Message:
        """Get the initial response to an interaction.

        Parameters
        ----------
        application_id : int
            The ID of the application.
        interaction_token : str
            The token of the interaction.

        Returns
        -------
        Message
            The message sent as the initial response.
        """
        path = f"/webhooks/{application_id}/{interaction_token}/messages/@original"
        return await self._client._request("GET", path, model=Message)

    async def edit_original_interaction_response(
        self,
        application_id: int,
        interaction_token: str,
        content: Optional[str] = None,
        embeds: Optional[List[Union[Embed, Dict[str, Any]]]] = None,
        allowed_mentions: Any = None,
        components: Optional[List[Any]] = None,
        attachments: Optional[Sequence[Union[Attachment, Dict[str, Any]]]] = None,
        files: Optional[Sequence[File]] = None,
    ) -> Message:
        """Edit the initial response to an interaction.

        Parameters
        ----------
        application_id : int
            The ID of the application.
        interaction_token : str
            The token of the interaction.
        content : str, optional
            The message contents (up to 2000 characters), by default None
        embeds : List[Embed or dict], optional
            Embedded rich content (up to 10 embeds), as
            :class:`~discord_limits.objects.Embed` models or dicts, by default None
        allowed_mentions : Any, optional
            Allowed mentions for the message, by default None
        components : List[Any], optional
            The components to include with the message, by default None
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
        path = f"/webhooks/{application_id}/{interaction_token}/messages/@original"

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
        return await self._client._request("PATCH", path, json=payload, files=files, model=Message)

    async def delete_original_interaction_response(
        self, application_id: int, interaction_token: str
    ) -> None:
        """Delete the initial response to an interaction.

        Parameters
        ----------
        application_id : int
            The ID of the application.
        interaction_token : str
            The token of the interaction.
        """
        path = f"/webhooks/{application_id}/{interaction_token}/messages/@original"
        await self._client._request("DELETE", path)

    async def create_followup_message(
        self,
        application_id: int,
        interaction_token: str,
        content: Optional[str] = None,
        tts: Optional[bool] = None,
        embeds: Optional[List[Union[Embed, Dict[str, Any]]]] = None,
        allowed_mentions: Any = None,
        components: Optional[List[Any]] = None,
        flags: Optional[int] = None,
        files: Optional[Sequence[File]] = None,
    ) -> Message:
        """Send a follow-up message for an interaction.

        Parameters
        ----------
        application_id : int
            The ID of the application.
        interaction_token : str
            The token of the interaction.
        content : str, optional
            The message contents (up to 2000 characters), by default None
        tts : bool, optional
            True if this is a TTS message, by default None
        embeds : List[Embed or dict], optional
            Embedded rich content (up to 10 embeds), as
            :class:`~discord_limits.objects.Embed` models or dicts, by default None
        allowed_mentions : Any, optional
            Allowed mentions for the message, by default None
        components : List[Any], optional
            The components to include with the message, by default None
        flags : int, optional
            Message flags. ``EPHEMERAL`` (64) makes the message visible only
            to the user who used the interaction, by default None
        files : Sequence[File], optional
            Files to upload with the message (see
            :class:`~discord_limits.File`), by default None

        Returns
        -------
        Message
            The message that was sent.
        """
        path = f"/webhooks/{application_id}/{interaction_token}"

        payload: Dict[str, Any] = {}

        if content is not None:
            payload["content"] = content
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

        if files:
            # Each uploaded file needs a matching attachments entry.
            payload["attachments"] = _attachments_for(
                files, payload.get("attachments")
            )
        # Follow-ups behave like executing a webhook with wait=true, so Discord
        # always answers with the message.
        return await self._client._request("POST", path, json=payload, files=files, model=Message)

    async def get_followup_message(
        self, application_id: int, interaction_token: str, message_id: int
    ) -> Message:
        """Get a follow-up message for an interaction.

        Parameters
        ----------
        application_id : int
            The ID of the application.
        interaction_token : str
            The token of the interaction.
        message_id : int
            The ID of the message to get.

        Returns
        -------
        Message
            The follow-up message.
        """
        path = f"/webhooks/{application_id}/{interaction_token}/messages/{message_id}"
        return await self._client._request("GET", path, model=Message)

    async def edit_followup_message(
        self,
        application_id: int,
        interaction_token: str,
        message_id: int,
        content: Optional[str] = None,
        embeds: Optional[List[Union[Embed, Dict[str, Any]]]] = None,
        allowed_mentions: Any = None,
        components: Optional[List[Any]] = None,
        attachments: Optional[Sequence[Union[Attachment, Dict[str, Any]]]] = None,
        files: Optional[Sequence[File]] = None,
    ) -> Message:
        """Edit a follow-up message for an interaction.

        Parameters
        ----------
        application_id : int
            The ID of the application.
        interaction_token : str
            The token of the interaction.
        message_id : int
            The ID of the message to edit.
        content : str, optional
            The message contents (up to 2000 characters), by default None
        embeds : List[Embed or dict], optional
            Embedded rich content (up to 10 embeds), as
            :class:`~discord_limits.objects.Embed` models or dicts, by default None
        allowed_mentions : Any, optional
            Allowed mentions for the message, by default None
        components : List[Any], optional
            The components to include with the message, by default None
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
        path = f"/webhooks/{application_id}/{interaction_token}/messages/{message_id}"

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
        return await self._client._request("PATCH", path, json=payload, files=files, model=Message)

    async def delete_followup_message(
        self,
        application_id: int,
        interaction_token: str,
        message_id: int,
        thread_id: Optional[int] = None,
    ) -> None:
        """Delete a follow-up message for an interaction.

        Parameters
        ----------
        application_id : int
            The ID of the application.
        interaction_token : str
            The token of the interaction.
        message_id : int
            The ID of the message to delete.
        thread_id : int, optional
            ID of the thread the message is in, by default None
        """
        params: Dict[str, Any] = {}
        if thread_id is not None:
            params["thread_id"] = thread_id
        path = f"/webhooks/{application_id}/{interaction_token}/messages/{message_id}"
        await self._client._request("DELETE", path, params=params)
