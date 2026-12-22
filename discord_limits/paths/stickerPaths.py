from typing import TYPE_CHECKING, Any, Dict, List, Optional

from discord_limits.errors import InvalidParams
from discord_limits.file import File
from discord_limits.objects import Sticker, StickerPack

if TYPE_CHECKING:
    from discord_limits import DiscordClient


class StickerPaths:
    """Endpoints for stickers: Discord's own sticker packs and a guild's stickers.

    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    async def get_sticker(self, sticker_id: int) -> Sticker:
        """Get a sticker.

        Parameters
        ----------
        sticker_id : int
            The ID of the sticker to get.

        Returns
        -------
        Sticker
            The sticker.
        """
        path = f"/stickers/{sticker_id}"
        return await self._client._request("GET", path, model=Sticker)

    async def list_nitro_sticker_packs(self) -> List[StickerPack]:
        """List the sticker packs Discord provides.

        Returns
        -------
        List[StickerPack]
            Every available sticker pack.
        """
        path = "/sticker-packs"
        # Discord wraps the list: {"sticker_packs": [...]}. Unwrap it so the
        # caller gets the packs directly.
        data = await self._client._request("GET", path)
        return [StickerPack.from_dict(pack) for pack in data["sticker_packs"]]

    async def get_sticker_pack(self, pack_id: int) -> StickerPack:
        """Get one of the sticker packs Discord provides.

        Parameters
        ----------
        pack_id : int
            The ID of the sticker pack to get.

        Returns
        -------
        StickerPack
            The sticker pack.
        """
        path = f"/sticker-packs/{pack_id}"
        return await self._client._request("GET", path, model=StickerPack)

    async def list_guild_stickers(self, guild_id: int) -> List[Sticker]:
        """List all stickers in a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to list stickers for.

        Returns
        -------
        List[Sticker]
            The guild's stickers. ``user`` is only filled in if the bot has the
            ``CREATE_GUILD_EXPRESSIONS`` or ``MANAGE_GUILD_EXPRESSIONS``
            permission.
        """
        path = f"/guilds/{guild_id}/stickers"
        return await self._client._request("GET", path, model=Sticker, many=True)

    async def get_guild_sticker(self, guild_id: int, sticker_id: int) -> Sticker:
        """Get a sticker in a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the sticker is in.
        sticker_id : int
            The ID of the sticker to get.

        Returns
        -------
        Sticker
            The sticker. ``user`` is only filled in if the bot has the
            ``CREATE_GUILD_EXPRESSIONS`` or ``MANAGE_GUILD_EXPRESSIONS``
            permission.
        """
        path = f"/guilds/{guild_id}/stickers/{sticker_id}"
        return await self._client._request("GET", path, model=Sticker)

    async def create_guild_sticker(
        self,
        guild_id: int,
        name: str,
        tags: str,
        file: File,
        *,
        description: str = "",
        reason: Optional[str] = None,
    ) -> Sticker:
        """Upload a new sticker to a guild.

        Needs the ``CREATE_GUILD_EXPRESSIONS`` permission.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to add the sticker to.
        name : str
            Name of the sticker (2-30 characters).
        tags : str
            Autocomplete/suggestion tags (max 200 characters). Discord's
            client uses the name of a Unicode emoji here, such as
            ``"smile"``.
        file : File
            The sticker image: PNG, APNG, GIF or Lottie JSON, at most
            512 KiB (see :class:`~discord_limits.File`).
        description : str, optional
            Description of the sticker: empty, or 2-100 characters, by
            default ""
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        Sticker
            The new sticker.

        Raises
        ------
        InvalidParams
            If ``name``, ``description`` or ``tags`` is the wrong length.
        """
        # Check the lengths here for a clear error instead of a 400.
        if not 2 <= len(name) <= 30:
            raise InvalidParams("name must be between 2 and 30 characters")
        if description and not 2 <= len(description) <= 100:
            raise InvalidParams("description must be empty or 2-100 characters")
        if len(tags) > 200:
            raise InvalidParams("tags must be at most 200 characters")

        path = f"/guilds/{guild_id}/stickers"
        # Unlike message uploads, this endpoint takes plain form fields and a
        # single "file" part rather than payload_json, hence form_fields.
        fields: Dict[str, Any] = {"name": name, "description": description, "tags": tags}
        return await self._client._request(
            "POST",
            path,
            json=fields,
            files=[file],
            form_fields=True,
            headers={"X-Audit-Log-Reason": reason},
            model=Sticker,
        )

    async def modify_guild_sticker(
        self,
        guild_id: int,
        sticker_id: int,
        *,
        name: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> Sticker:
        """Modify a sticker in a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the sticker is in.
        sticker_id : int
            The ID of the sticker to modify.
        name : str, optional
            Name of the sticker (2-30 characters), by default None
        description : str, optional
            Description of the sticker (2-100 characters), by default None
        tags : str, optional
            Autocomplete/suggestion tags for the sticker (max 200 characters), by default None
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        Sticker
            The updated sticker.
        """
        path = f"/guilds/{guild_id}/stickers/{sticker_id}"
        payload: Dict[str, Any] = {}
        if name is not None:
            payload["name"] = name
        if description is not None:
            payload["description"] = description
        if tags is not None:
            payload["tags"] = tags

        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=Sticker,
        )

    async def delete_guild_sticker(
        self, guild_id: int, sticker_id: int, reason: Optional[str] = None
    ) -> None:
        """Delete a sticker in a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the sticker is in.
        sticker_id : int
            The ID of the sticker to delete.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/guilds/{guild_id}/stickers/{sticker_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )
