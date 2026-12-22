"""The :class:`Gateway`: a WebSocket connection that receives Discord events.

Notes
-----
The connection follows Discord's gateway lifecycle:

1. Connect, and receive ``HELLO`` with the heartbeat interval.
2. Send ``IDENTIFY`` to start a new session, or ``RESUME`` to carry on an
   existing one after a disconnect. Resuming replays the events missed
   while disconnected.
3. Send a heartbeat every interval. If Discord doesn't acknowledge one
   before the next is due, the connection is assumed dead ("zombied") and
   is closed and resumed.
4. On ``RECONNECT``, or when the connection drops, reconnect to the
   ``resume_gateway_url`` from ``READY`` and resume. On ``INVALID_SESSION``,
   wait 1-5 seconds and resume if Discord allows it, or identify again.
5. Close codes that can't be fixed by reconnecting (a bad token, intents the
   bot isn't allowed) raise :class:`~discord_limits.errors.GatewayClosed`.

See https://discord.com/developers/docs/events/gateway#connection-lifecycle
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import random
import sys
from contextlib import suppress
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Dict, List, Optional, Tuple

import aiohttp
from aiolimiter import AsyncLimiter

from ..errors import GatewayClosed, InvalidParams
from ..flags import Intents
from ..objects import SessionStartLimit, User
from .enums import FATAL_CLOSE_CODES, NO_RESUME_CLOSE_CODES, OpCode
from .events import parse_event

if TYPE_CHECKING:
    from ..client import DiscordClient

__all__ = ["Gateway"]

logger = logging.getLogger("discord_limits.gateway")

Handler = Callable[..., Awaitable[Any]]
Check = Callable[[Any], bool]

# The close code used when *we* drop the connection to reconnect. Anything
# other than 1000/1001 keeps the session alive on Discord's side, so it can
# be resumed.
_RECONNECT_CLOSE_CODE = 4000

# Discord allows 120 gateway sends per 60 seconds per connection, heartbeats
# included. Heartbeats bypass this limiter, so it leaves room for them.
_SENDS_PER_MINUTE = 110

# How long to wait for HELLO after connecting before giving up on the attempt.
_HELLO_TIMEOUT = 30.0


class Gateway:
    """A connection to Discord's gateway, for receiving events as they happen.

    Register handlers for the events you want, then call :meth:`connect`.
    It runs until :meth:`close` is called, reconnecting and resuming by
    itself whenever the connection drops.

    Parameters
    ----------
    client : DiscordClient
        A client with a bot token. Its HTTP session is reused for the
        WebSocket connection, and it is used to look up the gateway URL.
    intents : Intents
        The events to receive. Privileged intents (``GUILD_MEMBERS``,
        ``GUILD_PRESENCES`` and ``MESSAGE_CONTENT``) must also be enabled in
        the Developer Portal.
    shard : tuple of (int, int), optional
        ``(shard_id, shard_count)`` for a sharded bot. Leave out for a
        single connection, which works for bots in up to 2,500 servers.
    presence : dict, optional
        The bot's status when it connects, for example
        ``{"status": "online", "activities": [{"name": "with code", "type": 0}],
        "afk": False, "since": None}``. Change it later with
        :meth:`update_presence`.
    large_threshold : int, optional
        Servers with more members than this (50-250) only send online
        members in ``GUILD_CREATE``. Default 50.
    api_version : int, optional
        The gateway API version. Default 10.

    Attributes
    ----------
    intents : Intents
        The intents sent when identifying.
    shard : tuple of (int, int) or None
        The shard this connection is for.
    user : User or None
        The bot's own user, set once ``READY`` arrives.
    latency : float or None
        Seconds between the last heartbeat and its acknowledgement.

    Raises
    ------
    InvalidParams
        If the client doesn't have a bot token.

    Examples
    --------
    >>> client = DiscordClient(token)
    >>> gateway = Gateway(client, Intents.default() | Intents.MESSAGE_CONTENT)
    >>>
    >>> @gateway.on("MESSAGE_CREATE")
    ... async def on_message(message: Message):
    ...     if message.content == "!ping":
    ...         await client.channel.create_message(message.channel_id, "Pong!")
    >>>
    >>> await gateway.connect()
    """

    # Identifies are limited to one per 5 seconds per "bucket"
    # (shard_id % max_concurrency), shared by every connection in the
    # process. These are keyed by bucket.
    _identify_locks: Dict[int, asyncio.Lock] = {}
    _last_identify: Dict[int, float] = {}
    # Seconds between identifies in one bucket.
    _identify_interval: float = 5.0

    def __init__(
        self,
        client: "DiscordClient",
        intents: Intents,
        *,
        shard: Optional[Tuple[int, int]] = None,
        presence: Optional[Dict[str, Any]] = None,
        large_threshold: int = 50,
        api_version: int = 10,
    ) -> None:
        token = client.token
        if token is None or not token.startswith("Bot "):
            raise InvalidParams("The gateway needs a client with a bot token.")
        self._client = client
        # IDENTIFY takes the bare token, without the "Bot " prefix.
        self._token = token[len("Bot ") :]

        self.intents = Intents(intents)
        self.shard = shard
        self._presence = presence
        self._large_threshold = large_threshold
        self._api_version = api_version

        # Session state, kept across reconnects so the session can resume.
        self._session_id: Optional[str] = None
        self._resume_url: Optional[str] = None
        self._seq: Optional[int] = None
        self._gateway_url: Optional[str] = None
        self._session_start_limit: Optional[SessionStartLimit] = None

        # Connection state.
        self._ws: Optional[aiohttp.ClientWebSocketResponse] = None
        self._closing = False
        self._running = False
        self._acked = True
        # Set while the heartbeat task is closing a zombied connection.
        self._heartbeat_closing = False
        self._heartbeat_sent_at: Optional[float] = None
        self._failures = 0
        self._send_limiter = AsyncLimiter(_SENDS_PER_MINUTE, 60)

        self.user: Optional[User] = None
        self.latency: Optional[float] = None
        self._ready = asyncio.Event()

        # Event handlers and wait_for() futures, keyed by event name.
        self._handlers: Dict[str, List[Handler]] = {}
        self._waiters: Dict[str, List[Tuple["asyncio.Future[Any]", Optional[Check]]]] = {}
        # Strong references to running handler tasks: the event loop only
        # keeps weak ones, so an unreferenced task can vanish mid-run.
        self._tasks: set["asyncio.Task[Any]"] = set()

    # ------------------------------------------------------------------
    # Registering handlers
    # ------------------------------------------------------------------

    def on(self, event: str) -> Callable[[Handler], Handler]:
        """Register a coroutine to run whenever an event arrives.

        Parameters
        ----------
        event : str
            The event name, such as ``"MESSAGE_CREATE"`` (case doesn't
            matter). The handler gets the payload as a model where one
            exists (see :data:`~discord_limits.gateway.EVENT_MODELS`), or as
            a ``dict``. Use ``"*"`` to receive every event as
            ``(name, raw_dict)``.

        Returns
        -------
        callable
            A decorator that registers the function and returns it unchanged.

        Raises
        ------
        TypeError
            If the decorated function isn't a coroutine function.

        Examples
        --------
        >>> @gateway.on("GUILD_MEMBER_ADD")
        ... async def welcome(member: Member):
        ...     ...
        """
        name = event.upper()

        def decorator(func: Handler) -> Handler:
            if not inspect.iscoroutinefunction(func):
                raise TypeError("Event handlers must be coroutine functions (async def).")
            self._handlers.setdefault(name, []).append(func)
            return func

        return decorator

    def event(self, func: Handler) -> Handler:
        """Register a handler named after its event, such as ``on_message_create``.

        Parameters
        ----------
        func : callable
            A coroutine function called ``on_<event name>``.

        Returns
        -------
        callable
            ``func`` unchanged.

        Raises
        ------
        ValueError
            If the name doesn't start with ``on_``.

        Examples
        --------
        >>> @gateway.event
        ... async def on_ready(ready: Ready):
        ...     print("Logged in as", ready.user.username)
        """
        if not func.__name__.startswith("on_"):
            raise ValueError("Use a name like on_message_create, or gateway.on(name).")
        return self.on(func.__name__[len("on_") :])(func)

    def remove_handler(self, event: str, func: Handler) -> None:
        """Stop running a handler.

        Parameters
        ----------
        event : str
            The event it was registered for.
        func : callable
            The handler.

        Raises
        ------
        ValueError
            If the handler isn't registered for that event.
        """
        self._handlers.get(event.upper(), []).remove(func)

    async def wait_for(
        self,
        event: str,
        *,
        check: Optional[Check] = None,
        timeout: Optional[float] = None,
    ) -> Any:
        """Wait for the next event of a kind, optionally one that passes a check.

        Parameters
        ----------
        event : str
            The event name, such as ``"MESSAGE_REACTION_ADD"``.
        check : callable, optional
            Called with each payload (as passed to handlers). Only a payload
            it returns True for is accepted.
        timeout : float, optional
            Seconds to wait. None waits forever.

        Returns
        -------
        Any
            The event's payload.

        Raises
        ------
        asyncio.TimeoutError
            If ``timeout`` passes first.

        Examples
        --------
        >>> reaction = await gateway.wait_for(
        ...     "MESSAGE_REACTION_ADD",
        ...     check=lambda r: r.message_id == prompt.id and r.user_id == author_id,
        ...     timeout=300,
        ... )
        """
        name = event.upper()
        future: "asyncio.Future[Any]" = asyncio.get_running_loop().create_future()
        entry = (future, check)
        self._waiters.setdefault(name, []).append(entry)
        try:
            return await asyncio.wait_for(future, timeout)
        finally:
            # Cleans up after a timeout or cancellation; already removed if
            # the event arrived.
            with suppress(ValueError):
                self._waiters.get(name, []).remove(entry)

    async def wait_until_ready(self) -> None:
        """Wait until the first ``READY`` event has arrived."""
        await self._ready.wait()

    # ------------------------------------------------------------------
    # Running the connection
    # ------------------------------------------------------------------

    async def connect(self) -> None:
        """Connect and receive events until :meth:`close` is called.

        Disconnects are handled here: the connection is re-established and
        the session resumed, with an increasing delay between failed
        attempts (up to a minute).

        Raises
        ------
        GatewayClosed
            If Discord closes the connection with a code reconnecting can't
            fix, such as an invalid token or disallowed intents.
        RuntimeError
            If this gateway is already connected.
        """
        if self._running:
            raise RuntimeError("This gateway is already running.")
        self._running = True
        self._closing = False
        try:
            await self._refresh_gateway_info()
            while not self._closing:
                try:
                    await self._connect_once()
                except GatewayClosed:
                    raise
                except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as error:
                    if self._closing:
                        break
                    self._failures += 1
                    # Back off 2, 4, 8 ... seconds up to a minute, with
                    # jitter so many bots don't reconnect in lockstep.
                    delay = min(2**self._failures, 60) * random.uniform(0.5, 1.0)
                    logger.warning(
                        "Gateway connection failed (%s); retrying in %.1fs", error, delay
                    )
                    await asyncio.sleep(delay)
        finally:
            self._running = False
            self._ws = None

    async def close(self) -> None:
        """Disconnect and stop :meth:`connect`.

        The session is ended (close code 1000), so the next :meth:`connect`
        starts a new one. Handlers that are still running are left to
        finish.
        """
        self._closing = True
        self._clear_session()
        ws = self._ws
        if ws is not None and not ws.closed:
            await ws.close(code=1000)

    async def _connect_once(self) -> None:
        """Open one WebSocket connection and handle it until it closes.

        Raises
        ------
        GatewayClosed
            For a fatal close code.
        aiohttp.ClientError, asyncio.TimeoutError, OSError
            If the connection can't be made.
        """
        resume = self._session_id is not None and self._seq is not None
        base = (self._resume_url if resume else None) or self._gateway_url
        url = f"{base}?v={self._api_version}&encoding=json"
        session = await self._client._ensure_session()

        # max_msg_size=0: GUILD_CREATE for a big server can be several MB.
        # heartbeat=None: Discord's own heartbeat is used, not WebSocket pings.
        async with session.ws_connect(url, max_msg_size=0, heartbeat=None) as ws:
            self._ws = ws
            hello = await self._receive_hello(ws)
            if hello is None:
                return  # closed before HELLO; the caller's loop reconnects
            self._failures = 0

            self._acked = True
            self._heartbeat_closing = False
            heartbeat = asyncio.create_task(
                self._heartbeat_loop(ws, hello["heartbeat_interval"] / 1000)
            )
            try:
                if resume:
                    await self._resume(ws)
                else:
                    await self._identify(ws)
                await self._read_loop(ws)
            finally:
                if self._heartbeat_closing:
                    # The heartbeat task is closing the connection with a
                    # resumable code. Cancelling it now would interrupt
                    # aiohttp's close() before the close frame is sent, and
                    # leaving this block would then close with 1000, which
                    # ends the session. Let it finish instead.
                    await heartbeat
                else:
                    heartbeat.cancel()
                    with suppress(asyncio.CancelledError):
                        await heartbeat
                self._ws = None

        self._handle_close(ws.close_code)

    async def _receive_hello(
        self, ws: aiohttp.ClientWebSocketResponse
    ) -> Optional[Dict[str, Any]]:
        """Wait for the ``HELLO`` payload that starts every connection.

        Parameters
        ----------
        ws : aiohttp.ClientWebSocketResponse
            The new connection.

        Returns
        -------
        dict or None
            HELLO's ``d`` field, or None if the connection closed first.
        """
        msg = await ws.receive(timeout=_HELLO_TIMEOUT)
        if msg.type != aiohttp.WSMsgType.TEXT:
            return None
        payload = json.loads(msg.data)
        if payload.get("op") != OpCode.HELLO:
            logger.warning("Expected HELLO, got op %s", payload.get("op"))
            await ws.close(code=_RECONNECT_CLOSE_CODE)
            return None
        return payload["d"]

    async def _read_loop(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        """Handle messages until the connection closes.

        Parameters
        ----------
        ws : aiohttp.ClientWebSocketResponse
            The connection.
        """
        # aiohttp ends the iteration when a close frame arrives.
        async for msg in ws:
            if msg.type == aiohttp.WSMsgType.TEXT:
                await self._handle_payload(ws, json.loads(msg.data))
            elif msg.type == aiohttp.WSMsgType.ERROR:
                logger.warning("Gateway connection error: %s", ws.exception())
                break

    def _handle_close(self, code: Optional[int]) -> None:
        """Decide what to do after the connection closed.

        Parameters
        ----------
        code : int or None
            The close code.

        Raises
        ------
        GatewayClosed
            For a fatal close code.
        """
        if self._closing:
            return
        if code in FATAL_CLOSE_CODES:
            raise GatewayClosed(code, FATAL_CLOSE_CODES[code])
        if code in NO_RESUME_CLOSE_CODES:
            # The session can't be resumed: start a new one.
            self._clear_session()
        logger.info("Gateway closed (code %s); reconnecting", code)

    def _clear_session(self) -> None:
        """Forget the session, so the next connection identifies afresh."""
        self._session_id = None
        self._resume_url = None
        self._seq = None

    # ------------------------------------------------------------------
    # Incoming payloads
    # ------------------------------------------------------------------

    async def _handle_payload(
        self, ws: aiohttp.ClientWebSocketResponse, payload: Dict[str, Any]
    ) -> None:
        """Act on one payload from Discord.

        Parameters
        ----------
        ws : aiohttp.ClientWebSocketResponse
            The connection it arrived on.
        payload : dict
            The decoded payload.
        """
        op = payload.get("op")
        data: Any = payload.get("d")

        if op == OpCode.DISPATCH:
            # The sequence number is what RESUME replays from.
            if payload.get("s") is not None:
                self._seq = payload["s"]
            name = payload.get("t") or ""
            if name == "READY":
                self._session_id = data["session_id"]
                self._resume_url = data.get("resume_gateway_url") or None
                self.user = User.from_dict(data["user"])
                self._ready.set()
                logger.info("Gateway ready as %s", self.user.username)
            elif name == "RESUMED":
                logger.info("Gateway session resumed")
            self._dispatch(name, data)

        elif op == OpCode.HEARTBEAT:
            # Discord wants a heartbeat right now.
            await self._send_heartbeat(ws)

        elif op == OpCode.HEARTBEAT_ACK:
            self._acked = True
            if self._heartbeat_sent_at is not None:
                self.latency = asyncio.get_running_loop().time() - self._heartbeat_sent_at

        elif op == OpCode.RECONNECT:
            logger.info("Discord asked the gateway to reconnect")
            await ws.close(code=_RECONNECT_CLOSE_CODE)

        elif op == OpCode.INVALID_SESSION:
            # d is True when the session can still be resumed.
            if not data:
                self._clear_session()
            logger.info("Gateway session invalid (resumable: %s)", bool(data))
            # Discord asks for a random 1-5 second wait before trying again.
            await asyncio.sleep(random.uniform(1, 5))
            await ws.close(code=_RECONNECT_CLOSE_CODE)

    def _dispatch(self, name: str, data: Any) -> None:
        """Pass an event to its waiters and handlers.

        Parameters
        ----------
        name : str
            The event name.
        data : Any
            The raw payload.
        """
        for handler in self._handlers.get("*", ()):
            self._spawn(handler(name, data))

        parsed = parse_event(name, data)

        waiters = self._waiters.get(name)
        if waiters:
            for entry in list(waiters):
                future, check = entry
                if future.done():
                    waiters.remove(entry)
                    continue
                try:
                    matched = check is None or check(parsed)
                except Exception as error:  # a broken check fails its waiter
                    future.set_exception(error)
                    waiters.remove(entry)
                    continue
                if matched:
                    future.set_result(parsed)
                    waiters.remove(entry)

        for handler in self._handlers.get(name, ()):
            self._spawn(handler(parsed))

    def _spawn(self, coro: Awaitable[Any]) -> None:
        """Run a handler in its own task, so a slow one can't hold up others.

        Parameters
        ----------
        coro : awaitable
            The handler call.
        """
        task = asyncio.ensure_future(coro)
        self._tasks.add(task)
        task.add_done_callback(self._handler_done)

    def _handler_done(self, task: "asyncio.Task[Any]") -> None:
        """Forget a finished handler task and log any exception it raised.

        Parameters
        ----------
        task : asyncio.Task
            The finished task.
        """
        self._tasks.discard(task)
        if not task.cancelled() and task.exception() is not None:
            logger.error("Unhandled exception in event handler", exc_info=task.exception())

    # ------------------------------------------------------------------
    # Outgoing payloads
    # ------------------------------------------------------------------

    async def _heartbeat_loop(self, ws: aiohttp.ClientWebSocketResponse, interval: float) -> None:
        """Send heartbeats until the connection closes.

        Parameters
        ----------
        ws : aiohttp.ClientWebSocketResponse
            The connection.
        interval : float
            Seconds between heartbeats, from HELLO.
        """
        # The first heartbeat waits a random fraction of the interval, as
        # Discord asks, so reconnecting bots don't all beat at once.
        await asyncio.sleep(interval * random.random())
        while not ws.closed:
            if not self._acked:
                # The last heartbeat was never acknowledged: the connection
                # is dead even though it hasn't closed. Reconnect and resume.
                logger.warning("No heartbeat acknowledgement; reconnecting")
                self._heartbeat_closing = True
                await ws.close(code=_RECONNECT_CLOSE_CODE)
                return
            await self._send_heartbeat(ws)
            await asyncio.sleep(interval)

    async def _send_heartbeat(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        """Send one heartbeat carrying the last sequence number.

        Parameters
        ----------
        ws : aiohttp.ClientWebSocketResponse
            The connection.
        """
        self._acked = False
        self._heartbeat_sent_at = asyncio.get_running_loop().time()
        # Bypasses the send limiter: a delayed heartbeat gets the bot
        # disconnected, and the limiter leaves room for heartbeats.
        await ws.send_json({"op": OpCode.HEARTBEAT, "d": self._seq})

    async def _send(self, payload: Dict[str, Any], ws: Optional[aiohttp.ClientWebSocketResponse] = None) -> None:
        """Send a payload, respecting Discord's limit of 120 sends a minute.

        Parameters
        ----------
        payload : dict
            The payload.
        ws : aiohttp.ClientWebSocketResponse, optional
            The connection. Defaults to the current one.

        Raises
        ------
        RuntimeError
            If the gateway isn't connected.
        """
        ws = ws or self._ws
        if ws is None or ws.closed:
            raise RuntimeError("The gateway isn't connected.")
        async with self._send_limiter:
            await ws.send_json(payload)

    async def _identify(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        """Start a new session.

        Parameters
        ----------
        ws : aiohttp.ClientWebSocketResponse
            The connection.
        """
        await self._wait_for_identify_slot()
        data: Dict[str, Any] = {
            "token": self._token,
            "intents": int(self.intents),
            "properties": {
                "os": sys.platform,
                "browser": "discord_limits",
                "device": "discord_limits",
            },
            "large_threshold": self._large_threshold,
        }
        if self.shard is not None:
            data["shard"] = list(self.shard)
        if self._presence is not None:
            data["presence"] = self._presence
        await self._send({"op": OpCode.IDENTIFY, "d": data}, ws)

    async def _resume(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        """Carry on the previous session; Discord replays missed events.

        Parameters
        ----------
        ws : aiohttp.ClientWebSocketResponse
            The connection.
        """
        await self._send(
            {
                "op": OpCode.RESUME,
                "d": {"token": self._token, "session_id": self._session_id, "seq": self._seq},
            },
            ws,
        )

    async def _refresh_gateway_info(self) -> None:
        """Look up the gateway URL and how many sessions may be started."""
        info = await self._client.get_bot_gateway()
        self._gateway_url = info.url
        self._session_start_limit = info.session_start_limit

    async def _wait_for_identify_slot(self) -> None:
        """Wait until another IDENTIFY is allowed.

        Discord limits how many sessions a bot may start per day, and how
        often: one identify per 5 seconds per ``shard_id % max_concurrency``.
        """
        limit = self._session_start_limit
        if limit is not None and limit.remaining <= 0:
            # Out of session starts for today: wait for the reset.
            wait = limit.reset_after / 1000
            logger.warning("Session start limit reached; waiting %.0fs", wait)
            await asyncio.sleep(wait)
            await self._refresh_gateway_info()
            limit = self._session_start_limit

        concurrency = limit.max_concurrency if limit is not None else 1
        bucket = (self.shard[0] if self.shard else 0) % max(concurrency, 1)
        lock = Gateway._identify_locks.setdefault(bucket, asyncio.Lock())
        async with lock:
            loop = asyncio.get_running_loop()
            last = Gateway._last_identify.get(bucket)
            if last is not None:
                wait = last + Gateway._identify_interval - loop.time()
                if wait > 0:
                    await asyncio.sleep(wait)
            Gateway._last_identify[bucket] = loop.time()
        if limit is not None:
            limit.remaining -= 1

    # ------------------------------------------------------------------
    # Commands
    # ------------------------------------------------------------------

    async def update_presence(
        self,
        *,
        status: str = "online",
        activities: Optional[List[Dict[str, Any]]] = None,
        afk: bool = False,
        since: Optional[int] = None,
    ) -> None:
        """Change the bot's status and activity.

        Parameters
        ----------
        status : str, optional
            ``"online"``, ``"dnd"``, ``"idle"``, ``"invisible"`` or
            ``"offline"``. Default ``"online"``.
        activities : list of dict, optional
            For example ``[{"name": "with code", "type": 0}]``. Types:
            0 playing, 1 streaming, 2 listening, 3 watching, 4 custom
            (use ``state`` for the text), 5 competing.
        afk : bool, optional
            Whether the bot is AFK. Default False.
        since : int, optional
            Unix time in milliseconds when the bot went idle.

        Raises
        ------
        RuntimeError
            If the gateway isn't connected.
        """
        await self._send(
            {
                "op": OpCode.PRESENCE_UPDATE,
                "d": {
                    "since": since,
                    "activities": activities or [],
                    "status": status,
                    "afk": afk,
                },
            }
        )

    async def request_guild_members(
        self,
        guild_id: int,
        *,
        query: Optional[str] = "",
        limit: int = 0,
        user_ids: Optional[List[int]] = None,
        presences: bool = False,
        nonce: Optional[str] = None,
    ) -> None:
        """Ask for a server's members. They arrive as ``GUILD_MEMBERS_CHUNK`` events.

        Needs the ``GUILD_MEMBERS`` intent to list everyone (``query=""``
        with ``limit=0``), and ``GUILD_PRESENCES`` for ``presences=True``.

        Parameters
        ----------
        guild_id : int
            The server.
        query : str, optional
            Only members whose username starts with this. ``""`` with
            ``limit=0`` asks for every member. Ignored when ``user_ids`` is
            given.
        limit : int, optional
            The most members to send. Default 0 (no limit).
        user_ids : list of int, optional
            Specific members to fetch, up to 100.
        presences : bool, optional
            Include the members' presences. Default False.
        nonce : str, optional
            Up to 32 characters, sent back in each chunk so you can match
            the chunks to this request.

        Raises
        ------
        RuntimeError
            If the gateway isn't connected.
        """
        data: Dict[str, Any] = {"guild_id": str(guild_id), "limit": limit, "presences": presences}
        if user_ids is not None:
            data["user_ids"] = [str(u) for u in user_ids]
        else:
            data["query"] = query
        if nonce is not None:
            data["nonce"] = nonce
        await self._send({"op": OpCode.REQUEST_GUILD_MEMBERS, "d": data})

    async def update_voice_state(
        self,
        guild_id: int,
        channel_id: Optional[int],
        *,
        self_mute: bool = False,
        self_deaf: bool = False,
    ) -> None:
        """Join, move between or leave voice channels.

        This only changes the bot's voice state; sending or receiving audio
        needs a separate voice connection, which this library doesn't
        provide.

        Parameters
        ----------
        guild_id : int
            The server.
        channel_id : int or None
            The voice channel to join, or None to leave.
        self_mute : bool, optional
            Whether the bot is muted. Default False.
        self_deaf : bool, optional
            Whether the bot is deafened. Default False.

        Raises
        ------
        RuntimeError
            If the gateway isn't connected.
        """
        await self._send(
            {
                "op": OpCode.VOICE_STATE_UPDATE,
                "d": {
                    "guild_id": str(guild_id),
                    "channel_id": str(channel_id) if channel_id is not None else None,
                    "self_mute": self_mute,
                    "self_deaf": self_deaf,
                },
            }
        )

    # ------------------------------------------------------------------
    # Read-only state
    # ------------------------------------------------------------------

    @property
    def session_id(self) -> Optional[str]:
        """The current session's ID, or None before ``READY``."""
        return self._session_id

    @property
    def sequence(self) -> Optional[int]:
        """The sequence number of the last event received."""
        return self._seq

    @property
    def is_connected(self) -> bool:
        """Whether the WebSocket is currently open."""
        return self._ws is not None and not self._ws.closed
