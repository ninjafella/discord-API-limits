"""Bit flags for gateway intents and permissions.

Both are :class:`enum.IntFlag` classes, so they behave like ``int`` and can
be combined with ``|``, tested with ``in`` and removed with ``& ~``:

>>> perms = Permissions.SEND_MESSAGES | Permissions.EMBED_LINKS
>>> Permissions.SEND_MESSAGES in perms
True
>>> perms & ~Permissions.EMBED_LINKS
<Permissions.SEND_MESSAGES: 2048>

Bits Discord adds after this version of the library are kept rather than
dropped, so a value read from Discord and sent back is never changed.
"""

from __future__ import annotations

import enum
from functools import reduce
from operator import or_

__all__ = ["Intents", "Permissions"]


def _invert_keeping_unknown(value: int) -> int:
    """Flip every bit of a flag value, including bits the library doesn't name.

    :class:`enum.IntFlag` normally inverts only the members it knows about,
    so ``perms & ~Permissions.SEND_MESSAGES`` would silently drop any bit
    Discord added after this release. Inverting against a mask at least 64
    bits wide (Discord's bitsets fit in 64 bits today) keeps those bits.

    Parameters
    ----------
    value : int
        The flag value to invert.

    Returns
    -------
    int
        ``~value``, limited to a non-negative number of at least 64 bits.
    """
    # Grow the mask if a value is ever wider than 64 bits, so no bit is lost.
    width = max(64, value.bit_length())
    return ~value & ((1 << width) - 1)


class Intents(enum.IntFlag):
    """Which gateway events a bot wants to receive.

    Pass the combined value when identifying with the gateway. Intents
    marked *privileged* must also be switched on for the bot in the
    Developer Portal, and bots in 100 or more servers need Discord's
    approval to use them.

    See https://discord.com/developers/docs/events/gateway#list-of-intents

    Examples
    --------
    >>> intents = Intents.default() | Intents.MESSAGE_CONTENT
    >>> Intents.GUILD_PRESENCES in intents
    False
    """

    GUILDS = 1 << 0
    #: Privileged. Member join, update and leave events.
    GUILD_MEMBERS = 1 << 1
    #: Bans, unbans and audit log entry events. Was called GUILD_BANS.
    GUILD_MODERATION = 1 << 2
    #: Emoji, sticker and soundboard updates. Was GUILD_EMOJIS_AND_STICKERS.
    GUILD_EXPRESSIONS = 1 << 3
    GUILD_INTEGRATIONS = 1 << 4
    GUILD_WEBHOOKS = 1 << 5
    GUILD_INVITES = 1 << 6
    GUILD_VOICE_STATES = 1 << 7
    #: Privileged. Presence (status and activity) updates.
    GUILD_PRESENCES = 1 << 8
    GUILD_MESSAGES = 1 << 9
    GUILD_MESSAGE_REACTIONS = 1 << 10
    GUILD_MESSAGE_TYPING = 1 << 11
    DIRECT_MESSAGES = 1 << 12
    DIRECT_MESSAGE_REACTIONS = 1 << 13
    DIRECT_MESSAGE_TYPING = 1 << 14
    #: Privileged. Without it, message content, embeds, attachments and
    #: components are empty, except in DMs, messages that mention the bot
    #: and the bot's own messages.
    MESSAGE_CONTENT = 1 << 15
    GUILD_SCHEDULED_EVENTS = 1 << 16
    AUTO_MODERATION_CONFIGURATION = 1 << 20
    AUTO_MODERATION_EXECUTION = 1 << 21
    GUILD_MESSAGE_POLLS = 1 << 24
    DIRECT_MESSAGE_POLLS = 1 << 25

    def __invert__(self) -> Intents:
        """Flip every bit, keeping bits this library doesn't know about.

        Returns
        -------
        Intents
            The inverse, so ``value & ~flag`` removes only ``flag``.
        """
        return type(self)(_invert_keeping_unknown(int(self)))

    @classmethod
    def all(cls) -> Intents:
        """Every intent, including the privileged ones.

        Returns
        -------
        Intents
            All the intents this version of the library knows.
        """
        return reduce(or_, cls, cls(0))

    @classmethod
    def privileged(cls) -> Intents:
        """The intents that must be enabled in the Developer Portal.

        Returns
        -------
        Intents
            ``GUILD_MEMBERS | GUILD_PRESENCES | MESSAGE_CONTENT``.
        """
        return cls.GUILD_MEMBERS | cls.GUILD_PRESENCES | cls.MESSAGE_CONTENT

    @classmethod
    def default(cls) -> Intents:
        """Every intent that isn't privileged.

        A sensible starting point: it works without any Developer Portal
        settings. Add privileged intents to it as needed.

        Returns
        -------
        Intents
            :meth:`all` without :meth:`privileged`.
        """
        return cls.all() & ~cls.privileged()


class Permissions(enum.IntFlag):
    """What a member, role or overwrite is allowed to do.

    Discord sends permissions as strings of digits. The models turn them
    into ``Permissions`` and the client turns them back into strings when
    sending, so you can pass ``Permissions`` to any endpoint method.

    Names follow Discord's API, which sometimes differ from the app:
    ``MANAGE_ROLES`` is "Manage Permissions" on a channel, ``USE_VAD`` is
    "Use Voice Activity" and ``MODERATE_MEMBERS`` is "Timeout Members".

    See https://discord.com/developers/docs/topics/permissions#permissions-bitwise-permission-flags

    Examples
    --------
    >>> perms = Permissions(int("2048"))
    >>> perms
    <Permissions.SEND_MESSAGES: 2048>
    >>> Permissions.ADMINISTRATOR in perms
    False
    """

    CREATE_INSTANT_INVITE = 1 << 0
    KICK_MEMBERS = 1 << 1
    BAN_MEMBERS = 1 << 2
    #: Every permission, and bypasses every channel overwrite.
    ADMINISTRATOR = 1 << 3
    MANAGE_CHANNELS = 1 << 4
    MANAGE_GUILD = 1 << 5
    ADD_REACTIONS = 1 << 6
    VIEW_AUDIT_LOG = 1 << 7
    PRIORITY_SPEAKER = 1 << 8
    STREAM = 1 << 9
    VIEW_CHANNEL = 1 << 10
    SEND_MESSAGES = 1 << 11
    SEND_TTS_MESSAGES = 1 << 12
    MANAGE_MESSAGES = 1 << 13
    EMBED_LINKS = 1 << 14
    ATTACH_FILES = 1 << 15
    READ_MESSAGE_HISTORY = 1 << 16
    MENTION_EVERYONE = 1 << 17
    USE_EXTERNAL_EMOJIS = 1 << 18
    VIEW_GUILD_INSIGHTS = 1 << 19
    CONNECT = 1 << 20
    SPEAK = 1 << 21
    MUTE_MEMBERS = 1 << 22
    DEAFEN_MEMBERS = 1 << 23
    MOVE_MEMBERS = 1 << 24
    USE_VAD = 1 << 25
    CHANGE_NICKNAME = 1 << 26
    MANAGE_NICKNAMES = 1 << 27
    MANAGE_ROLES = 1 << 28
    MANAGE_WEBHOOKS = 1 << 29
    MANAGE_GUILD_EXPRESSIONS = 1 << 30
    USE_APPLICATION_COMMANDS = 1 << 31
    REQUEST_TO_SPEAK = 1 << 32
    MANAGE_EVENTS = 1 << 33
    MANAGE_THREADS = 1 << 34
    CREATE_PUBLIC_THREADS = 1 << 35
    CREATE_PRIVATE_THREADS = 1 << 36
    USE_EXTERNAL_STICKERS = 1 << 37
    SEND_MESSAGES_IN_THREADS = 1 << 38
    USE_EMBEDDED_ACTIVITIES = 1 << 39
    MODERATE_MEMBERS = 1 << 40
    VIEW_CREATOR_MONETIZATION_ANALYTICS = 1 << 41
    USE_SOUNDBOARD = 1 << 42
    CREATE_GUILD_EXPRESSIONS = 1 << 43
    CREATE_EVENTS = 1 << 44
    USE_EXTERNAL_SOUNDS = 1 << 45
    SEND_VOICE_MESSAGES = 1 << 46
    # Bit 47 isn't used.
    SET_VOICE_CHANNEL_STATUS = 1 << 48
    SEND_POLLS = 1 << 49
    USE_EXTERNAL_APPS = 1 << 50
    PIN_MESSAGES = 1 << 51
    BYPASS_SLOWMODE = 1 << 52

    def __invert__(self) -> Permissions:
        """Flip every bit, keeping bits this library doesn't know about.

        Returns
        -------
        Permissions
            The inverse, so ``value & ~flag`` removes only ``flag``.
        """
        return type(self)(_invert_keeping_unknown(int(self)))

    @classmethod
    def all(cls) -> Permissions:
        """Every permission.

        Returns
        -------
        Permissions
            All the permissions this version of the library knows. This is
            what a server owner or an administrator has.
        """
        return reduce(or_, cls, cls(0))

    @classmethod
    def none(cls) -> Permissions:
        """No permissions.

        Returns
        -------
        Permissions
            ``Permissions(0)``.
        """
        return cls(0)

    @classmethod
    def requiring_2fa(cls) -> Permissions:
        """The permissions that need two-factor authentication.

        If a server requires 2FA for moderation, members (bots included,
        through their owner's account) need 2FA enabled to use these.

        Returns
        -------
        Permissions
            The permissions Discord marks as needing 2FA.
        """
        return (
            cls.KICK_MEMBERS
            | cls.BAN_MEMBERS
            | cls.ADMINISTRATOR
            | cls.MANAGE_CHANNELS
            | cls.MANAGE_GUILD
            | cls.MANAGE_MESSAGES
            | cls.MANAGE_ROLES
            | cls.MANAGE_WEBHOOKS
            | cls.MANAGE_GUILD_EXPRESSIONS
            | cls.MANAGE_THREADS
            | cls.VIEW_CREATOR_MONETIZATION_ANALYTICS
        )
