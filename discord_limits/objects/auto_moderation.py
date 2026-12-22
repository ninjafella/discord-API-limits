"""The :class:`AutoModerationRule` model."""

from __future__ import annotations

from dataclasses import field
from typing import Any

from .base import Model, Snowflake, model

__all__ = ["AutoModerationAction", "AutoModerationRule"]


@model
class AutoModerationAction(Model):
    """What AutoMod does when a rule is triggered.

    See https://discord.com/developers/docs/resources/auto-moderation#auto-moderation-action-object

    Attributes
    ----------
    type : int
        1 block the message, 2 send an alert to a channel, 3 time the
        member out, 4 block the member's interaction.
    metadata : dict or None
        Extra settings for the action, such as ``channel_id`` for alerts or
        ``duration_seconds`` for timeouts.
    """

    type: int
    metadata: dict[str, Any] | None = None


@model
class AutoModerationRule(Model):
    """An AutoMod rule in a server.

    See https://discord.com/developers/docs/resources/auto-moderation#auto-moderation-rule-object

    Attributes
    ----------
    id : int
        The rule's ID.
    guild_id : int
        The server the rule belongs to.
    name : str
        The rule's name.
    creator_id : int
        Who created the rule.
    event_type : int
        When the rule is checked: 1 when a message is sent, 2 when a member
        updates their profile.
    trigger_type : int
        What triggers the rule: 1 keywords, 3 spam, 4 keyword presets,
        5 mention spam, 6 member profile.
    trigger_metadata : dict
        Settings for the trigger, such as ``keyword_filter``. Which keys are
        used depends on :attr:`trigger_type`.
    actions : list of AutoModerationAction
        What happens when the rule is triggered.
    enabled : bool
        Whether the rule is switched on.
    exempt_roles : list of int
        Roles the rule ignores (up to 20).
    exempt_channels : list of int
        Channels the rule ignores (up to 50).
    """

    id: Snowflake
    guild_id: Snowflake
    name: str
    creator_id: Snowflake
    event_type: int
    trigger_type: int
    trigger_metadata: dict[str, Any] = field(default_factory=dict)
    actions: list[AutoModerationAction] = field(default_factory=list)
    enabled: bool = False
    exempt_roles: list[Snowflake] = field(default_factory=list)
    exempt_channels: list[Snowflake] = field(default_factory=list)
