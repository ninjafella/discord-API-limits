"""Which model each gateway event's payload is turned into."""

from __future__ import annotations

import logging
from typing import Any

from ..objects import (
    AuditLogEntry,
    AutoModerationRule,
    Channel,
    Guild,
    GuildBan,
    GuildMemberRemove,
    GuildRoleDelete,
    GuildRoleEvent,
    Interaction,
    Member,
    Message,
    MessageDelete,
    MessageDeleteBulk,
    MessageReactionAdd,
    MessageReactionRemove,
    Model,
    ModelError,
    Ready,
    ScheduledEvent,
    StageInstance,
    UnavailableGuild,
)

__all__ = ["EVENT_MODELS"]

logger = logging.getLogger("discord_limits.gateway")

#: The model each event's payload becomes. Events not listed here are
#: passed to handlers as the plain ``dict`` Discord sent.
EVENT_MODELS: dict[str, type[Model]] = {
    "READY": Ready,
    "GUILD_CREATE": Guild,
    "GUILD_UPDATE": Guild,
    "GUILD_DELETE": UnavailableGuild,
    "GUILD_AUDIT_LOG_ENTRY_CREATE": AuditLogEntry,
    "GUILD_BAN_ADD": GuildBan,
    "GUILD_BAN_REMOVE": GuildBan,
    "GUILD_MEMBER_ADD": Member,
    "GUILD_MEMBER_UPDATE": Member,
    "GUILD_MEMBER_REMOVE": GuildMemberRemove,
    "GUILD_ROLE_CREATE": GuildRoleEvent,
    "GUILD_ROLE_UPDATE": GuildRoleEvent,
    "GUILD_ROLE_DELETE": GuildRoleDelete,
    "GUILD_SCHEDULED_EVENT_CREATE": ScheduledEvent,
    "GUILD_SCHEDULED_EVENT_UPDATE": ScheduledEvent,
    "GUILD_SCHEDULED_EVENT_DELETE": ScheduledEvent,
    "CHANNEL_CREATE": Channel,
    "CHANNEL_UPDATE": Channel,
    "CHANNEL_DELETE": Channel,
    "THREAD_CREATE": Channel,
    "THREAD_UPDATE": Channel,
    "THREAD_DELETE": Channel,
    "MESSAGE_CREATE": Message,
    "MESSAGE_UPDATE": Message,
    "MESSAGE_DELETE": MessageDelete,
    "MESSAGE_DELETE_BULK": MessageDeleteBulk,
    "MESSAGE_REACTION_ADD": MessageReactionAdd,
    "MESSAGE_REACTION_REMOVE": MessageReactionRemove,
    "INTERACTION_CREATE": Interaction,
    "STAGE_INSTANCE_CREATE": StageInstance,
    "STAGE_INSTANCE_UPDATE": StageInstance,
    "STAGE_INSTANCE_DELETE": StageInstance,
    "AUTO_MODERATION_RULE_CREATE": AutoModerationRule,
    "AUTO_MODERATION_RULE_UPDATE": AutoModerationRule,
    "AUTO_MODERATION_RULE_DELETE": AutoModerationRule,
}


def parse_event(name: str, data: Any) -> Any:
    """Turn an event's payload into its model.

    Parameters
    ----------
    name : str
        The event name, such as ``"MESSAGE_CREATE"``.
    data : Any
        The payload (the ``d`` field).

    Returns
    -------
    Any
        The model from :data:`EVENT_MODELS`, or ``data`` unchanged for other
        events. If the payload doesn't fit the model (Discord can leave
        fields out of some update events), a warning is logged and the raw
        ``dict`` is returned instead, so no event is lost.
    """
    model = EVENT_MODELS.get(name)
    if model is None or not isinstance(data, dict):
        return data
    try:
        return model.from_dict(data)
    except ModelError:
        logger.warning(
            "Couldn't parse %s into %s; passing the raw payload instead",
            name,
            model.__name__,
            exc_info=True,
        )
        return data
