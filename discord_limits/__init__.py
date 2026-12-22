"""discord_limits: a Discord REST API client with automatic rate-limit handling.

The main entry point is :class:`DiscordClient`. It sends requests to the
Discord REST API, tracks Discord's per-route and global rate limits, waits
when a limit would be exceeded, and retries rate-limited (429) and
server-error (5xx) responses.

Submodules
----------
client
    :class:`DiscordClient` and its request/rate-limit logic.
paths
    The endpoint namespaces (``client.channel``, ``client.guild``, ...).
objects
    Typed dataclass models of Discord's objects, which every endpoint
    method returns.
file
    :class:`File` for uploads and :func:`image_data` for avatars and icons.
flags
    The :class:`Intents` and :class:`Permissions` bit flags.
permissions
    Working out a member's permissions in a server or channel.
errors
    Exceptions raised for invalid arguments and HTTP error responses.
helpers
    Snowflake utilities such as :func:`~discord_limits.helpers.snowflake_time`.
rate_limits
    The bucket and global-limit state used by the client.
types
    Type aliases used in signatures.

Examples
--------
::

    import asyncio
    from discord_limits import DiscordClient

    async def main():
        async with DiscordClient("TOKEN") as client:
            me = await client.user.get_current_user()  # a User model
            print(me.username)

    asyncio.run(main())
"""

__title__ = "discord_limits"
__author__ = "ninjafella"
__license__ = "MIT"
__copyright__ = "Copyright 2022-present ninjafella"
__version__ = "2.0.3"

from .client import DiscordClient
from .file import File, image_data
from .flags import Intents, Permissions
from .permissions import base_permissions, channel_permissions

__all__ = [
    "DiscordClient",
    "File",
    "Intents",
    "Permissions",
    "base_permissions",
    "channel_permissions",
    "image_data",
]
