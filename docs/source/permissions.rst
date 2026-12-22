Intents and permissions
=======================

.. currentmodule:: discord_limits

:class:`Intents` and :class:`Permissions` are :class:`enum.IntFlag` bit
flags: combine them with ``|``, test them with ``in`` and remove one with
``& ~``.

.. code:: py

   from discord_limits import Intents, Permissions

   intents = Intents.default() | Intents.MESSAGE_CONTENT

   role = await client.guild.create_role(
       guild_id, name="Helpers", permissions=Permissions.KICK_MEMBERS | Permissions.MANAGE_MESSAGES
   )
   Permissions.KICK_MEMBERS in role.permissions   # True

Every model's permission field (:attr:`objects.Role.permissions`,
:attr:`objects.PermissionOverwrite.allow` and so on) is a
:class:`Permissions`, and you can pass :class:`Permissions` to any endpoint
method. They're turned into the strings Discord expects for you.

Working out a member's permissions
----------------------------------

:func:`base_permissions` and :func:`channel_permissions` follow Discord's
documented calculation: the owner and administrators have everything, then
``@everyone`` and the member's roles, then the channel's overwrites, then
timeouts and the implicit rules (no ``VIEW_CHANNEL`` means nothing at all).
:meth:`objects.Guild.permissions_for` is a shortcut for both.

.. code:: py

   guild = await client.guild.get_guild(guild_id)          # includes its roles
   member = await client.guild.get_member(guild_id, user_id)
   channel = await client.channel.get_channel(channel_id)

   if Permissions.SEND_MESSAGES in guild.permissions_for(member, channel):
       ...

Reference
---------

.. autoclass:: Intents
   :members: all, default, privileged
   :undoc-members:

.. autoclass:: Permissions
   :members: all, none, requiring_2fa
   :undoc-members:

.. autofunction:: base_permissions

.. autofunction:: channel_permissions
