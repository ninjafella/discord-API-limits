"""The :class:`AuditLog` model and its entries."""

from __future__ import annotations

from dataclasses import field
from typing import Any

from .application import ApplicationCommand
from .auto_moderation import AutoModerationRule
from .base import Model, Snowflake, model
from .channel import Channel
from .guild_resources import Integration
from .scheduled_event import ScheduledEvent
from .user import User
from .webhook import Webhook

__all__ = ["AuditLog", "AuditLogChange", "AuditLogEntry"]


@model
class AuditLogChange(Model):
    """One field that an audited action changed.

    See https://docs.discord.com/developers/resources/audit-log#audit-log-change-object

    Attributes
    ----------
    key : str
        The name of the field that changed, such as ``"nick"``. A few keys
        are special: ``"$add"`` and ``"$remove"`` for roles added to or
        taken from a member.
    new_value : Any
        The value afterwards. Missing (None) if the field was removed.
    old_value : Any
        The value before. Missing (None) if the field was added.
    """

    key: str
    new_value: Any = None
    old_value: Any = None


@model
class AuditLogEntry(Model):
    """One action recorded in a server's audit log.

    See https://docs.discord.com/developers/resources/audit-log#audit-log-entry-object

    Attributes
    ----------
    id : int
        The entry's ID. Its timestamp is when the action happened.
    action_type : int
        What happened, such as 20 for a member kick or 72 for a message
        deletion. See Discord's audit log events table.
    target_id : int or None
        The ID of what was acted on: a user, channel, role and so on.
    user_id : int or None
        Who did it.
    changes : list of AuditLogChange
        What was changed.
    options : dict or None
        Extra details for some action types, such as the channel for
        message deletions.
    reason : str or None
        The reason given, from 1 to 512 characters.
    """

    id: Snowflake
    action_type: int
    target_id: Snowflake | None = None
    user_id: Snowflake | None = None
    changes: list[AuditLogChange] = field(default_factory=list)
    options: dict[str, Any] | None = None
    reason: str | None = None


@model
class AuditLog(Model):
    """A page of a server's audit log, with the objects its entries mention.

    See https://docs.discord.com/developers/resources/audit-log#audit-log-object

    Attributes
    ----------
    audit_log_entries : list of AuditLogEntry
        The entries, newest first.
    application_commands : list of ApplicationCommand
        Commands mentioned in the entries.
    auto_moderation_rules : list of AutoModerationRule
        AutoMod rules mentioned in the entries.
    guild_scheduled_events : list of ScheduledEvent
        Scheduled events mentioned in the entries.
    integrations : list of Integration
        (Partial) integrations mentioned in the entries.
    threads : list of Channel
        Threads mentioned in the entries.
    users : list of User
        Users mentioned in the entries.
    webhooks : list of Webhook
        Webhooks mentioned in the entries.
    """

    audit_log_entries: list[AuditLogEntry] = field(default_factory=list)
    application_commands: list[ApplicationCommand] = field(default_factory=list)
    auto_moderation_rules: list[AutoModerationRule] = field(default_factory=list)
    guild_scheduled_events: list[ScheduledEvent] = field(default_factory=list)
    integrations: list[Integration] = field(default_factory=list)
    threads: list[Channel] = field(default_factory=list)
    users: list[User] = field(default_factory=list)
    webhooks: list[Webhook] = field(default_factory=list)

    def get_user(self, user_id: int) -> User | None:
        """Find a user mentioned in this page of the log.

        Parameters
        ----------
        user_id : int
            The user's ID, for example an entry's :attr:`AuditLogEntry.user_id`.

        Returns
        -------
        User or None
            The user, or None if they aren't in :attr:`users`.
        """
        return next((u for u in self.users if u.id == user_id), None)
