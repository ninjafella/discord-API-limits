"""The :class:`Embed` model and its parts, with builder methods for sending."""

from __future__ import annotations

import datetime
from dataclasses import field
from typing import Self

from .base import Model, model

__all__ = [
    "Embed",
    "EmbedAuthor",
    "EmbedField",
    "EmbedFooter",
    "EmbedMedia",
    "EmbedProvider",
]


@model
class EmbedFooter(Model):
    """The small text at the bottom of an embed.

    Attributes
    ----------
    text : str
        The footer text.
    icon_url : str or None
        A small image shown before the text.
    proxy_icon_url : str or None
        Discord's cached copy of the icon. Set by Discord, not by you.
    """

    text: str
    icon_url: str | None = None
    proxy_icon_url: str | None = None


@model
class EmbedMedia(Model):
    """An embed's image, thumbnail or video.

    Attributes
    ----------
    url : str
        The source URL.
    proxy_url : str or None
        Discord's cached copy. Set by Discord, not by you.
    height : int or None
        Height in pixels. Set by Discord.
    width : int or None
        Width in pixels. Set by Discord.
    """

    url: str
    proxy_url: str | None = None
    height: int | None = None
    width: int | None = None


@model
class EmbedProvider(Model):
    """The site an embed came from, e.g. YouTube. Only on link embeds.

    Attributes
    ----------
    name : str or None
        The provider's name.
    url : str or None
        The provider's URL.
    """

    name: str | None = None
    url: str | None = None


@model
class EmbedAuthor(Model):
    """The author line at the top of an embed.

    Attributes
    ----------
    name : str
        The author's name.
    url : str or None
        Turns the name into a link.
    icon_url : str or None
        A small image shown before the name.
    proxy_icon_url : str or None
        Discord's cached copy of the icon. Set by Discord, not by you.
    """

    name: str
    url: str | None = None
    icon_url: str | None = None
    proxy_icon_url: str | None = None


@model
class EmbedField(Model):
    """One name and value pair in an embed.

    Attributes
    ----------
    name : str
        The field's heading.
    value : str
        The field's text.
    inline : bool
        Whether the field can sit side by side with its neighbours.
    """

    name: str
    value: str
    inline: bool = False


@model
class Embed(Model):
    """A rich embed, used both for embeds you receive and ones you send.

    The ``set_*`` and :meth:`add_field` methods return the embed, so calls
    can be chained. ``colour`` is accepted as an alias for Discord's
    ``color``, both in the constructor and as an attribute.

    See https://discord.com/developers/docs/resources/message#embed-object

    Parameters
    ----------
    title : str, optional
        The embed's title.
    type : str, optional
        Discord sets this on embeds it generates. Leave it out when sending.
    description : str, optional
        The main text.
    url : str, optional
        Turns the title into a link.
    timestamp : datetime.datetime, optional
        A time shown in the footer, in the reader's own timezone.
    color, colour : int, optional
        The colour of the left-hand strip, e.g. ``0xFF0000``. If both are
        given, ``color`` wins.
    footer : EmbedFooter, optional
        See :meth:`set_footer`.
    image : EmbedMedia, optional
        See :meth:`set_image`.
    thumbnail : EmbedMedia, optional
        See :meth:`set_thumbnail`.
    video : EmbedMedia, optional
        Only Discord can set this.
    provider : EmbedProvider, optional
        Only Discord can set this.
    author : EmbedAuthor, optional
        See :meth:`set_author`.
    fields : list of EmbedField, optional
        See :meth:`add_field`.

    Attributes
    ----------
    title : str or None
        The embed's title.
    type : str or None
        ``"rich"`` for embeds sent by bots. Link embeds use other values,
        such as ``"image"`` or ``"video"``.
    description : str or None
        The main text.
    url : str or None
        The link on the title.
    timestamp : datetime.datetime or None
        The time shown in the footer.
    color : int or None
        The colour of the left-hand strip. Also readable and writable as
        ``colour``.
    footer : EmbedFooter or None
        The footer.
    image : EmbedMedia or None
        The large image.
    thumbnail : EmbedMedia or None
        The small image in the top right.
    video : EmbedMedia or None
        The video, on link embeds.
    provider : EmbedProvider or None
        The source site, on link embeds.
    author : EmbedAuthor or None
        The author line.
    fields : list of EmbedField
        The embed's fields, in order.

    Examples
    --------
    >>> embed = (
    ...     Embed(title="Deleted:", description=message.content, colour=0xFF0000)
    ...     .set_author(message.author.display_name, icon_url=message.author.avatar_url)
    ...     .set_footer(f"Channel: #{channel.name}")
    ... )
    >>> await client.channel.create_message(log_channel_id, embeds=[embed.to_dict()])
    """

    title: str | None = None
    type: str | None = None
    description: str | None = None
    url: str | None = None
    timestamp: datetime.datetime | None = None
    color: int | None = None
    footer: EmbedFooter | None = None
    image: EmbedMedia | None = None
    thumbnail: EmbedMedia | None = None
    video: EmbedMedia | None = None
    provider: EmbedProvider | None = None
    author: EmbedAuthor | None = None
    fields: list[EmbedField] = field(default_factory=list)

    # A hand-written __init__ so ``colour`` works as a keyword argument. The
    # @model decorator keeps an __init__ defined in the class body rather
    # than generating one. It must accept every field, because
    # Model.from_dict passes them all by keyword.
    def __init__(
        self,
        *,
        title: str | None = None,
        type: str | None = None,
        description: str | None = None,
        url: str | None = None,
        timestamp: datetime.datetime | None = None,
        color: int | None = None,
        colour: int | None = None,
        footer: EmbedFooter | None = None,
        image: EmbedMedia | None = None,
        thumbnail: EmbedMedia | None = None,
        video: EmbedMedia | None = None,
        provider: EmbedProvider | None = None,
        author: EmbedAuthor | None = None,
        fields: list[EmbedField] | None = None,
    ) -> None:
        # Filled in by Model.from_dict after construction.
        self.raw = {}
        self.title = title
        self.type = type
        self.description = description
        self.url = url
        self.timestamp = timestamp
        self.color = color if color is not None else colour
        self.footer = footer
        self.image = image
        self.thumbnail = thumbnail
        self.video = video
        self.provider = provider
        self.author = author
        # Copy so the caller's list isn't changed by add_field later.
        self.fields = list(fields) if fields is not None else []

    @property
    def colour(self) -> int | None:
        """Alias for :attr:`color`.

        Returns
        -------
        int or None
            The colour of the embed's left-hand strip.
        """
        return self.color

    @colour.setter
    def colour(self, value: int | None) -> None:
        """Set :attr:`color` using the British spelling.

        Parameters
        ----------
        value : int or None
            The new colour, e.g. ``0x2196F3``.
        """
        self.color = value

    def set_author(
        self, name: str, *, url: str | None = None, icon_url: str | None = None
    ) -> Self:
        """Set the author line at the top of the embed.

        Parameters
        ----------
        name : str
            The author's name.
        url : str, optional
            Turns the name into a link.
        icon_url : str, optional
            A small image shown before the name, such as an avatar.

        Returns
        -------
        Embed
            This embed, so calls can be chained.
        """
        self.author = EmbedAuthor(name=name, url=url, icon_url=icon_url)
        return self

    def set_footer(self, text: str, *, icon_url: str | None = None) -> Self:
        """Set the footer text at the bottom of the embed.

        Parameters
        ----------
        text : str
            The footer text.
        icon_url : str, optional
            A small image shown before the text.

        Returns
        -------
        Embed
            This embed, so calls can be chained.
        """
        self.footer = EmbedFooter(text=text, icon_url=icon_url)
        return self

    def set_image(self, url: str) -> Self:
        """Set the large image shown below the embed's text.

        Parameters
        ----------
        url : str
            The image URL. Use ``attachment://filename.png`` to show an
            uploaded file.

        Returns
        -------
        Embed
            This embed, so calls can be chained.
        """
        self.image = EmbedMedia(url=url)
        return self

    def set_thumbnail(self, url: str) -> Self:
        """Set the small image in the embed's top right corner.

        Parameters
        ----------
        url : str
            The image URL.

        Returns
        -------
        Embed
            This embed, so calls can be chained.
        """
        self.thumbnail = EmbedMedia(url=url)
        return self

    def add_field(self, name: str, value: str, *, inline: bool = False) -> Self:
        """Add a field to the end of the embed.

        Discord allows up to 25 fields per embed.

        Parameters
        ----------
        name : str
            The field's heading (up to 256 characters).
        value : str
            The field's text (up to 1024 characters).
        inline : bool, optional
            Whether the field can sit side by side with its neighbours. By
            default False.

        Returns
        -------
        Embed
            This embed, so calls can be chained.
        """
        self.fields.append(EmbedField(name=name, value=value, inline=inline))
        return self
