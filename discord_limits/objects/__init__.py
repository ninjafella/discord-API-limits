"""Typed dataclass models for Discord's API objects.

Build any of them from a JSON payload with ``Model.from_dict(data)``, and turn
one back into JSON with ``.to_dict()``. See :mod:`discord_limits.objects.base`.
"""

# Import order matters: models reference each other by name, so every module
# must be loaded before the first payload is parsed.
from .base import Model, ModelError, Snowflake, model
from .user import Connection, User
from .emoji import Emoji
from .channel import (
    Channel,
    ChannelType,
    ForumTag,
    PermissionOverwrite,
    ThreadList,
    ThreadMember,
    ThreadMetadata,
)
from .guild import Guild, Member, Role
from .embed import (
    Embed,
    EmbedAuthor,
    EmbedField,
    EmbedFooter,
    EmbedMedia,
    EmbedProvider,
)
from .message import (
    Attachment,
    Message,
    MessagePin,
    MessagePins,
    MessageReference,
    MessageType,
    Reaction,
)
from .interaction import (
    Interaction,
    InteractionData,
    InteractionCallbackResponse,
    InteractionDataOption,
    InteractionType,
    ResolvedData,
)
from .reactions import MessageReactionAdd, MessageReactionRemove
from .sticker import Sticker, StickerPack
from .guild_resources import (
    Ban,
    BulkBan,
    GuildPreview,
    GuildTemplate,
    GuildWidget,
    GuildWidgetSettings,
    Integration,
    VanityURL,
    VoiceRegion,
    WelcomeScreen,
    WelcomeScreenChannel,
)
from .webhook import FollowedChannel, Webhook
from .application import (
    Application,
    ApplicationCommand,
    ApplicationCommandOption,
    ApplicationCommandOptionChoice,
    ApplicationCommandPermission,
    AuthorizationInformation,
    GuildApplicationCommandPermissions,
)
from .auto_moderation import AutoModerationAction, AutoModerationRule
from .scheduled_event import ScheduledEvent, ScheduledEventUser, StageInstance
from .invite import Invite
from .audit_log import AuditLog, AuditLogChange, AuditLogEntry
from .gateway import GatewayBot, SessionStartLimit
from .events import (
    GuildBan,
    GuildMemberRemove,
    GuildRoleDelete,
    GuildRoleEvent,
    MessageDelete,
    MessageDeleteBulk,
    Ready,
    UnavailableGuild,
)

__all__ = [
    "Application",
    "ApplicationCommand",
    "ApplicationCommandOption",
    "ApplicationCommandOptionChoice",
    "ApplicationCommandPermission",
    "Attachment",
    "AuditLog",
    "AuditLogChange",
    "AuditLogEntry",
    "AuthorizationInformation",
    "AutoModerationAction",
    "AutoModerationRule",
    "Ban",
    "BulkBan",
    "Channel",
    "ChannelType",
    "Connection",
    "Embed",
    "EmbedAuthor",
    "EmbedField",
    "EmbedFooter",
    "EmbedMedia",
    "EmbedProvider",
    "Emoji",
    "FollowedChannel",
    "ForumTag",
    "GatewayBot",
    "Guild",
    "GuildApplicationCommandPermissions",
    "GuildBan",
    "GuildMemberRemove",
    "GuildPreview",
    "GuildRoleDelete",
    "GuildRoleEvent",
    "GuildTemplate",
    "GuildWidget",
    "GuildWidgetSettings",
    "Integration",
    "Interaction",
    "InteractionCallbackResponse",
    "InteractionData",
    "InteractionDataOption",
    "InteractionType",
    "Invite",
    "Member",
    "Message",
    "MessageDelete",
    "MessageDeleteBulk",
    "MessagePin",
    "MessagePins",
    "MessageReactionAdd",
    "MessageReactionRemove",
    "MessageReference",
    "MessageType",
    "Model",
    "ModelError",
    "PermissionOverwrite",
    "Reaction",
    "Ready",
    "ResolvedData",
    "Role",
    "ScheduledEvent",
    "ScheduledEventUser",
    "SessionStartLimit",
    "Snowflake",
    "StageInstance",
    "Sticker",
    "StickerPack",
    "ThreadList",
    "ThreadMember",
    "ThreadMetadata",
    "UnavailableGuild",
    "User",
    "VanityURL",
    "VoiceRegion",
    "Webhook",
    "WelcomeScreen",
    "WelcomeScreenChannel",
    "model",
]
