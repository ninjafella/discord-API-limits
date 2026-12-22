"""Which model each gateway event's payload is turned into.

See https://docs.discord.com/developers/events/gateway-events
"""

from __future__ import annotations

import logging
from typing import Any

from ..objects import (
    AutoModerationActionExecution,
    AutoModerationRule,
    Channel,
    ChannelPinsUpdate,
    Guild,
    GuildAuditLogEntryCreate,
    GuildBan,
    GuildMemberRemove,
    GuildMembersChunk,
    GuildRoleDelete,
    GuildRoleEvent,
    Interaction,
    InviteCreate,
    InviteDelete,
    Member,
    Message,
    MessageDelete,
    MessageDeleteBulk,
    MessageReactionAdd,
    MessageReactionRemove,
    MessageReactionRemoveAll,
    MessageReactionRemoveEmoji,
    Model,
    ModelError,
    PresenceUpdate,
    RateLimited,
    Ready,
    ScheduledEvent,
    StageInstance,
    ThreadDelete,
    ThreadListSync,
    ThreadMembersUpdate,
    ThreadMemberUpdate,
    TypingStart,
    UnavailableGuild,
    VoiceServerUpdate,
    VoiceState,
)

__all__ = ["EVENT_MODELS"]

logger = logging.getLogger("discord_limits.gateway")

#: The model each event's payload becomes. Events not listed here are
#: passed to handlers as the plain ``dict`` Discord sent.
EVENT_MODELS: dict[str, type[Model]] = {
    "READY": Ready,
    "RATE_LIMITED": RateLimited,
    "GUILD_CREATE": Guild,
    "GUILD_UPDATE": Guild,
    "GUILD_DELETE": UnavailableGuild,
    "GUILD_AUDIT_LOG_ENTRY_CREATE": GuildAuditLogEntryCreate,
    "GUILD_BAN_ADD": GuildBan,
    "GUILD_BAN_REMOVE": GuildBan,
    "GUILD_MEMBER_ADD": Member,
    "GUILD_MEMBER_UPDATE": Member,
    "GUILD_MEMBER_REMOVE": GuildMemberRemove,
    "GUILD_MEMBERS_CHUNK": GuildMembersChunk,
    "GUILD_ROLE_CREATE": GuildRoleEvent,
    "GUILD_ROLE_UPDATE": GuildRoleEvent,
    "GUILD_ROLE_DELETE": GuildRoleDelete,
    "GUILD_SCHEDULED_EVENT_CREATE": ScheduledEvent,
    "GUILD_SCHEDULED_EVENT_UPDATE": ScheduledEvent,
    "GUILD_SCHEDULED_EVENT_DELETE": ScheduledEvent,
    "CHANNEL_CREATE": Channel,
    "CHANNEL_UPDATE": Channel,
    "CHANNEL_DELETE": Channel,
    "CHANNEL_PINS_UPDATE": ChannelPinsUpdate,
    "THREAD_CREATE": Channel,
    "THREAD_UPDATE": Channel,
    "THREAD_DELETE": ThreadDelete,
    "THREAD_LIST_SYNC": ThreadListSync,
    "THREAD_MEMBER_UPDATE": ThreadMemberUpdate,
    "THREAD_MEMBERS_UPDATE": ThreadMembersUpdate,
    "MESSAGE_CREATE": Message,
    "MESSAGE_UPDATE": Message,
    "MESSAGE_DELETE": MessageDelete,
    "MESSAGE_DELETE_BULK": MessageDeleteBulk,
    "MESSAGE_REACTION_ADD": MessageReactionAdd,
    "MESSAGE_REACTION_REMOVE": MessageReactionRemove,
    "MESSAGE_REACTION_REMOVE_ALL": MessageReactionRemoveAll,
    "MESSAGE_REACTION_REMOVE_EMOJI": MessageReactionRemoveEmoji,
    "TYPING_START": TypingStart,
    "PRESENCE_UPDATE": PresenceUpdate,
    "VOICE_STATE_UPDATE": VoiceState,
    "VOICE_SERVER_UPDATE": VoiceServerUpdate,
    "INVITE_CREATE": InviteCreate,
    "INVITE_DELETE": InviteDelete,
    "INTERACTION_CREATE": Interaction,
    "STAGE_INSTANCE_CREATE": StageInstance,
    "STAGE_INSTANCE_UPDATE": StageInstance,
    "STAGE_INSTANCE_DELETE": StageInstance,
    "AUTO_MODERATION_RULE_CREATE": AutoModerationRule,
    "AUTO_MODERATION_RULE_UPDATE": AutoModerationRule,
    "AUTO_MODERATION_RULE_DELETE": AutoModerationRule,
    "AUTO_MODERATION_ACTION_EXECUTION": AutoModerationActionExecution,
}


def _model_for(name: str, data: dict[str, Any]) -> type[Model] | None:
    """Pick the model for one event, looking at the payload where needed.

    Parameters
    ----------
    name : str
        The event name.
    data : dict
        The payload.

    Returns
    -------
    type of Model or None
        The model to parse ``data`` into, or None to pass it on unchanged.
    """
    # During an outage GUILD_CREATE carries only {"id", "unavailable": true}
    # instead of a full server. Parsing that as a Guild would fail (no name)
    # and fall back to a dict, so give it the model that actually fits.
    if (
        name == "GUILD_CREATE"
        and data.get("unavailable") is True
        and "name" not in data
    ):
        return UnavailableGuild
    return EVENT_MODELS.get(name)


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
        events. A ``GUILD_CREATE`` for a server that is still unavailable
        becomes an :class:`~discord_limits.objects.UnavailableGuild` instead
        of a :class:`~discord_limits.objects.Guild`. If the payload doesn't
        fit the model (Discord can leave fields out of some update events),
        a warning is logged and the raw ``dict`` is returned instead, so no
        event is lost.
    """
    if not isinstance(data, dict):
        return data
    model = _model_for(name, data)
    if model is None:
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
