"""The :class:`Channel` model and the smaller objects attached to channels."""

from __future__ import annotations

import datetime
import enum
from dataclasses import field
from typing import TYPE_CHECKING, Any

from ..flags import Permissions
from .base import Model, Snowflake, model
from .user import User

if TYPE_CHECKING:
    # Only imported for type checkers: guild.py imports this module, so a
    # runtime import here would be circular. At runtime the parser finds
    # Member (and Message) through the model registry instead.
    from .guild import Member
    from .message import Message

__all__ = [
    "Channel",
    "ChannelType",
    "ForumTag",
    "PermissionOverwrite",
    "ThreadList",
    "ThreadMember",
    "ThreadMetadata",
]


class ChannelType(enum.IntEnum):
    """The kinds of channel Discord has.

    Compare :attr:`Channel.type` against these, e.g.
    ``channel.type == ChannelType.GUILD_TEXT``.

    See https://docs.discord.com/developers/resources/channel#channel-object-channel-types
    """

    #: A normal text channel in a server.
    GUILD_TEXT = 0
    #: A direct message between two users.
    DM = 1
    #: A voice channel in a server.
    GUILD_VOICE = 2
    #: A direct message between several users.
    GROUP_DM = 3
    #: A category that holds other channels.
    GUILD_CATEGORY = 4
    #: A channel other servers can follow.
    GUILD_ANNOUNCEMENT = 5
    #: A thread in an announcement channel.
    ANNOUNCEMENT_THREAD = 10
    #: A thread anyone in the parent channel can see.
    PUBLIC_THREAD = 11
    #: A thread only invited members (and moderators) can see.
    PRIVATE_THREAD = 12
    #: A stage channel for hosting events with an audience.
    GUILD_STAGE_VOICE = 13
    #: The channel in a hub listing its servers.
    GUILD_DIRECTORY = 14
    #: A channel that only contains threads (posts).
    GUILD_FORUM = 15
    #: Like a forum channel, but for media posts.
    GUILD_MEDIA = 16


# The channel types that are threads, used by Channel.is_thread.
_THREAD_TYPES = frozenset(
    {
        ChannelType.ANNOUNCEMENT_THREAD,
        ChannelType.PUBLIC_THREAD,
        ChannelType.PRIVATE_THREAD,
    }
)


@model
class PermissionOverwrite(Model):
    """A permission override for one role or member on a channel.

    Attributes
    ----------
    id : int
        The ID of the role or member it applies to.
    type : int
        0 if ``id`` is a role, 1 if it's a member.
    allow : Permissions
        Permissions explicitly granted (see :class:`~discord_limits.Permissions`).
    deny : Permissions
        Permissions explicitly denied.
    """

    id: Snowflake
    type: int
    allow: Permissions = Permissions(0)
    deny: Permissions = Permissions(0)


@model
class ThreadMetadata(Model):
    """Thread-specific settings, found on :attr:`Channel.thread_metadata`.

    Attributes
    ----------
    archived : bool
        Whether the thread is archived (closed).
    auto_archive_duration : int
        Minutes of inactivity before the thread archives itself: 60, 1440,
        4320 or 10080.
    archive_timestamp : datetime.datetime or None
        When the archived status last changed.
    locked : bool
        Whether only moderators can unarchive the thread.
    invitable : bool or None
        For private threads: whether non-moderators can add other people.
    create_timestamp : datetime.datetime or None
        When the thread was created. Only set for threads created after
        9 January 2022.
    """

    archived: bool = False
    auto_archive_duration: int = 0
    archive_timestamp: datetime.datetime | None = None
    locked: bool = False
    invitable: bool | None = None
    create_timestamp: datetime.datetime | None = None


@model
class ThreadMember(Model):
    """A user's membership of a thread.

    Attributes
    ----------
    id : int or None
        The thread's ID. Left out in some gateway events.
    user_id : int or None
        The user's ID. Left out in some gateway events.
    join_timestamp : datetime.datetime or None
        When the user last joined the thread.
    flags : int
        Notification settings, as a bitset.
    member : Member or None
        The user's server membership, if requested.
    """

    id: Snowflake | None = None
    user_id: Snowflake | None = None
    join_timestamp: datetime.datetime | None = None
    flags: int = 0
    member: Member | None = None


@model
class ForumTag(Model):
    """A tag that can be applied to posts in a forum or media channel.

    Attributes
    ----------
    id : int
        The tag's ID.
    name : str
        The tag's name.
    moderated : bool
        Whether only moderators can apply the tag.
    emoji_id : int or None
        The ID of the tag's custom emoji, if any.
    emoji_name : str or None
        The tag's Unicode emoji, if any.
    """

    id: Snowflake
    name: str
    moderated: bool = False
    emoji_id: Snowflake | None = None
    emoji_name: str | None = None


@model
class Channel(Model):
    """Any kind of channel, including DMs, categories, forums and threads.

    Discord uses one channel object for all of them, so which fields are set
    depends on :attr:`type`. Threads are channels with
    :attr:`thread_metadata` set.

    See https://docs.discord.com/developers/resources/channel#channel-object

    Attributes
    ----------
    id : int
        The channel's ID.
    type : ChannelType or int
        What kind of channel this is. A plain int if Discord sends a type
        this version of the library doesn't know.
    guild_id : int or None
        The server the channel is in. Missing on DMs and on channels inside
        some gateway events.
    position : int or None
        Sort position in the channel list.
    permission_overwrites : list of PermissionOverwrite
        Role and member permission overrides.
    name : str or None
        The channel's name. None for DMs.
    topic : str or None
        The channel topic, or the guidelines for a forum.
    nsfw : bool
        Whether the channel is age-restricted.
    last_message_id : int or None
        The latest message (or thread, for forums). May not point to a real
        message.
    bitrate : int or None
        Voice channel bitrate, in bits per second.
    user_limit : int or None
        Voice channel member limit. 0 means no limit.
    rate_limit_per_user : int
        Slowmode: seconds a user must wait between messages.
    recipients : list of User
        The other people in a DM.
    icon : str or None
        Group DM icon hash.
    owner_id : int or None
        The creator of a group DM or thread.
    application_id : int or None
        The application that created a group DM, if it was a bot.
    managed : bool
        Whether an application manages a group DM.
    parent_id : int or None
        The category for a server channel, or the parent channel for a
        thread.
    last_pin_timestamp : datetime.datetime or None
        When a message was last pinned.
    rtc_region : str or None
        Voice region override. None means automatic.
    video_quality_mode : int or None
        1 for auto, 2 for 720p.
    message_count : int or None
        Approximate number of messages in a thread.
    member_count : int or None
        Approximate number of members in a thread, capped at 50.
    thread_metadata : ThreadMetadata or None
        Thread-specific settings. Only set on threads.
    member : ThreadMember or None
        The current user's thread membership, if they've joined.
    default_auto_archive_duration : int or None
        Default auto-archive time, in minutes, for new threads.
    permissions : Permissions or None
        The invoking user's permissions here. Only set on channels in
        interactions.
    flags : int
        Channel flags, as a bitset.
    total_message_sent : int or None
        Number of messages ever sent in a thread. Unlike
        :attr:`message_count`, this doesn't go down when messages are
        deleted.
    available_tags : list of ForumTag
        The tags that can be used on posts in a forum or media channel.
    applied_tags : list of int
        IDs of the tags applied to a forum post.
    default_reaction_emoji : dict or None
        The default emoji for the react button on forum posts.
    default_thread_rate_limit_per_user : int or None
        The slowmode copied to new threads.
    default_sort_order : int or None
        Default sort order of forum posts.
    default_forum_layout : int or None
        Default layout of a forum channel.
    message : Message or None
        The first message of a thread just started in a forum or media
        channel. Only sent in the response to starting that thread.
    newly_created : bool or None
        Only set in the ``THREAD_CREATE`` gateway event: True when the
        thread was just created, rather than the bot being added to an
        existing private thread.
    """

    id: Snowflake
    type: ChannelType | int
    guild_id: Snowflake | None = None
    position: int | None = None
    permission_overwrites: list[PermissionOverwrite] = field(default_factory=list)
    name: str | None = None
    topic: str | None = None
    nsfw: bool = False
    last_message_id: Snowflake | None = None
    bitrate: int | None = None
    user_limit: int | None = None
    rate_limit_per_user: int = 0
    recipients: list[User] = field(default_factory=list)
    icon: str | None = None
    owner_id: Snowflake | None = None
    application_id: Snowflake | None = None
    managed: bool = False
    parent_id: Snowflake | None = None
    last_pin_timestamp: datetime.datetime | None = None
    rtc_region: str | None = None
    video_quality_mode: int | None = None
    message_count: int | None = None
    member_count: int | None = None
    thread_metadata: ThreadMetadata | None = None
    member: ThreadMember | None = None
    default_auto_archive_duration: int | None = None
    permissions: Permissions | None = None
    flags: int = 0
    total_message_sent: int | None = None
    available_tags: list[ForumTag] = field(default_factory=list)
    applied_tags: list[Snowflake] = field(default_factory=list)
    default_reaction_emoji: dict[str, Any] | None = None
    default_thread_rate_limit_per_user: int | None = None
    default_sort_order: int | None = None
    default_forum_layout: int | None = None
    message: Message | None = None
    # Only present in THREAD_CREATE; kept on Channel rather than a subclass
    # because THREAD_CREATE otherwise carries an ordinary channel object.
    newly_created: bool | None = None

    @property
    def mention(self) -> str:
        """A string that links to this channel in a message.

        Returns
        -------
        str
            For example ``"<#668872612134256647>"``.
        """
        return f"<#{self.id}>"

    @property
    def is_thread(self) -> bool:
        """Whether this channel is a thread.

        Returns
        -------
        bool
            True for announcement, public and private threads.
        """
        return self.type in _THREAD_TYPES


@model
class ThreadList(Model):
    """A list of threads, as returned by the thread listing endpoints.

    See https://docs.discord.com/developers/resources/channel#list-public-archived-threads-response-body

    Attributes
    ----------
    threads : list of Channel
        The threads.
    members : list of ThreadMember
        The current user's membership of each thread they have joined.
    has_more : bool
        Whether more threads can be fetched with the ``before`` parameter.
        Always False for a server's active threads.
    """

    threads: list[Channel] = field(default_factory=list)
    members: list[ThreadMember] = field(default_factory=list)
    has_more: bool = False
