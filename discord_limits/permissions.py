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
   ``VIEW_CHANNEL`` a member can do nothing in the channel, and without
   ``SEND_MESSAGES`` they can't mention everyone, send TTS messages, attach
   files or embed links either.

See https://discord.com/developers/docs/topics/permissions#permission-overwrites

Notes
-----
Two things aren't modelled here, because they depend on state the REST API
doesn't give: Discord's extra rules for voice channels a member is already
connected to, and whether a member has been added to a private thread.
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
        The permissions from the member's roles, or every permission for the
        owner and administrators.
    """
    uid = _member_id(member, user_id)
    if uid is not None and uid == guild.owner_id:
        return Permissions.all()

    roles = {role.id: role for role in guild.roles}
    # The @everyone role shares the server's ID and applies to everyone.
    everyone = roles.get(guild.id)
    perms = Permissions(everyone.permissions) if everyone else Permissions.none()
    for role_id in member.roles:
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
        Every permission for the owner and administrators. Otherwise the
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
        permission Discord checks for sending in threads.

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
    if Permissions.SEND_MESSAGES not in perms:
        perms &= ~_NEEDS_SEND_MESSAGES
    return perms
