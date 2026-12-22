"""Receive Discord events in real time over the gateway WebSocket.

:class:`Gateway` handles the connection: identifying, heartbeats, resuming
after disconnects and Discord's close codes. Register handlers for the
events you want and call :meth:`Gateway.connect`.

Examples
--------
::

    import asyncio
    import os

    from discord_limits import DiscordClient, Intents
    from discord_limits.gateway import Gateway
    from discord_limits.objects import Message

    async def main():
        async with DiscordClient(os.environ["TOKEN"]) as client:
            gateway = Gateway(client, Intents.default() | Intents.MESSAGE_CONTENT)

            @gateway.on("MESSAGE_CREATE")
            async def on_message(message: Message):
                if message.content == "!ping":
                    await client.channel.create_message(message.channel_id, "Pong!")

            await gateway.connect()

    asyncio.run(main())
"""

from .client import Gateway
from .enums import CloseCode, OpCode
from .events import EVENT_MODELS

__all__ = ["CloseCode", "EVENT_MODELS", "Gateway", "OpCode"]
