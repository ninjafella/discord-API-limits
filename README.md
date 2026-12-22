[![Documentation Status]](https://discord-limits.readthedocs.io/en/latest/?badge=latest)
[![Version](https://img.shields.io/badge/Version-v2.0.3-blue)](https://img.shields.io/badge/Version-v2.0.3-blue)

# discord_limits

### A simple library to asynchronously make API requests to Discord without having to worry about ratelimits.

<br>

---

# Basic usage

```py
import discord_limits
import asyncio

async def main():
    # Use `async with` so the underlying session is closed cleanly.
    async with discord_limits.DiscordClient("YOUR_TOKEN", "bot") as client:
        # Methods return typed dataclass models, so your editor can
        # autocomplete their fields.
        message = await client.channel.create_message(CHANNEL_ID, "Hello World!")
        print(message.id, message.author.display_name)

        roles = await client.guild.get_roles(GUILD_ID)  # list[Role]
        print([role.name for role in roles])

asyncio.run(main())

```

> The client opens its HTTP session lazily, so it must be created and used
> inside a running event loop (e.g. within `asyncio.run`).

---
### Requires:
- [aiolimiter](https://pypi.org/project/aiolimiter/)
- [aiohttp](https://pypi.org/project/aiohttp/)


[def]: https://readthedocs.org/projects/discord-limits/badge/?version=latest