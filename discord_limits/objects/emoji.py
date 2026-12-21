"""The :class:`Emoji` model."""

from __future__ import annotations

from dataclasses import field

from .base import Model, Snowflake, model
from .user import User

__all__ = ["Emoji"]


@model
class Emoji(Model):
    """A custom server emoji or a standard Unicode emoji.

    Discord uses the same object for both. For a Unicode emoji ``id`` is
    ``None`` and ``name`` is the emoji character itself, e.g. ``"👀"``.

    See https://discord.com/developers/docs/resources/emoji#emoji-object

    Attributes
    ----------
    id : int or None
        The emoji's ID, or None for a Unicode emoji.
    name : str or None
        The emoji's name, or the character for a Unicode emoji. Can be None
        for custom emojis in reaction events if the emoji was deleted.
    roles : list of int
        IDs of the roles allowed to use this emoji. Empty means everyone.
    user : User or None
        Who uploaded the emoji. Only included with the right permissions.
    require_colons : bool
        Whether the emoji must be wrapped in colons to use it.
    managed : bool
        Whether an integration (such as Twitch) manages the emoji.
    animated : bool
        Whether the emoji is animated.
    available : bool
        False if the emoji can't be used because the server lost boosts.
    """

    id: Snowflake | None = None
    name: str | None = None
    roles: list[Snowflake] = field(default_factory=list)
    user: User | None = None
    require_colons: bool = False
    managed: bool = False
    animated: bool = False
    available: bool = True

    @property
    def is_custom(self) -> bool:
        """Whether this is a custom server emoji rather than a Unicode one.

        Returns
        -------
        bool
            True if the emoji has an ID.
        """
        return self.id is not None

    @property
    def mention(self) -> str:
        """The form to put in message content to show the emoji.

        Returns
        -------
        str
            ``"<:name:id>"`` for a custom emoji, ``"<a:name:id>"`` if it's
            animated, or the character itself for a Unicode emoji.
        """
        if self.id is None:
            return self.name or ""
        prefix = "a" if self.animated else ""
        return f"<{prefix}:{self.name}:{self.id}>"

    @property
    def reaction(self) -> str:
        """The form the reaction endpoints expect.

        Returns
        -------
        str
            ``"name:id"`` for a custom emoji, or the character for a Unicode
            emoji. Pass this to ``client.channel.add_reaction``.
        """
        if self.id is None:
            return self.name or ""
        return f"{self.name}:{self.id}"

    def __str__(self) -> str:
        """Return the emoji in message-content form.

        Returns
        -------
        str
            Same as :attr:`mention`.
        """
        return self.mention
