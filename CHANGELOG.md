# Changelog

## 3.0.0

A rework of the whole library. Requests now return typed models, there is a
gateway connection for receiving events, and rate limits follow Discord's
documented rules more closely.

### Breaking changes

- **Python 3.11 or newer** is required (was 3.10).
- **Methods return models, not responses.** Every endpoint method returns a
  typed dataclass (`Message`, `Guild`, `list[Role]`, ...) instead of an
  aiohttp `ClientResponse`, so there's no more `await response.json()`.
  Endpoints that Discord answers with no content (204) return `None`. The
  raw JSON is still available as `model.raw`.
- **Options are passed straight through.** The per-method `valid_keys`
  allowlists are gone: keyword options are sent to Discord as given, so new
  Discord fields work without a library update.
- **Removed endpoints** that Discord no longer supports for bots:
  `create_guild`, `delete_guild`, `create_guild_from_template`, changing the
  vanity URL code, and creating, editing or syncing integrations.
- **Pins** use Discord's new `/messages/pins` endpoints, and
  `get_pinned_messages` returns a `MessagePins` page.
- **Permission fields** (`Role.permissions`, overwrite `allow`/`deny`, ...)
  are `Permissions` flags instead of strings. Methods that take permissions
  accept `Permissions`, `int` or `str`.
- **Path modules were renamed** to snake_case, and the misspelt
  `interationsPaths` is now `interactions`:
  `discord_limits.paths.channelPaths` is now `discord_limits.paths.channel`,
  and so on, with `paths.paths` now `paths.all_paths`. The classes
  (`ChannelPaths`, ...) and the client attributes (`client.channel`, ...)
  keep their names.
- **`worker_count` was removed** from `DiscordClient`. It has had no effect
  since the request queue was removed.
- **Unused `TypedDict`s were removed** from `discord_limits.types`
  (`RateLimitHeaders`, `DiscordResponse`, `ErrorResponse`, `BucketInfo`,
  `PathStr`, `BucketHash`, `RequestData`).
- Boolean query parameters are sent as `true`/`false`, as Discord expects.

### Added

- **`discord_limits.gateway`:** a `Gateway` that connects, identifies,
  heartbeats, and reconnects and resumes by itself. Handlers receive typed
  event models. It also has `wait_for`, `wait_until_ready`, presence and
  voice state updates, and member, soundboard and channel info requests. It
  backs off after failed connections and respects Discord's identify, send
  and payload size limits.
- **File uploads:** `File` and `files=` on message, webhook and interaction
  methods; `image_data()` for avatars, icons and emoji.
- **`Intents` and `Permissions` flags**, and `base_permissions()`,
  `channel_permissions()` and `Guild.permissions_for()` to work out a member's
  permissions, following Discord's rules (overwrites, timeouts, implicit
  permissions, threads).
- New endpoints: `bulk_ban`, `get_role`, `get_sticker_pack`,
  `create_guild_sticker` and `create_guild_emoji`.
- `modify_guild_member(remove_timeout=True)` ends a member's timeout.
- 91 models covering messages, guilds, channels, applications,
  webhooks, stickers, auto moderation, scheduled events, invites, audit logs
  and gateway events.
- `ClientClosed`, raised when a closed client is used; `GatewayClosed` for
  fatal gateway close codes.
- `py.typed`, so type checkers use the library's type hints.

### Fixed

- **Rate limit buckets** are keyed by Discord's bucket hash plus the route's
  major parameter (channel, guild or webhook), so routes sharing a bucket no
  longer get each other's limits.
- A global 429 pauses every route, not just the one that hit it.
- Interaction responses skip the global rate limit, as Discord exempts them.
- POST requests aren't retried after a 5xx, which could send a message twice.
- Audit log reasons are URL-encoded, so non-ASCII reasons work.
- Response bodies are read inside the rate limit bucket, so the connection is
  released straight away.

### Packaging

- Packaging moved to `pyproject.toml` (`setup.py` and `requirements.txt`
  removed). Wheels built from 2.x sources missed any new subpackages; every
  subpackage is now included.
- CI runs ruff, mypy, the tests on Python 3.11 to 3.14 (and Windows), the docs
  build and a package build. Releases are published to PyPI from GitHub
  releases.
