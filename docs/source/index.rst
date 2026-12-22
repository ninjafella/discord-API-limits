discord_limits
==============

Make asynchronous requests to the Discord API without having to worry about
rate limits.

``discord_limits`` tracks Discord's per-route rate limit buckets and the
global limit for you. Requests wait when a bucket is empty, a ``429 Too Many
Requests`` response is retried after the time Discord asks for, and
temporary server errors are retried with a back-off.

.. toctree::
   :maxdepth: 2
   :caption: Reference

   Client<client.rst>
   Models<models.rst>
   Files and images<files.rst>
   Intents and permissions<permissions.rst>
   Gateway<gateway.rst>
   Errors<errors.rst>
   Helpers<helpers.rst>


Installation
============

Requires Python 3.11 or newer.

.. code:: sh

   pip install discord_limits


Basic usage
===========

Use the client with ``async with`` so its connection is closed afterwards.
API methods are grouped by the part of Discord they belong to, such as
``client.channel`` and ``client.guild``. They return :doc:`models <models>`
(typed dataclasses) rather than raw JSON, or ``None`` when Discord sends no
content back.

.. code:: py

   import asyncio
   import os

   import discord_limits


   async def main():
       async with discord_limits.DiscordClient(os.environ["TOKEN"]) as client:
           # Every method returns a typed model, so your editor can
           # autocomplete its fields.
           message = await client.channel.create_message(
               123456789012345678, content="Hello World!"
           )
           print(message.id, message.author.display_name)

           roles = await client.guild.get_roles(234567890123456789)  # list[Role]
           print([role.name for role in roles])


   asyncio.run(main())


Requires
========

*  `aiohttp <https://pypi.org/project/aiohttp/>`__
*  `aiolimiter <https://pypi.org/project/aiolimiter/>`__


Based on
========

*  `unbelipy <https://github.com/chrisdewa/unbelipy>`__
*  `discord.py <https://github.com/Rapptz/discord.py>`__
