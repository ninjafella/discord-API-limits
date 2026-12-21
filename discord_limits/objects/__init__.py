"""Typed dataclass models for Discord's API objects.

Build any of them from a JSON payload with ``Model.from_dict(data)``, and turn
one back into JSON with ``.to_dict()``. See :mod:`discord_limits.objects.base`.
"""

# Import order matters: models reference each other by name, so every module
# must be loaded before the first payload is parsed.
from .base import Model, ModelError, Snowflake, model
from .user import User
from .emoji import Emoji
from .channel import (
    Channel,
    ChannelType,
    ForumTag,
    PermissionOverwrite,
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
from .message import Attachment, Message, MessageReference, MessageType, Reaction
from .interaction import (
    Interaction,
    InteractionData,
    InteractionDataOption,
    InteractionType,
    ResolvedData,
)
from .reactions import MessageReactionAdd, MessageReactionRemove

__all__ = [
    "Attachment",
    "Channel",
    "ChannelType",
    "Embed",
    "EmbedAuthor",
    "EmbedField",
    "EmbedFooter",
    "EmbedMedia",
    "EmbedProvider",
    "Emoji",
    "ForumTag",
    "Guild",
    "Interaction",
    "InteractionData",
    "InteractionDataOption",
    "InteractionType",
    "Member",
    "Message",
    "MessageReactionAdd",
    "MessageReactionRemove",
    "MessageReference",
    "MessageType",
    "Model",
    "ModelError",
    "PermissionOverwrite",
    "Reaction",
    "ResolvedData",
    "Role",
    "Snowflake",
    "ThreadMember",
    "ThreadMetadata",
    "User",
    "model",
]
