"""The :class:`User` model."""

from __future__ import annotations

from dataclasses import field
from typing import Any

from .base import Model, Snowflake, model

__all__ = ["Connection", "User"]

# Base URL for avatars, icons and other images. Shared with guild.py.
CDN = "https://cdn.discordapp.com"


@model
class User(Model):
    """A Discord user (or bot account).

    See https://discord.com/developers/docs/resources/user#user-object

    Attributes
    ----------
    id : int
        The user's ID.
    username : str
        The user's unique username.
    discriminator : str
        The old four-digit tag. ``"0"`` for everyone on the new username
        system, which is nearly everyone except some bots.
    global_name : str or None
        The display name the user has chosen, if any. See
        :attr:`display_name`.
    avatar : str or None
        The avatar hash. Use :attr:`avatar_url` for a usable URL.
    bot : bool
        Whether the account is a bot.
    system : bool
        Whether the account is an official Discord system user.
    mfa_enabled : bool or None
        Whether the user has two-factor authentication on.
    banner : str or None
        The profile banner hash.
    accent_color : int or None
        The profile banner colour as an integer, if no banner image is set.
    locale : str or None
        The user's chosen language, e.g. ``"en-GB"``.
    verified : bool or None
        Whether the email address is verified. Requires the ``email`` OAuth2
        scope.
    email : str or None
        The user's email address. Requires the ``email`` OAuth2 scope.
    flags : int or None
        Account flags as a bitset.
    premium_type : int or None
        The Nitro tier: 0 none, 1 Classic, 2 Nitro, 3 Basic.
    public_flags : int or None
        Badges shown on the profile, as a bitset.
    avatar_decoration_data : dict or None
        The avatar decoration, if any.
    """

    id: Snowflake
    username: str
    discriminator: str = "0"
    global_name: str | None = None
    avatar: str | None = None
    bot: bool = False
    system: bool = False
    mfa_enabled: bool | None = None
    banner: str | None = None
    accent_color: int | None = None
    locale: str | None = None
    verified: bool | None = None
    email: str | None = None
    flags: int | None = None
    premium_type: int | None = None
    public_flags: int | None = None
    avatar_decoration_data: dict[str, Any] | None = None

    @property
    def mention(self) -> str:
        """A string that mentions (pings) this user in a message.

        Returns
        -------
        str
            For example ``"<@80351110224678912>"``.
        """
        return f"<@{self.id}>"

    @property
    def display_name(self) -> str:
        """The name Discord shows for this user outside of a server.

        Returns
        -------
        str
            :attr:`global_name` if set, otherwise :attr:`username`. Use
            :attr:`Member.display_name` inside a server, since that also
            takes nicknames into account.
        """
        return self.global_name or self.username

    @property
    def avatar_url(self) -> str:
        """The URL of the user's avatar.

        Returns
        -------
        str
            A ``.gif`` URL for animated avatars, ``.png`` otherwise. Falls
            back to :attr:`default_avatar_url` if no avatar is set.
        """
        if self.avatar:
            # Animated avatar hashes start with "a_".
            ext = "gif" if self.avatar.startswith("a_") else "png"
            return f"{CDN}/avatars/{self.id}/{self.avatar}.{ext}"
        return self.default_avatar_url

    @property
    def default_avatar_url(self) -> str:
        """The URL of the default avatar Discord shows when none is set.

        Returns
        -------
        str
            One of Discord's six coloured default avatars.
        """
        if self.discriminator in ("", "0"):
            # New username system: the index comes from the user ID.
            index = (self.id >> 22) % 6
        else:
            # Legacy accounts: the index comes from the discriminator.
            try:
                index = int(self.discriminator) % 5
            except ValueError:
                index = 0
        return f"{CDN}/embed/avatars/{index}.png"

    def __str__(self) -> str:
        """Return the user's display name.

        Returns
        -------
        str
            Same as :attr:`display_name`.
        """
        return self.display_name


@model
class Connection(Model):
    """An account the user has linked to Discord, such as Steam or GitHub.

    Needs an OAuth2 token with the ``connections`` scope.

    See https://discord.com/developers/docs/resources/user#connection-object

    Attributes
    ----------
    id : str
        The account's ID on the other service. Not a Discord snowflake.
    name : str
        The account's username on the other service.
    type : str
        The service, such as ``"steam"`` or ``"github"``.
    revoked : bool
        Whether the connection has been revoked.
    integrations : list of dict
        (Partial) server integrations that use this connection.
    verified : bool
        Whether the connection is verified.
    friend_sync : bool
        Whether friend sync is on.
    show_activity : bool
        Whether activity from the service is shown in presence updates.
    two_way_link : bool
        Whether the service also has a link back to the Discord account.
    visibility : int
        0 visible only to the user, 1 visible to everyone.
    """

    id: str
    name: str = ""
    type: str = ""
    revoked: bool = False
    integrations: list[dict[str, Any]] = field(default_factory=list)
    verified: bool = False
    friend_sync: bool = False
    show_activity: bool = False
    two_way_link: bool = False
    visibility: int = 0
