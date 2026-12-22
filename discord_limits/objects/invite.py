"""The :class:`Invite` model."""

from __future__ import annotations

import datetime
from typing import Any

from .base import Model, model
from .channel import Channel
from .guild import Guild
from .scheduled_event import ScheduledEvent
from .user import User

__all__ = ["Invite"]


@model
class Invite(Model):
    """An invite to a server, group DM or friend list.

    The fields from ``uses`` onwards (Discord's "invite metadata") are only
    sent by the endpoints that list a channel's or server's invites, and by
    creating an invite.

    See https://discord.com/developers/docs/resources/invite#invite-object

    Attributes
    ----------
    type : int
        0 for a server invite, 1 for a group DM, 2 for a friend invite.
    code : str
        The invite code, as in ``discord.gg/<code>``.
    guild : Guild or None
        The (partial) server the invite is for.
    channel : Channel or None
        The (partial) channel the invite leads to.
    inviter : User or None
        Who made the invite.
    target_type : int or None
        For voice channel invites: 1 to watch a stream, 2 to open an
        embedded application.
    target_user : User or None
        Whose stream the invite is for.
    target_application : dict or None
        The (partial) embedded application the invite is for.
    approximate_presence_count : int or None
        Roughly how many members are online. Only with ``with_counts``.
    approximate_member_count : int or None
        Roughly how many members there are. Only with ``with_counts``.
    expires_at : datetime.datetime or None
        When the invite expires. None if it never does.
    guild_scheduled_event : ScheduledEvent or None
        The event the invite is for, if any.
    flags : int
        Invite flags, as a bitset.
    uses : int or None
        How many times it has been used.
    max_uses : int or None
        How many uses are allowed. 0 means no limit.
    max_age : int or None
        How long it lasts, in seconds. 0 means forever.
    temporary : bool or None
        Whether members who join with it are kicked when they go offline,
        unless they've been given a role.
    created_at : datetime.datetime or None
        When the invite was made.
    """

    type: int = 0
    code: str
    guild: Guild | None = None
    channel: Channel | None = None
    inviter: User | None = None
    target_type: int | None = None
    target_user: User | None = None
    target_application: dict[str, Any] | None = None
    approximate_presence_count: int | None = None
    approximate_member_count: int | None = None
    expires_at: datetime.datetime | None = None
    guild_scheduled_event: ScheduledEvent | None = None
    flags: int = 0
    uses: int | None = None
    max_uses: int | None = None
    max_age: int | None = None
    temporary: bool | None = None
    created_at: datetime.datetime | None = None

    @property
    def url(self) -> str:
        """The invite's link.

        Returns
        -------
        str
            For example ``"https://discord.gg/abc123"``.
        """
        return f"https://discord.gg/{self.code}"
