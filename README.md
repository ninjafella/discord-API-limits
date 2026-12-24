[![CI](https://github.com/ninjafella/discord-API-limits/actions/workflows/ci.yml/badge.svg)](https://github.com/ninjafella/discord-API-limits/actions/workflows/ci.yml)
[![Documentation Status](https://readthedocs.org/projects/discord-limits/badge/?version=latest)](https://discord-limits.readthedocs.io/en/latest/?badge=latest)
[![PyPI](https://img.shields.io/pypi/v/discord_limits)](https://pypi.org/project/discord_limits/)

# discord_limits

### Make Discord API requests asynchronously without having to worry about rate limits.

- **Rate limits handled for you:** per-route buckets, the global limit and
  429 retries, following Discord's documented rules.
- **Typed models:** methods return dataclasses (`Message`, `Guild`, `Role`,
  ...), so your editor can autocomplete their fields.
- **A gateway connection** for receiving events, which reconnects and resumes
  by itself.
- **Helpers:** file uploads, `Intents` and `Permissions` flags, and permission
  calculation for members and channels.

Requires Python 3.11 or newer. Full documentation:
https://discord-limits.readthedocs.io

```
pip install discord_limits
```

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

# Receiving events

```py
import asyncio

from discord_limits import DiscordClient, Intents
from discord_limits.gateway import Gateway
from discord_limits.objects import Message


async def main():
    async with DiscordClient("YOUR_TOKEN", "bot") as client:
        gateway = Gateway(client, Intents.default() | Intents.MESSAGE_CONTENT)

        @gateway.on("MESSAGE_CREATE")
        async def on_message(message: Message):
            if message.content == "!ping":
                await client.channel.create_message(message.channel_id, "Pong!")

        await gateway.connect()  # runs until gateway.close()


asyncio.run(main())
```

---

# Development

```
pip install -e .[dev]
pytest              # tests
ruff check .        # lint
ruff format .       # format
mypy                # type check
python -m sphinx -W -b html docs/source docs/_build/html   # docs
```

Releases are published to PyPI automatically when a GitHub release is
published; the release tag (for example `v3.0.0`) must match
`discord_limits.__version__`.
