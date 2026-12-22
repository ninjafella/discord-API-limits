Models
======

.. currentmodule:: discord_limits.objects

Discord's JSON objects as typed dataclasses, so your editor can autocomplete
their fields and type checkers can catch mistakes.

Every endpoint method returns these for you. For example
``await client.channel.get_message(channel_id, message_id)`` returns a
:class:`Message`, and ``await client.guild.get_roles(guild_id)`` returns a
``list`` of :class:`Role`. Methods for endpoints that answer with no content,
such as deleting a message, return ``None``.

To build a model yourself, for example from a gateway event, use
:meth:`Model.from_dict` (or :meth:`Model.from_list` for an array), and turn
a model back into JSON with :meth:`Model.to_dict`:

.. code:: py

   from discord_limits.objects import Message

   message = Message.from_dict(payload)
   message.author.display_name   # str
   message.timestamp             # datetime.datetime
   message.member.roles          # list[int]

How payloads are converted
--------------------------

* IDs (snowflakes) arrive as strings and become ``int``.
* Timestamps become timezone-aware :class:`datetime.datetime` objects.
* Nested objects become models as well, including inside lists and dicts.
* Known enum values become enum members, such as :attr:`MessageType.REPLY`.
  A value this version of the library doesn't know stays a plain ``int``.
* Fields Discord adds in future are ignored rather than causing an error.
  The full original payload is always available as ``.raw``.

Base
----

.. autoclass:: Model

.. autoexception:: ModelError

.. autodata:: Snowflake
   :no-value:

.. autofunction:: model

Users and members
-----------------

.. autoclass:: User

.. autoclass:: Member

.. autoclass:: Connection

Servers
-------

.. autoclass:: Guild

.. autoclass:: Role

.. autoclass:: Ban

.. autoclass:: BulkBan

.. autoclass:: GuildPreview

.. autoclass:: GuildWidget

.. autoclass:: GuildWidgetSettings

.. autoclass:: WelcomeScreen

.. autoclass:: WelcomeScreenChannel

.. autoclass:: GuildTemplate

.. autoclass:: Integration

.. autoclass:: VanityURL

.. autoclass:: VoiceRegion

Audit logs and AutoMod
----------------------

.. autoclass:: AuditLog

.. autoclass:: AuditLogEntry

.. autoclass:: AuditLogChange

.. autoclass:: AutoModerationRule

.. autoclass:: AutoModerationAction

Events and stages
-----------------

.. autoclass:: ScheduledEvent

.. autoclass:: ScheduledEventUser

.. autoclass:: StageInstance

Channels
--------

.. autoclass:: Channel

.. autoclass:: ChannelType
   :undoc-members:

.. autoclass:: PermissionOverwrite

.. autoclass:: ThreadMetadata

.. autoclass:: ThreadMember

.. autoclass:: ThreadList

.. autoclass:: ForumTag

.. autoclass:: Invite

.. autoclass:: Webhook

.. autoclass:: FollowedChannel

Messages
--------

.. autoclass:: Message

.. autoclass:: MessageType
   :undoc-members:

.. autoclass:: Attachment

.. autoclass:: Reaction

.. autoclass:: MessageReference

.. autoclass:: MessagePins

.. autoclass:: MessagePin

Embeds
------

.. autoclass:: Embed

.. autoclass:: EmbedAuthor

.. autoclass:: EmbedField

.. autoclass:: EmbedFooter

.. autoclass:: EmbedMedia

.. autoclass:: EmbedProvider

Emojis, stickers and reactions
------------------------------

.. autoclass:: Emoji

.. autoclass:: Sticker

.. autoclass:: StickerPack

.. autoclass:: MessageReactionAdd

.. autoclass:: MessageReactionRemove

Interactions
------------

.. autoclass:: Interaction

.. autoclass:: InteractionType
   :undoc-members:

.. autoclass:: InteractionData

.. autoclass:: InteractionDataOption

.. autoclass:: ResolvedData

.. autoclass:: InteractionCallbackResponse

Applications and commands
-------------------------

.. autoclass:: Application

.. autoclass:: AuthorizationInformation

.. autoclass:: ApplicationCommand

.. autoclass:: ApplicationCommandOption

.. autoclass:: ApplicationCommandOptionChoice

.. autoclass:: GuildApplicationCommandPermissions

.. autoclass:: ApplicationCommandPermission

Gateway
-------

.. autoclass:: GatewayBot

.. autoclass:: SessionStartLimit

Gateway events
--------------

.. autoclass:: Ready

.. autoclass:: PartialApplication

.. autoclass:: UnavailableGuild

.. autoclass:: RateLimited

.. autoclass:: GuildAuditLogEntryCreate

.. autoclass:: GuildMemberRemove

.. autoclass:: GuildMembersChunk

.. autoclass:: GuildBan

.. autoclass:: GuildRoleEvent

.. autoclass:: GuildRoleDelete

.. autoclass:: PresenceUpdate

.. autoclass:: InviteCreate

.. autoclass:: InviteDelete

.. autoclass:: AutoModerationActionExecution

.. autoclass:: ChannelPinsUpdate

.. autoclass:: ThreadDelete

.. autoclass:: ThreadListSync

.. autoclass:: ThreadMemberUpdate

.. autoclass:: ThreadMembersUpdate

.. autoclass:: TypingStart

.. autoclass:: MessageDelete

.. autoclass:: MessageDeleteBulk

.. autoclass:: MessageReactionRemoveAll

.. autoclass:: MessageReactionRemoveEmoji

.. autoclass:: VoiceState

.. autoclass:: VoiceServerUpdate
