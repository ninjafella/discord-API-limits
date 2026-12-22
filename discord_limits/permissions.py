"""Work out what a member is allowed to do, in a server or in one channel.

This follows the calculation in Discord's documentation:

1. **Server level.** The owner has every permission. Everyone else gets the
   ``@everyone`` role's permissions plus those of each of their roles.
   ``ADMINISTRATOR`` grants everything.
2. **Channel level.** The channel's overwrites are applied in order: the
   ``@everyone`` overwrite, then all of the member's role overwrites
   together, then the member's own overwrite. In each step, denies are
   removed before allows are added.
3. **Afterwards**, a member who is timed out keeps only ``VIEW_CHANNEL`` and
   ``READ_MESSAGE_HISTORY``, and the *implicit* rules apply: without
   ``VIEW_CHANNEL`` a member can do nothing in the channel; in a voice or
   stage channel, without ``CONNECT`` they keep only ``VIEW_CHANNEL`` (and
   ``SET_VOICE_CHANNEL_STATUS``, see below); and without ``SEND_MESSAGES``
   they can't mention everyone, send TTS messages, attach files or embed
   links either.

See https://discord.com/developers/docs/topics/permissions#permission-overwrites
and https://discord.com/developers/docs/topics/permissions#implicit-permissions

Notes
-----
The owner and administrators get :meth:`Permissions.all() <Permissions.all>`,
which holds every permission this version of the library knows. Permissions
Discord adds later aren't included in that value, even though Discord grants
them to owners and administrators too.

Discord lets a member who is *already connected* to a voice channel set its
status without ``CONNECT``. Whether a member is connected isn't known from
the REST API, so ``SET_VOICE_CHANNEL_STATUS`` is left as the overwrites set
it rather than removed with the other voice permissions.

Whether a member has been added to a private thread isn't modelled either,
for the same reason.
"""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, Optional

from .flags import Permissions

if TYPE_CHECKING:
    from .objects import Channel, Guild, Member

__all__ = ["base_permissions", "channel_permissions"]

# Overwrite types in PermissionOverwrite.type.
_ROLE_OVERWRITE = 0
_MEMBER_OVERWRITE = 1

# All a timed-out member keeps (owners and administrators aren't affected).
_TIMEOUT_ALLOWED = Permissions.VIEW_CHANNEL | Permissions.READ_MESSAGE_HISTORY

# Channel types where CONNECT gates everything else: GUILD_VOICE and
# GUILD_STAGE_VOICE.
_VOICE_CHANNEL_TYPES = frozenset({2, 13})

# What survives in a voice or stage channel without CONNECT. The member can
# still see the channel in the list; setting the status is Discord's one
# stated exception (for members who are already connected).
_KEPT_WITHOUT_CONNECT = Permissions.VIEW_CHANNEL | Permissions.SET_VOICE_CHANNEL_STATUS

# Lost along with SEND_MESSAGES, in Discord's "implicit permissions".
_NEEDS_SEND_MESSAGES = (
    Permissions.MENTION_EVERYONE
    | Permissions.SEND_TTS_MESSAGES
    | Permissions.ATTACH_FILES
    | Permissions.EMBED_LINKS
)


def _member_id(member: Member, user_id: Optional[int]) -> Optional[int]:
    """Find the member's user ID.

    Parameters
    ----------
    member : Member
        The member.
    user_id : int or None
        The ID given by the caller, used when ``member.user`` is missing
        (as it is on members attached to message events).

    Returns
    -------
    int or None
        The user ID, if known.
    """
    if user_id is not None:
        return user_id
    return member.user.id if member.user is not None else None


def _is_timed_out(member: Member) -> bool:
    """Whether the member's timeout is still running.

    Parameters
    ----------
    member : Member
        The member.

    Returns
    -------
    bool
        True if ``communication_disabled_until`` is in the future.
    """
    until = member.communication_disabled_until
    return until is not None and until > datetime.datetime.now(datetime.timezone.utc)


def _server_permissions(guild: Guild, member: Member, user_id: Optional[int]) -> Permissions:
    """Server-level permissions, before any timeout is applied.

    Parameters
    ----------
    guild : Guild
        The server, with its roles.
    member : Member
        The member.
    user_id : int or None
        The member's user ID, if ``member.user`` is missing.

    Returns
    -------
    Permissions
        The permissions from the member's roles, or
        :meth:`Permissions.all` for the owner and administrators (every
        permission this library knows; see the module notes).
    """
    uid = _member_id(member, user_id)
    if uid is not None and uid == guild.owner_id:
        return Permissions.all()

    roles = {role.id: role for role in guild.roles}
    # The @everyone role shares the server's ID and applies to everyone.
    everyone = roles.get(guild.id)
    perms = Permissions(everyone.permissions) if everyone else Permissions.none()
    for role_id in member.roles:
        if role_id == guild.id:
            continue  # @everyone was already counted above
        role = roles.get(role_id)
        if role is not None:
            perms |= role.permissions

    if Permissions.ADMINISTRATOR in perms:
        return Permissions.all()
    return perms


def base_permissions(
    guild: Guild, member: Member, *, user_id: Optional[int] = None
) -> Permissions:
    """A member's server-wide permissions, ignoring channel overwrites.

    Parameters
    ----------
    guild : Guild
        The server. It must include its roles, as
        :meth:`~discord_limits.paths.GuildPaths.get_guild` returns it.
    member : Member
        The member.
    user_id : int, optional
        The member's user ID. Only needed when ``member.user`` is missing,
        which it is for members attached to message events. Without it the
        owner can't be recognised.

    Returns
    -------
    Permissions
        :meth:`Permissions.all` for the owner and administrators (every
        permission this library knows, so not ones Discord adds later).
        Otherwise the
        permissions of ``@everyone`` and the member's roles, cut down to
        ``VIEW_CHANNEL`` and ``READ_MESSAGE_HISTORY`` while the member is
        timed out.

    Examples
    --------
    >>> guild = await client.guild.get_guild(guild_id)
    >>> member = await client.guild.get_member(guild_id, user_id)
    >>> Permissions.BAN_MEMBERS in base_permissions(guild, member)
    True
    """
    perms = _server_permissions(guild, member, user_id)
    if perms == Permissions.all():
        return perms  # owners and administrators aren't affected by timeouts
    if _is_timed_out(member):
        perms &= _TIMEOUT_ALLOWED
    return perms


def channel_permissions(
    guild: Guild,
    member: Member,
    channel: Channel,
    *,
    parent: Optional[Channel] = None,
    user_id: Optional[int] = None,
) -> Permissions:
    """A member's permissions in one channel, overwrites included.

    Parameters
    ----------
    guild : Guild
        The server, with its roles.
    member : Member
        The member.
    channel : Channel
        The channel, with its ``permission_overwrites``.
    parent : Channel, optional
        Required when ``channel`` is a thread. Threads have no overwrites of
        their own and use their parent channel's.
    user_id : int, optional
        The member's user ID, if ``member.user`` is missing.

    Returns
    -------
    Permissions
        What the member can do in the channel. In a thread,
        ``SEND_MESSAGES`` is set only if the member has
        ``SEND_MESSAGES_IN_THREADS`` in the parent, since that is the
        permission Discord checks for sending in threads. In a voice or
        stage channel without ``CONNECT``, only ``VIEW_CHANNEL`` and
        ``SET_VOICE_CHANNEL_STATUS`` are kept. The owner and administrators
        get :meth:`Permissions.all`, which leaves out any permission newer
        than this library.

    Raises
    ------
    ValueError
        If ``channel`` is a thread and ``parent`` wasn't given.

    Examples
    --------
    >>> perms = channel_permissions(guild, member, channel)
    >>> if Permissions.SEND_MESSAGES not in perms:
    ...     print("Can't talk here")
    """
    thread = channel.is_thread
    if thread:
        if parent is None:
            raise ValueError("parent is required to work out a thread's permissions")
        source = parent
    else:
        source = channel

    perms = _server_permissions(guild, member, user_id)
    if perms == Permissions.all():
        return perms  # owners and administrators ignore overwrites

    overwrites = {o.id: o for o in source.permission_overwrites}
    uid = _member_id(member, user_id)

    # 1. The @everyone overwrite, which has the server's ID.
    everyone = overwrites.get(guild.id)
    if everyone is not None:
        perms &= ~everyone.deny
        perms |= everyone.allow

    # 2. Role overwrites, combined: one role's allow beats another's deny.
    allow = deny = Permissions.none()
    for role_id in member.roles:
        if role_id == guild.id:
            # The @everyone overwrite was applied in step 1; if the member's
            # role list includes the server's ID it mustn't be applied again
            # here, where its allow would beat another role's deny.
            continue
        overwrite = overwrites.get(role_id)
        if overwrite is not None and overwrite.type == _ROLE_OVERWRITE:
            allow |= overwrite.allow
            deny |= overwrite.deny
    perms &= ~deny
    perms |= allow

    # 3. The member's own overwrite.
    if uid is not None:
        own = overwrites.get(uid)
        if own is not None and own.type == _MEMBER_OVERWRITE:
            perms &= ~own.deny
            perms |= own.allow

    if _is_timed_out(member):
        perms &= _TIMEOUT_ALLOWED

    # In a thread, sending is governed by SEND_MESSAGES_IN_THREADS.
    if thread:
        if Permissions.SEND_MESSAGES_IN_THREADS in perms:
            perms |= Permissions.SEND_MESSAGES
        else:
            perms &= ~Permissions.SEND_MESSAGES

    # Implicit permissions: a channel you can't see grants nothing, and
    # these extras are useless without being able to send messages.
    if Permissions.VIEW_CHANNEL not in perms:
        return Permissions.none()
    # In a voice or stage channel, a member who can't connect can't do
    # anything else there either (Discord's example is MANAGE_CHANNELS).
    if channel.type in _VOICE_CHANNEL_TYPES and Permissions.CONNECT not in perms:
        return perms & _KEPT_WITHOUT_CONNECT
    if Permissions.SEND_MESSAGES not in perms:
        perms &= ~_NEEDS_SEND_MESSAGES
    return perms
