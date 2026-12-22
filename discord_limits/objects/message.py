"""The :class:`Message` model and the objects attached to messages."""

from __future__ import annotations

import datetime
import enum
from dataclasses import field
from typing import Any

from .base import Model, Snowflake, model
from .channel import Channel
from .embed import Embed
from .emoji import Emoji
from .guild import Member
from .user import User

__all__ = [
    "Attachment",
    "Message",
    "MessagePin",
    "MessagePins",
    "MessageReference",
    "MessageType",
    "Reaction",
]


class MessageType(enum.IntEnum):
    """The kinds of message Discord has.

    Most messages are :attr:`DEFAULT` or :attr:`REPLY`. The rest are system
    messages, such as "X joined the server" or "X pinned a message".

    See https://discord.com/developers/docs/resources/message#message-object-message-types
    """

    #: A normal message.
    DEFAULT = 0
    RECIPIENT_ADD = 1
    RECIPIENT_REMOVE = 2
    CALL = 3
    CHANNEL_NAME_CHANGE = 4
    CHANNEL_ICON_CHANGE = 5
    #: "X pinned a message to this channel."
    CHANNEL_PINNED_MESSAGE = 6
    #: The system welcome message for a new member.
    USER_JOIN = 7
    GUILD_BOOST = 8
    GUILD_BOOST_TIER_1 = 9
    GUILD_BOOST_TIER_2 = 10
    GUILD_BOOST_TIER_3 = 11
    CHANNEL_FOLLOW_ADD = 12
    GUILD_DISCOVERY_DISQUALIFIED = 14
    GUILD_DISCOVERY_REQUALIFIED = 15
    GUILD_DISCOVERY_GRACE_PERIOD_INITIAL_WARNING = 16
    GUILD_DISCOVERY_GRACE_PERIOD_FINAL_WARNING = 17
    #: "X started a thread."
    THREAD_CREATED = 18
    #: A normal message that replies to another.
    REPLY = 19
    #: The response to a slash command.
    CHAT_INPUT_COMMAND = 20
    #: The first message in a thread, pointing at the message it started from.
    THREAD_STARTER_MESSAGE = 21
    GUILD_INVITE_REMINDER = 22
    #: The response to a right-click (context menu) command.
    CONTEXT_MENU_COMMAND = 23
    AUTO_MODERATION_ACTION = 24
    ROLE_SUBSCRIPTION_PURCHASE = 25
    INTERACTION_PREMIUM_UPSELL = 26
    STAGE_START = 27
    STAGE_END = 28
    STAGE_SPEAKER = 29
    STAGE_TOPIC = 31
    GUILD_APPLICATION_PREMIUM_SUBSCRIPTION = 32
    GUILD_INCIDENT_ALERT_MODE_ENABLED = 36
    GUILD_INCIDENT_ALERT_MODE_DISABLED = 37
    GUILD_INCIDENT_REPORT_RAID = 38
    GUILD_INCIDENT_REPORT_FALSE_ALARM = 39
    PURCHASE_NOTIFICATION = 44
    POLL_RESULT = 46


@model
class Attachment(Model):
    """A file attached to a message.

    Attributes
    ----------
    id : int
        The attachment's ID.
    filename : str
        The file's name.
    size : int
        The file's size in bytes.
    url : str
        Where to download the file. Signed URLs expire after a while.
    proxy_url : str
        Discord's proxied copy of the file.
    title : str or None
        The file's title.
    description : str or None
        Alt text for the file.
    content_type : str or None
        The file's MIME type, e.g. ``"image/png"``.
    height : int or None
        Height in pixels, for images and videos.
    width : int or None
        Width in pixels, for images and videos.
    ephemeral : bool
        Whether the file was sent in an ephemeral message and will be
        deleted.
    duration_secs : float or None
        Length of a voice message, in seconds.
    waveform : str or None
        Base64 encoded waveform of a voice message.
    flags : int
        Attachment flags, as a bitset.
    """

    id: Snowflake
    filename: str
    size: int = 0
    url: str = ""
    proxy_url: str = ""
    title: str | None = None
    description: str | None = None
    content_type: str | None = None
    height: int | None = None
    width: int | None = None
    ephemeral: bool = False
    duration_secs: float | None = None
    waveform: str | None = None
    flags: int = 0


@model
class Reaction(Model):
    """A summary of one emoji's reactions on a message.

    This is what's in :attr:`Message.reactions`. When someone adds a
    reaction, the gateway sends a :class:`MessageReactionAdd` event instead.

    Attributes
    ----------
    emoji : Emoji
        The emoji used.
    count : int
        Total reactions with this emoji, including super reactions.
    count_details : dict or None
        ``burst`` (super reactions) and ``normal`` counts.
    me : bool
        Whether the current user reacted with this emoji.
    me_burst : bool
        Whether the current user super-reacted with this emoji.
    burst_colors : list of str
        Hex colours used for the super reaction animation.
    """

    emoji: Emoji
    count: int = 0
    count_details: dict[str, int] | None = None
    me: bool = False
    me_burst: bool = False
    burst_colors: list[str] = field(default_factory=list)


@model
class MessageReference(Model):
    """A pointer to another message, used by replies and forwards.

    Also used when sending: pass ``MessageReference(message_id=...)`` (as a
    dict, via :meth:`~Model.to_dict`) to reply to a message.

    Attributes
    ----------
    type : int
        0 for a reply, 1 for a forward.
    message_id : int or None
        The message being pointed at.
    channel_id : int or None
        The channel that message is in.
    guild_id : int or None
        The server that message is in.
    fail_if_not_exists : bool or None
        When sending a reply: whether to fail if the message no longer
        exists, rather than sending as a normal message. Discord's default
        is True.
    """

    type: int = 0
    message_id: Snowflake | None = None
    channel_id: Snowflake | None = None
    guild_id: Snowflake | None = None
    fail_if_not_exists: bool | None = None


@model
class Message(Model):
    """A message in a channel.

    ``content``, ``embeds``, ``attachments`` and ``components`` are empty
    unless the bot has the ``MESSAGE_CONTENT`` intent, or the message
    mentions the bot, or it's a DM.

    See https://discord.com/developers/docs/resources/message#message-object

    Attributes
    ----------
    id : int
        The message's ID.
    channel_id : int
        The channel the message was sent in.
    author : User
        Who sent it. For webhook messages this is a fake user built from the
        webhook's name and avatar.
    timestamp : datetime.datetime
        When the message was sent.
    content : str
        The text of the message. Empty without the ``MESSAGE_CONTENT``
        intent.
    edited_timestamp : datetime.datetime or None
        When the message was last edited, or None if never.
    tts : bool
        Whether it was a text-to-speech message.
    mention_everyone : bool
        Whether it mentions ``@everyone`` or ``@here``.
    mentions : list of User
        Users mentioned in the message.
    mention_roles : list of int
        IDs of roles mentioned in the message.
    mention_channels : list of dict
        Channels mentioned, only for crossposted messages.
    attachments : list of Attachment
        Attached files.
    embeds : list of Embed
        Embeds, including link previews.
    reactions : list of Reaction
        A summary of the reactions on the message.
    nonce : str or int or None
        A value the sender chose, used to check a message was sent.
    pinned : bool
        Whether the message is pinned.
    webhook_id : int or None
        The webhook that sent the message, if one did.
    type : MessageType or int
        What kind of message this is. A plain int if Discord sends a type
        this version of the library doesn't know.
    activity : dict or None
        Rich Presence invite details.
    application : dict or None
        Partial application, sent with Rich Presence messages.
    application_id : int or None
        The application that sent an interaction response or webhook
        message.
    flags : int
        Message flags, as a bitset (for example ephemeral, or suppressed
        embeds).
    message_reference : MessageReference or None
        What the message replies to or forwards.
    message_snapshots : list of dict
        The content of a forwarded message.
    referenced_message : Message or None
        The message this one replies to. None if it was deleted, or
        not sent by Discord.
    interaction_metadata : dict or None
        Details of the interaction this message responds to.
    thread : Channel or None
        The thread started from this message, if any.
    components : list of dict
        Buttons, select menus and other components.
    sticker_items : list of dict
        Stickers sent with the message.
    position : int or None
        The message's position in a thread.
    role_subscription_data : dict or None
        Details for role subscription purchase messages.
    poll : dict or None
        The poll, if the message is one.
    call : dict or None
        Details of a DM call, for call messages.
    guild_id : int or None
        The server the message was sent in. Only on gateway
        ``MESSAGE_CREATE`` and ``MESSAGE_UPDATE`` events.
    member : Member or None
        The author's server membership, without its ``user``. Only on
        gateway ``MESSAGE_CREATE`` and ``MESSAGE_UPDATE`` events in a
        server.
    """

    id: Snowflake
    channel_id: Snowflake
    author: User
    timestamp: datetime.datetime
    content: str = ""
    edited_timestamp: datetime.datetime | None = None
    tts: bool = False
    mention_everyone: bool = False
    mentions: list[User] = field(default_factory=list)
    mention_roles: list[Snowflake] = field(default_factory=list)
    mention_channels: list[dict[str, Any]] = field(default_factory=list)
    attachments: list[Attachment] = field(default_factory=list)
    embeds: list[Embed] = field(default_factory=list)
    reactions: list[Reaction] = field(default_factory=list)
    nonce: str | int | None = None
    pinned: bool = False
    webhook_id: Snowflake | None = None
    type: MessageType | int = 0
    activity: dict[str, Any] | None = None
    application: dict[str, Any] | None = None
    application_id: Snowflake | None = None
    flags: int = 0
    message_reference: MessageReference | None = None
    message_snapshots: list[dict[str, Any]] = field(default_factory=list)
    referenced_message: Message | None = None
    interaction_metadata: dict[str, Any] | None = None
    thread: Channel | None = None
    components: list[dict[str, Any]] = field(default_factory=list)
    sticker_items: list[dict[str, Any]] = field(default_factory=list)
    position: int | None = None
    role_subscription_data: dict[str, Any] | None = None
    poll: dict[str, Any] | None = None
    call: dict[str, Any] | None = None

    # Only on gateway MESSAGE_CREATE / MESSAGE_UPDATE events.
    guild_id: Snowflake | None = None
    member: Member | None = None

    @property
    def jump_url(self) -> str:
        """A link that opens the message in Discord.

        Returns
        -------
        str
            For example
            ``"https://discord.com/channels/<guild>/<channel>/<message>"``.
            Uses ``@me`` in place of the server for DMs, or when
            :attr:`guild_id` wasn't sent.
        """
        guild = self.guild_id if self.guild_id is not None else "@me"
        return f"https://discord.com/channels/{guild}/{self.channel_id}/{self.id}"

    @property
    def is_reply(self) -> bool:
        """Whether the message is a reply to another message.

        Returns
        -------
        bool
            True if :attr:`message_reference` points at a message as a reply
            (not a forward).
        """
        ref = self.message_reference
        return ref is not None and ref.type == 0 and ref.message_id is not None


@model
class MessagePin(Model):
    """A pinned message and when it was pinned.

    See https://discord.com/developers/docs/resources/message#message-pin-object

    Attributes
    ----------
    pinned_at : datetime.datetime
        When the message was pinned.
    message : Message
        The pinned message.
    """

    pinned_at: datetime.datetime
    message: Message


@model
class MessagePins(Model):
    """A page of a channel's pinned messages, newest pin first.

    See https://discord.com/developers/docs/resources/message#get-channel-pins

    Attributes
    ----------
    items : list of MessagePin
        The pins on this page.
    has_more : bool
        Whether there are older pins. Pass the last item's
        :attr:`MessagePin.pinned_at` as ``before`` to get them.
    """

    items: list[MessagePin] = field(default_factory=list)
    has_more: bool = False
