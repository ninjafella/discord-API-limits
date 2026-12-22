"""The :class:`Sticker` and :class:`StickerPack` models."""

from __future__ import annotations

from dataclasses import field

from .base import Model, Snowflake, model
from .user import User

__all__ = ["Sticker", "StickerPack"]


@model
class Sticker(Model):
    """A sticker that can be sent in messages.

    See https://discord.com/developers/docs/resources/sticker#sticker-object

    Attributes
    ----------
    id : int
        The sticker's ID.
    pack_id : int or None
        The pack a standard sticker belongs to.
    name : str
        The sticker's name.
    description : str or None
        The sticker's description.
    tags : str
        Autocomplete and suggestion tags, comma separated. For server
        stickers this is the name of a Unicode emoji.
    type : int
        1 for a standard (Nitro pack) sticker, 2 for a server sticker.
    format_type : int
        1 PNG, 2 APNG, 3 Lottie, 4 GIF.
    available : bool or None
        Whether a server sticker can be used. It can stop being usable when
        the server loses boosts.
    guild_id : int or None
        The server a server sticker belongs to.
    user : User or None
        Who uploaded a server sticker. Needs the Manage Expressions
        permission to see.
    sort_value : int or None
        A standard sticker's position in its pack.
    """

    id: Snowflake
    pack_id: Snowflake | None = None
    name: str
    description: str | None = None
    tags: str = ""
    type: int = 2
    format_type: int = 1
    available: bool | None = None
    guild_id: Snowflake | None = None
    user: User | None = None
    sort_value: int | None = None


@model
class StickerPack(Model):
    """A pack of standard stickers.

    See https://discord.com/developers/docs/resources/sticker#sticker-pack-object

    Attributes
    ----------
    id : int
        The pack's ID.
    stickers : list of Sticker
        The stickers in the pack.
    name : str
        The pack's name.
    sku_id : int
        The pack's SKU ID.
    cover_sticker_id : int or None
        The sticker shown as the pack's icon.
    description : str
        The pack's description.
    banner_asset_id : int or None
        The pack's banner image ID.
    """

    id: Snowflake
    stickers: list[Sticker] = field(default_factory=list)
    name: str
    sku_id: Snowflake
    cover_sticker_id: Snowflake | None = None
    description: str = ""
    banner_asset_id: Snowflake | None = None
