Files and images
================

.. currentmodule:: discord_limits

Discord takes files in two ways, and the library has a helper for each.

**Attachments** (files on a message, a sticker image) are uploaded. Wrap each
file in a :class:`File` and pass a list of them to the method's ``files``
parameter. The matching ``attachments`` entries are added for you.

.. code:: py

   from discord_limits import File

   await client.channel.create_message(
       channel_id,
       "Here's this week's chart",
       files=[File("chart.png", description="Messages per day")],
   )

When editing a message, ``attachments`` lists the existing attachments to
keep, and ``files`` adds new ones:

.. code:: py

   await client.channel.edit_message(
       channel_id,
       message.id,
       attachments=[{"id": message.attachments[0].id}],
       files=[File("updated.png")],
   )

**Images set on something** (an avatar, a server icon or banner, a role icon,
an emoji) go inside the JSON body as a base64 data URI. Build one with
:func:`image_data`:

.. code:: py

   from discord_limits import image_data

   await client.user.edit_current_user(avatar=image_data("avatar.png"))

:meth:`~discord_limits.paths.EmojiPaths.create_guild_emoji` also accepts the
image as bytes or a :class:`File` and converts it itself.

Reference
---------

.. autoclass:: File

.. autofunction:: image_data
