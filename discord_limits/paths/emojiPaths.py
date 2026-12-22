from typing import TYPE_CHECKING, Any, Dict, List, Optional, Union

from discord_limits.file import File, image_data

from discord_limits.objects import Emoji

if TYPE_CHECKING:
    from discord_limits import DiscordClient


class EmojiPaths:
    """Endpoints for a guild's custom emojis.

    Discord notes that emoji routes don't follow the usual rate limit
    conventions, so 429 responses are more likely here than elsewhere.

    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    async def get_guild_emojis(self, guild_id: int) -> List[Emoji]:
        """Get all emojis in a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get emojis from.

        Returns
        -------
        List[Emoji]
            The guild's emojis.
        """
        path = f"/guilds/{guild_id}/emojis"
        return await self._client._request("GET", path, model=Emoji, many=True)

    async def get_guild_emoji(self, guild_id: int, emoji_id: int) -> Emoji:
        """Get an emoji in a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get the emoji from.
        emoji_id : int
            The ID of the emoji to get.

        Returns
        -------
        Emoji
            The emoji.
        """
        path = f"/guilds/{guild_id}/emojis/{emoji_id}"
        return await self._client._request("GET", path, model=Emoji)

    async def create_guild_emoji(
        self,
        guild_id: int,
        name: str,
        image: Union[str, bytes, File],
        *,
        roles: Optional[List[int]] = None,
        reason: Optional[str] = None,
    ) -> Emoji:
        """Add a custom emoji to a guild.

        Needs the ``CREATE_GUILD_EXPRESSIONS`` permission.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to add the emoji to.
        name : str
            Name of the emoji (2-32 characters, letters, numbers and
            underscores).
        image : str, bytes or File
            The emoji image, at most 256 KiB. Either a data URI made with
            :func:`~discord_limits.image_data`, or the image itself as bytes
            or a :class:`~discord_limits.File`, which is converted for you.
        roles : List[int], optional
            Roles allowed to use this emoji. None means everyone, by
            default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        Emoji
            The new emoji.
        """
        path = f"/guilds/{guild_id}/emojis"
        # Discord wants emoji images as a base64 data URI inside the JSON,
        # not as a multipart upload.
        if not isinstance(image, str):
            image = image_data(image)
        payload: Dict[str, Any] = {"name": name, "image": image}
        if roles is not None:
            payload["roles"] = roles
        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Emoji,
        )


    async def edit_custom_emoji(
        self,
        guild_id: int,
        emoji_id: int,
        name: Optional[str] = None,
        roles: Optional[List[int]] = None,
        reason: Optional[str] = None,
    ) -> Emoji:
        """Edit a custom emoji.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the emoji is in.
        emoji_id : int
            The ID of the emoji to edit.
        name : str, optional
            The new name of the emoji, by default None
        roles : List[int], optional
            The roles allowed to use this emoji, by default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        Emoji
            The updated emoji.
        """
        path = f"/guilds/{guild_id}/emojis/{emoji_id}"
        payload: Dict[str, Any] = {}
        if name is not None:
            payload["name"] = name
        if roles is not None:
            payload["roles"] = roles
        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Emoji,
        )

    async def delete_custom_emoji(
        self, guild_id: int, emoji_id: int, reason: Optional[str] = None
    ) -> None:
        """Delete a custom emoji.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the emoji is in.
        emoji_id : int
            The ID of the emoji to delete.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/guilds/{guild_id}/emojis/{emoji_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )
