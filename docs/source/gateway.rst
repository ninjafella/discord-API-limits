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
   * - ``RATE_LIMITED``
     - :class:`~discord_limits.objects.RateLimited`
   * - ``GUILD_CREATE``, ``GUILD_UPDATE``
     - :class:`~discord_limits.objects.Guild` (``GUILD_CREATE`` for a server
       that is still unavailable: :class:`~discord_limits.objects.UnavailableGuild`)
   * - ``GUILD_DELETE``
     - :class:`~discord_limits.objects.UnavailableGuild`
   * - ``GUILD_AUDIT_LOG_ENTRY_CREATE``
     - :class:`~discord_limits.objects.GuildAuditLogEntryCreate`
   * - ``GUILD_MEMBER_ADD``, ``GUILD_MEMBER_UPDATE``
     - :class:`~discord_limits.objects.Member` (with ``guild_id``)
   * - ``GUILD_MEMBER_REMOVE``
     - :class:`~discord_limits.objects.GuildMemberRemove`
   * - ``GUILD_MEMBERS_CHUNK``
     - :class:`~discord_limits.objects.GuildMembersChunk`
   * - ``GUILD_BAN_ADD``, ``GUILD_BAN_REMOVE``
     - :class:`~discord_limits.objects.GuildBan`
   * - ``GUILD_ROLE_CREATE``, ``GUILD_ROLE_UPDATE``
     - :class:`~discord_limits.objects.GuildRoleEvent`
   * - ``GUILD_ROLE_DELETE``
     - :class:`~discord_limits.objects.GuildRoleDelete`
   * - ``GUILD_SCHEDULED_EVENT_CREATE``, ``_UPDATE``, ``_DELETE``
     - :class:`~discord_limits.objects.ScheduledEvent`
   * - ``CHANNEL_CREATE``, ``CHANNEL_UPDATE``, ``CHANNEL_DELETE``,
       ``THREAD_CREATE``, ``THREAD_UPDATE``
     - :class:`~discord_limits.objects.Channel`
   * - ``CHANNEL_PINS_UPDATE``
     - :class:`~discord_limits.objects.ChannelPinsUpdate`
   * - ``THREAD_DELETE``
     - :class:`~discord_limits.objects.ThreadDelete`
   * - ``THREAD_LIST_SYNC``
     - :class:`~discord_limits.objects.ThreadListSync`
   * - ``THREAD_MEMBER_UPDATE``
     - :class:`~discord_limits.objects.ThreadMemberUpdate`
   * - ``THREAD_MEMBERS_UPDATE``
     - :class:`~discord_limits.objects.ThreadMembersUpdate`
   * - ``MESSAGE_CREATE``, ``MESSAGE_UPDATE``
     - :class:`~discord_limits.objects.Message`
   * - ``MESSAGE_DELETE``
     - :class:`~discord_limits.objects.MessageDelete`
   * - ``MESSAGE_DELETE_BULK``
     - :class:`~discord_limits.objects.MessageDeleteBulk`
   * - ``MESSAGE_REACTION_ADD``
     - :class:`~discord_limits.objects.MessageReactionAdd`
   * - ``MESSAGE_REACTION_REMOVE``
     - :class:`~discord_limits.objects.MessageReactionRemove`
   * - ``MESSAGE_REACTION_REMOVE_ALL``
     - :class:`~discord_limits.objects.MessageReactionRemoveAll`
   * - ``MESSAGE_REACTION_REMOVE_EMOJI``
     - :class:`~discord_limits.objects.MessageReactionRemoveEmoji`
   * - ``TYPING_START``
     - :class:`~discord_limits.objects.TypingStart`
   * - ``PRESENCE_UPDATE``
     - :class:`~discord_limits.objects.PresenceUpdate`
   * - ``VOICE_STATE_UPDATE``
     - :class:`~discord_limits.objects.VoiceState`
   * - ``VOICE_SERVER_UPDATE``
     - :class:`~discord_limits.objects.VoiceServerUpdate`
   * - ``INVITE_CREATE``
     - :class:`~discord_limits.objects.InviteCreate`
   * - ``INVITE_DELETE``
     - :class:`~discord_limits.objects.InviteDelete`
   * - ``INTERACTION_CREATE``
     - :class:`~discord_limits.objects.Interaction`
   * - ``STAGE_INSTANCE_CREATE``, ``_UPDATE``, ``_DELETE``
     - :class:`~discord_limits.objects.StageInstance`
   * - ``AUTO_MODERATION_RULE_CREATE``, ``_UPDATE``, ``_DELETE``
     - :class:`~discord_limits.objects.AutoModerationRule`
   * - ``AUTO_MODERATION_ACTION_EXECUTION``
     - :class:`~discord_limits.objects.AutoModerationActionExecution`

If a payload doesn't fit its model, a warning is logged and the handler gets
the raw ``dict``, so no event is lost.

Reference
---------

.. autoclass:: Gateway
   :members: on, event, remove_handler, wait_for, wait_until_ready, connect,
             close, update_presence, request_guild_members,
             update_voice_state, request_soundboard_sounds,
             request_channel_info, session_id, sequence, is_connected

.. autoclass:: OpCode
   :undoc-members:

.. autoclass:: CloseCode
   :undoc-members:

.. autoexception:: discord_limits.errors.GatewayClosed
   :no-index:
