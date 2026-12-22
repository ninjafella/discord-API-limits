"""Models for gateway event payloads that aren't ordinary API objects.

Most gateway events carry a normal object, such as a :class:`Message` for
``MESSAGE_CREATE``. The events here carry something else: just the IDs of a
deleted message, or a role together with the server it belongs to.
"""

from __future__ import annotations

import datetime
from dataclasses import field
from typing import Any

from .audit_log import AuditLogEntry
from .auto_moderation import AutoModerationAction
from .base import Model, Snowflake, model
from .channel import Channel, ChannelType, ThreadMember
from .emoji import Emoji
from .guild import Member, Role
from .user import User

__all__ = [
    "AutoModerationActionExecution",
    "ChannelPinsUpdate",
    "GuildAuditLogEntryCreate",
    "GuildBan",
    "GuildMemberRemove",
    "GuildMembersChunk",
    "GuildRoleDelete",
    "GuildRoleEvent",
    "InviteCreate",
    "InviteDelete",
    "MessageDelete",
    "MessageDeleteBulk",
    "MessageReactionRemoveAll",
    "MessageReactionRemoveEmoji",
    "PartialApplication",
    "PresenceUpdate",
    "RateLimited",
    "Ready",
    "ThreadDelete",
    "ThreadListSync",
    "ThreadMemberUpdate",
    "ThreadMembersUpdate",
    "TypingStart",
    "UnavailableGuild",
    "VoiceServerUpdate",
    "VoiceState",
]


# --------------------------------------------------------------------------- #
#   Connection events
# --------------------------------------------------------------------------- #


@model
class UnavailableGuild(Model):
    """A server the bot is in but hasn't received the details of yet.

    ``READY`` lists every server like this, and a ``GUILD_CREATE`` follows
    for each one as it becomes available. ``GUILD_DELETE`` also sends one,
    when the bot leaves a server or the server has an outage, and so does a
    ``GUILD_CREATE`` for a server that is still unavailable.

    See https://docs.discord.com/developers/resources/guild#unavailable-guild-object

    Attributes
    ----------
    id : int
        The server's ID.
    unavailable : bool
        True during an outage. In ``GUILD_DELETE``, missing (False) means the
        bot was removed from the server.
    """

    id: Snowflake
    unavailable: bool = False


@model
class PartialApplication(Model):
    """The small slice of the bot's application sent in ``READY``.

    See https://docs.discord.com/developers/events/gateway-events#ready

    Attributes
    ----------
    id : int
        The application's ID.
    flags : int
        Application flags, as a bitset.
    """

    id: Snowflake
    flags: int = 0


@model
class Ready(Model):
    """The ``READY`` event: the connection is set up and the session started.

    See https://docs.discord.com/developers/events/gateway-events#ready

    Attributes
    ----------
    v : int
        The API version.
    user : User
        The bot's own user.
    guilds : list of UnavailableGuild
        The servers the bot is in. Their details arrive in ``GUILD_CREATE``.
    session_id : str
        The session ID, used to resume.
    resume_gateway_url : str
        The URL to reconnect to when resuming.
    shard : list of int or None
        ``[shard_id, num_shards]`` if the connection is sharded.
    application : PartialApplication
        The application's ``id`` and ``flags``.
    """

    # Everything Discord always sends is required, so a malformed READY is
    # handed over as the raw dict rather than a model full of made-up values
    # (an empty resume_gateway_url, say, would silently break resuming).
    v: int
    user: User
    guilds: list[UnavailableGuild] = field(default_factory=list)
    session_id: str
    resume_gateway_url: str
    shard: list[int] | None = None
    application: PartialApplication


@model
class RateLimited(Model):
    """The ``RATE_LIMITED`` event: a gateway request was rate limited.

    Currently only sent for ``REQUEST_GUILD_MEMBERS`` (opcode 8).

    See https://docs.discord.com/developers/events/gateway-events#rate-limited

    Attributes
    ----------
    opcode : int
        The opcode of the request that was limited.
    retry_after : float
        Seconds to wait before trying again.
    meta : dict
        Details of the limited request. For opcode 8: ``guild_id`` and
        ``nonce``.
    """

    opcode: int
    retry_after: float
    meta: dict[str, Any] = field(default_factory=dict)


# --------------------------------------------------------------------------- #
#   Server events
# --------------------------------------------------------------------------- #


@model
class GuildAuditLogEntryCreate(AuditLogEntry):
    """The ``GUILD_AUDIT_LOG_ENTRY_CREATE`` event: a new audit log entry.

    An ordinary :class:`AuditLogEntry` with the server's ID added. Needs the
    ``GUILD_MODERATION`` intent and the ``VIEW_AUDIT_LOG`` permission.

    See https://docs.discord.com/developers/events/gateway-events#guild-audit-log-entry-create

    Attributes
    ----------
    guild_id : int
        The server the entry was recorded in.
    """

    # Models are keyword-only dataclasses, so a required field may follow
    # the parent's fields that have defaults; subclassing just works.
    guild_id: Snowflake


@model
class GuildMemberRemove(Model):
    """The ``GUILD_MEMBER_REMOVE`` event: someone left or was removed.

    Attributes
    ----------
    guild_id : int
        The server they left.
    user : User
        The user who left.
    """

    guild_id: Snowflake
    user: User


@model
class PresenceUpdate(Model):
    """The ``PRESENCE_UPDATE`` event: a member's status or activity changed.

    Needs the privileged ``GUILD_PRESENCES`` intent. The same object is
    used for the presences in :class:`GuildMembersChunk` and in
    ``GUILD_CREATE``, where ``guild_id`` is left out.

    See https://docs.discord.com/developers/events/gateway-events#presence-update

    Attributes
    ----------
    user : dict
        The user, as a partial object. Only ``id`` is guaranteed; other
        fields are only sent when they changed.
    guild_id : int or None
        The server the presence is for.
    status : str
        ``"online"``, ``"idle"``, ``"dnd"`` or ``"offline"``.
    activities : list of dict
        The user's current activities, as Discord's activity objects.
    client_status : dict
        The status on each platform, keyed by ``"desktop"``, ``"mobile"``
        and ``"web"``. Platforms the user isn't on are left out.
    """

    # A dict rather than User: the user here is partial (often only an id),
    # while User requires a username.
    user: dict[str, Any]
    guild_id: Snowflake | None = None
    status: str = "offline"
    activities: list[dict[str, Any]] = field(default_factory=list)
    client_status: dict[str, str] = field(default_factory=dict)


@model
class GuildMembersChunk(Model):
    """The ``GUILD_MEMBERS_CHUNK`` event: one batch of members.

    Sent in reply to ``Gateway.request_guild_members``. Big servers are
    split across several chunks; ``chunk_index`` counts up to
    ``chunk_count - 1``.

    See https://docs.discord.com/developers/events/gateway-events#guild-members-chunk

    Attributes
    ----------
    guild_id : int
        The server the members are in.
    members : list of Member
        The members in this chunk.
    chunk_index : int
        This chunk's position, starting at 0.
    chunk_count : int
        How many chunks the reply is split into.
    not_found : list of int
        IDs asked for in ``user_ids`` that aren't members.
    presences : list of PresenceUpdate
        The members' presences, if ``presences`` was requested.
    nonce : str or None
        The nonce sent with the request, to match the reply to it.
    """

    guild_id: Snowflake
    members: list[Member] = field(default_factory=list)
    chunk_index: int
    chunk_count: int
    not_found: list[Snowflake] = field(default_factory=list)
    presences: list[PresenceUpdate] = field(default_factory=list)
    nonce: str | None = None


@model
class GuildBan(Model):
    """The ``GUILD_BAN_ADD`` and ``GUILD_BAN_REMOVE`` events.

    Attributes
    ----------
    guild_id : int
        The server.
    user : User
        The user who was banned or unbanned.
    """

    guild_id: Snowflake
    user: User


@model
class GuildRoleEvent(Model):
    """The ``GUILD_ROLE_CREATE`` and ``GUILD_ROLE_UPDATE`` events.

    Attributes
    ----------
    guild_id : int
        The server the role is in.
    role : Role
        The new or updated role.
    """

    guild_id: Snowflake
    role: Role


@model
class GuildRoleDelete(Model):
    """The ``GUILD_ROLE_DELETE`` event.

    Attributes
    ----------
    guild_id : int
        The server the role was in.
    role_id : int
        The deleted role's ID.
    """

    guild_id: Snowflake
    role_id: Snowflake


@model
class InviteCreate(Model):
    """The ``INVITE_CREATE`` event: an invite was made.

    Needs the ``GUILD_INVITES`` intent and the ``MANAGE_CHANNELS``
    permission.

    See https://docs.discord.com/developers/events/gateway-events#invite-create

    Attributes
    ----------
    channel_id : int
        The channel the invite leads to.
    code : str
        The invite code.
    created_at : datetime.datetime
        When the invite was made.
    guild_id : int or None
        The server the invite is for.
    inviter : User or None
        Who made the invite.
    max_age : int
        How long it lasts, in seconds. 0 means forever.
    max_uses : int
        How many uses are allowed. 0 means no limit.
    target_type : int or None
        For voice channel invites: 1 to watch a stream, 2 to open an
        embedded application.
    target_user : User or None
        Whose stream the invite is for.
    target_application : dict or None
        The (partial) embedded application the invite is for.
    temporary : bool
        Whether members who join with it are kicked when they go offline,
        unless they've been given a role.
    uses : int
        How many times it has been used. Always 0 for a new invite.
    expires_at : datetime.datetime or None
        When the invite expires. None if it never does.
    """

    channel_id: Snowflake
    code: str
    created_at: datetime.datetime
    guild_id: Snowflake | None = None
    inviter: User | None = None
    # Documented as always sent, but defaulted so a trimmed payload still
    # parses rather than falling back to a dict.
    max_age: int = 0
    max_uses: int = 0
    target_type: int | None = None
    target_user: User | None = None
    target_application: dict[str, Any] | None = None
    temporary: bool = False
    uses: int = 0
    expires_at: datetime.datetime | None = None


@model
class InviteDelete(Model):
    """The ``INVITE_DELETE`` event: an invite was deleted.

    See https://docs.discord.com/developers/events/gateway-events#invite-delete

    Attributes
    ----------
    channel_id : int
        The channel the invite led to.
    guild_id : int or None
        The server the invite was for.
    code : str
        The invite code.
    """

    channel_id: Snowflake
    guild_id: Snowflake | None = None
    code: str


@model
class AutoModerationActionExecution(Model):
    """The ``AUTO_MODERATION_ACTION_EXECUTION`` event: AutoMod took action.

    Needs the ``AUTO_MODERATION_EXECUTION`` intent and the ``MANAGE_GUILD``
    permission. ``content`` and ``matched_content`` also need the
    ``MESSAGE_CONTENT`` intent.

    See https://docs.discord.com/developers/events/gateway-events#auto-moderation-action-execution

    Attributes
    ----------
    guild_id : int
        The server it happened in.
    action : AutoModerationAction
        What AutoMod did.
    rule_id : int
        The rule that was triggered.
    rule_trigger_type : int
        The rule's trigger type, as in :attr:`AutoModerationRule.trigger_type`.
    user_id : int
        The user whose message or profile triggered the rule.
    channel_id : int or None
        The channel the message was sent in.
    message_id : int or None
        The message that triggered the rule. None if it was blocked.
    alert_system_message_id : int or None
        The alert message AutoMod posted, for alert actions.
    content : str
        The content that triggered the rule. Empty without the
        ``MESSAGE_CONTENT`` intent.
    matched_keyword : str or None
        The keyword or pattern that matched.
    matched_content : str or None
        The part of ``content`` that matched.
    """

    guild_id: Snowflake
    action: AutoModerationAction
    rule_id: Snowflake
    rule_trigger_type: int
    user_id: Snowflake
    channel_id: Snowflake | None = None
    message_id: Snowflake | None = None
    alert_system_message_id: Snowflake | None = None
    content: str = ""
    matched_keyword: str | None = None
    matched_content: str | None = None


# --------------------------------------------------------------------------- #
#   Channel and thread events
# --------------------------------------------------------------------------- #


@model
class ChannelPinsUpdate(Model):
    """The ``CHANNEL_PINS_UPDATE`` event: a message was pinned or unpinned.

    Not sent when a pinned message is deleted.

    See https://docs.discord.com/developers/events/gateway-events#channel-pins-update

    Attributes
    ----------
    guild_id : int or None
        The server, if the channel is in one.
    channel_id : int
        The channel.
    last_pin_timestamp : datetime.datetime or None
        When the most recent pin was made. None if nothing is pinned.
    """

    guild_id: Snowflake | None = None
    channel_id: Snowflake
    last_pin_timestamp: datetime.datetime | None = None


@model
class ThreadDelete(Model):
    """The ``THREAD_DELETE`` event: a thread was deleted.

    Only these few fields are sent, not a full :class:`Channel`.

    See https://docs.discord.com/developers/events/gateway-events#thread-delete

    Attributes
    ----------
    id : int
        The deleted thread's ID.
    guild_id : int
        The server it was in.
    parent_id : int or None
        The channel it was started in.
    type : ChannelType or int
        What kind of thread it was.
    """

    id: Snowflake
    guild_id: Snowflake
    parent_id: Snowflake | None = None
    type: ChannelType | int


@model
class ThreadListSync(Model):
    """The ``THREAD_LIST_SYNC`` event: the active threads the bot can see.

    Sent when the bot gains access to a channel.

    See https://docs.discord.com/developers/events/gateway-events#thread-list-sync

    Attributes
    ----------
    guild_id : int
        The server.
    channel_ids : list of int
        The parent channels being synced. Empty means the whole server.
    threads : list of Channel
        All active threads in those channels that the bot can see.
    members : list of ThreadMember
        The bot's own membership of each of those threads it has joined.
    """

    guild_id: Snowflake
    channel_ids: list[Snowflake] = field(default_factory=list)
    threads: list[Channel] = field(default_factory=list)
    members: list[ThreadMember] = field(default_factory=list)


@model
class ThreadMemberUpdate(ThreadMember):
    """The ``THREAD_MEMBER_UPDATE`` event: the bot's thread membership changed.

    An ordinary :class:`ThreadMember` with the server's ID added.

    See https://docs.discord.com/developers/events/gateway-events#thread-member-update

    Attributes
    ----------
    guild_id : int
        The server the thread is in.
    """

    guild_id: Snowflake


@model
class ThreadMembersUpdate(Model):
    """The ``THREAD_MEMBERS_UPDATE`` event: people joined or left a thread.

    Without the ``GUILD_MEMBERS`` intent this is only sent for changes
    involving the bot itself.

    See https://docs.discord.com/developers/events/gateway-events#thread-members-update

    Attributes
    ----------
    id : int
        The thread's ID.
    guild_id : int
        The server it's in.
    member_count : int
        Approximate number of members in the thread, capped at 50.
    added_members : list of ThreadMember
        Who joined, with their ``member`` filled in.
    removed_member_ids : list of int
        The IDs of who left.
    """

    id: Snowflake
    guild_id: Snowflake
    member_count: int = 0
    added_members: list[ThreadMember] = field(default_factory=list)
    removed_member_ids: list[Snowflake] = field(default_factory=list)


@model
class TypingStart(Model):
    """The ``TYPING_START`` event: someone started typing.

    See https://docs.discord.com/developers/events/gateway-events#typing-start

    Attributes
    ----------
    channel_id : int
        The channel they're typing in.
    guild_id : int or None
        The server, if the channel is in one.
    user_id : int
        Who is typing.
    timestamp : int
        When they started, in Unix time (seconds). See :attr:`started_at`.
    member : Member or None
        The typing member, if in a server.
    """

    channel_id: Snowflake
    guild_id: Snowflake | None = None
    user_id: Snowflake
    # Unix seconds rather than an ISO string like most timestamps, so it
    # stays an int; started_at gives the datetime.
    timestamp: int
    member: Member | None = None

    @property
    def started_at(self) -> datetime.datetime:
        """When the user started typing, as a datetime.

        Returns
        -------
        datetime.datetime
            :attr:`timestamp` converted to an aware UTC datetime.
        """
        return datetime.datetime.fromtimestamp(self.timestamp, datetime.timezone.utc)


# --------------------------------------------------------------------------- #
#   Message events
# --------------------------------------------------------------------------- #


@model
class MessageDelete(Model):
    """The ``MESSAGE_DELETE`` event.

    Only the IDs are sent. Keep your own cache of messages if you need to
    know what a deleted message said.

    Attributes
    ----------
    id : int
        The deleted message's ID.
    channel_id : int
        The channel it was in.
    guild_id : int or None
        The server it was in. None in DMs.
    """

    id: Snowflake
    channel_id: Snowflake
    guild_id: Snowflake | None = None


@model
class MessageDeleteBulk(Model):
    """The ``MESSAGE_DELETE_BULK`` event, sent when messages are bulk deleted.

    Attributes
    ----------
    ids : list of int
        The deleted messages' IDs.
    channel_id : int
        The channel they were in.
    guild_id : int or None
        The server they were in.
    """

    ids: list[Snowflake] = field(default_factory=list)
    channel_id: Snowflake
    guild_id: Snowflake | None = None


@model
class MessageReactionRemoveAll(Model):
    """The ``MESSAGE_REACTION_REMOVE_ALL`` event: every reaction was cleared.

    See https://docs.discord.com/developers/events/gateway-events#message-reaction-remove-all

    Attributes
    ----------
    channel_id : int
        The channel the message is in.
    message_id : int
        The message.
    guild_id : int or None
        The server, if the message is in one.
    """

    channel_id: Snowflake
    message_id: Snowflake
    guild_id: Snowflake | None = None


@model
class MessageReactionRemoveEmoji(Model):
    """The ``MESSAGE_REACTION_REMOVE_EMOJI`` event: one emoji's reactions went.

    See https://docs.discord.com/developers/events/gateway-events#message-reaction-remove-emoji

    Attributes
    ----------
    channel_id : int
        The channel the message is in.
    guild_id : int or None
        The server, if the message is in one.
    message_id : int
        The message.
    emoji : Emoji
        The emoji whose reactions were removed. Only ``id``, ``name`` and
        ``animated`` are set.
    """

    channel_id: Snowflake
    guild_id: Snowflake | None = None
    message_id: Snowflake
    emoji: Emoji


# --------------------------------------------------------------------------- #
#   Voice events
# --------------------------------------------------------------------------- #


@model
class VoiceState(Model):
    """A user's voice connection, and the ``VOICE_STATE_UPDATE`` event.

    Sent when someone joins, leaves or moves between voice channels, or
    mutes or deafens. ``channel_id`` is None when they left.

    See https://docs.discord.com/developers/resources/voice#voice-state-object

    Attributes
    ----------
    guild_id : int or None
        The server.
    channel_id : int or None
        The voice channel they're in. None if they disconnected.
    user_id : int
        The user.
    member : Member or None
        Their server membership.
    session_id : str
        The voice session ID.
    deaf : bool
        Whether they're deafened by the server.
    mute : bool
        Whether they're muted by the server.
    self_deaf : bool
        Whether they deafened themselves.
    self_mute : bool
        Whether they muted themselves.
    self_stream : bool
        Whether they're streaming ("Go Live").
    self_video : bool
        Whether their camera is on.
    suppress : bool
        Whether they're muted because they can't speak here (for example an
        audience member on a stage).
    request_to_speak_timestamp : datetime.datetime or None
        When they asked to speak on a stage.
    """

    guild_id: Snowflake | None = None
    channel_id: Snowflake | None = None
    user_id: Snowflake
    member: Member | None = None
    session_id: str
    # Discord documents these flags as always sent, but defaulting them to
    # False keeps a trimmed payload parseable instead of falling back to dict.
    deaf: bool = False
    mute: bool = False
    self_deaf: bool = False
    self_mute: bool = False
    self_stream: bool = False
    self_video: bool = False
    suppress: bool = False
    request_to_speak_timestamp: datetime.datetime | None = None


@model
class VoiceServerUpdate(Model):
    """The ``VOICE_SERVER_UPDATE`` event: where to connect for voice.

    See https://docs.discord.com/developers/events/gateway-events#voice-server-update

    Attributes
    ----------
    token : str
        The voice connection token.
    guild_id : int
        The server the voice connection is for.
    endpoint : str or None
        The voice server's host. None while the old server is gone and a new
        one hasn't been allocated yet.
    """

    token: str
    guild_id: Snowflake
    endpoint: str | None = None
