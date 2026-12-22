Gateway
=======

.. currentmodule:: discord_limits.gateway

The gateway is a WebSocket connection that delivers events (new messages,
members joining, slash commands being used, ...) as they happen.
:class:`Gateway` looks after the connection for you: identifying,
heartbeats, reconnecting and resuming after a disconnect, and Discord's
close codes.

.. code:: py

   import asyncio
   import os

   from discord_limits import DiscordClient, Intents
   from discord_limits.gateway import Gateway
   from discord_limits.objects import Member, Message, Ready


   async def main():
       async with DiscordClient(os.environ["TOKEN"]) as client:
           gateway = Gateway(client, Intents.default() | Intents.MESSAGE_CONTENT)

           @gateway.event
           async def on_ready(ready: Ready):
               print("Logged in as", ready.user.username)

           @gateway.on("MESSAGE_CREATE")
           async def on_message(message: Message):
               if message.content == "!ping":
                   await client.channel.create_message(message.channel_id, "Pong!")

           await gateway.connect()   # runs until gateway.close()


   asyncio.run(main())

Handlers receive the event's payload as a model (see the table below), or
as a plain ``dict`` for events without one. Each handler runs in its own
task, so a slow handler doesn't hold up other events, and an exception in
one is logged rather than stopping the connection.

:meth:`Gateway.wait_for` waits for a single event, for example a reaction
to a confirmation prompt:

.. code:: py

   reaction = await gateway.wait_for(
       "MESSAGE_REACTION_ADD",
       check=lambda r: r.message_id == prompt.id and r.user_id == author_id,
       timeout=300,
   )

Event payloads
--------------

.. list-table::
   :header-rows: 1

   * - Events
     - Payload
   * - ``READY``
     - :class:`~discord_limits.objects.Ready`
   * - ``GUILD_CREATE``, ``GUILD_UPDATE``
     - :class:`~discord_limits.objects.Guild`
   * - ``GUILD_DELETE``
     - :class:`~discord_limits.objects.UnavailableGuild`
   * - ``GUILD_MEMBER_ADD``, ``GUILD_MEMBER_UPDATE``
     - :class:`~discord_limits.objects.Member` (with ``guild_id``)
   * - ``GUILD_MEMBER_REMOVE``
     - :class:`~discord_limits.objects.GuildMemberRemove`
   * - ``GUILD_BAN_ADD``, ``GUILD_BAN_REMOVE``
     - :class:`~discord_limits.objects.GuildBan`
   * - ``GUILD_ROLE_CREATE``, ``GUILD_ROLE_UPDATE``
     - :class:`~discord_limits.objects.GuildRoleEvent`
   * - ``GUILD_ROLE_DELETE``
     - :class:`~discord_limits.objects.GuildRoleDelete`
   * - ``CHANNEL_*``, ``THREAD_CREATE``, ``THREAD_UPDATE``, ``THREAD_DELETE``
     - :class:`~discord_limits.objects.Channel`
   * - ``MESSAGE_CREATE``, ``MESSAGE_UPDATE``
     - :class:`~discord_limits.objects.Message`
   * - ``MESSAGE_DELETE``
     - :class:`~discord_limits.objects.MessageDelete`
   * - ``MESSAGE_DELETE_BULK``
     - :class:`~discord_limits.objects.MessageDeleteBulk`
   * - ``MESSAGE_REACTION_ADD``, ``MESSAGE_REACTION_REMOVE``
     - :class:`~discord_limits.objects.MessageReactionAdd`,
       :class:`~discord_limits.objects.MessageReactionRemove`
   * - ``INTERACTION_CREATE``
     - :class:`~discord_limits.objects.Interaction`
   * - ``GUILD_SCHEDULED_EVENT_*``
     - :class:`~discord_limits.objects.ScheduledEvent`
   * - ``STAGE_INSTANCE_*``
     - :class:`~discord_limits.objects.StageInstance`
   * - ``AUTO_MODERATION_RULE_*``
     - :class:`~discord_limits.objects.AutoModerationRule`
   * - ``GUILD_AUDIT_LOG_ENTRY_CREATE``
     - :class:`~discord_limits.objects.AuditLogEntry`

If a payload doesn't fit its model, a warning is logged and the handler gets
the raw ``dict``, so no event is lost.

Reference
---------

.. autoclass:: Gateway
   :members: on, event, remove_handler, wait_for, wait_until_ready, connect,
             close, update_presence, request_guild_members,
             update_voice_state, session_id, sequence, is_connected

.. autoclass:: OpCode
   :undoc-members:

.. autoclass:: CloseCode
   :undoc-members:

.. autoexception:: discord_limits.errors.GatewayClosed
   :no-index:
