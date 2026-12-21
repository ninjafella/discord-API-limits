Models
======

.. currentmodule:: discord_limits.objects

Discord's JSON objects as typed dataclasses, so your editor can autocomplete
their fields and type checkers can catch mistakes.

Build a model from a payload with :meth:`Model.from_dict` (or
:meth:`Model.from_list` for an array), and turn it back into JSON with
:meth:`Model.to_dict`:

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

Servers
-------

.. autoclass:: Guild

.. autoclass:: Role

Channels
--------

.. autoclass:: Channel

.. autoclass:: ChannelType
   :undoc-members:

.. autoclass:: PermissionOverwrite

.. autoclass:: ThreadMetadata

.. autoclass:: ThreadMember

.. autoclass:: ForumTag

Messages
--------

.. autoclass:: Message

.. autoclass:: MessageType
   :undoc-members:

.. autoclass:: Attachment

.. autoclass:: Reaction

.. autoclass:: MessageReference

Embeds
------

.. autoclass:: Embed

.. autoclass:: EmbedAuthor

.. autoclass:: EmbedField

.. autoclass:: EmbedFooter

.. autoclass:: EmbedMedia

.. autoclass:: EmbedProvider

Emojis and reactions
--------------------

.. autoclass:: Emoji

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
