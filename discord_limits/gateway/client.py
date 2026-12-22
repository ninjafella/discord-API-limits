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

Every connection that ends without reaching ``READY`` or ``RESUMED`` counts
as a failure, and failures back off (2, 4, 8 ... seconds, up to a minute)
before the next attempt. This keeps a misbehaving connection from using up
the bot's daily allowance of 1,000 identifies.

Only JSON encoding without compression is supported.

See https://docs.discord.com/developers/events/gateway#connection-lifecycle
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import random
import sys
import weakref
from contextlib import suppress
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Dict, List, Optional, Tuple

import aiohttp
from aiolimiter import AsyncLimiter
from yarl import URL

from ..errors import ClientClosed, GatewayClosed, InvalidParams, ServerError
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
# included. Heartbeats, IDENTIFY and RESUME bypass this limiter, so it
# leaves room for them.
_SENDS_PER_MINUTE = 110

# Presence updates have their own, tighter limit: 5 per 20 seconds.
_PRESENCE_UPDATES = 5
_PRESENCE_PERIOD = 20

# Sent payloads must not exceed 4096 bytes, or Discord closes with 4002.
_MAX_PAYLOAD_BYTES = 4096

# How long to wait for HELLO after connecting before giving up on the attempt.
_HELLO_TIMEOUT = 30.0

# The longest wait between failed connection attempts, in seconds.
_MAX_BACKOFF = 60

# Errors that mean "this attempt failed, try again later" rather than a bug
# or a fatal problem. ServerError covers a 5xx from the gateway URL lookup.
_RETRYABLE = (aiohttp.ClientError, asyncio.TimeoutError, OSError, ServerError)


class _IdentifyBucket:
    """The identify lock and last identify time for one rate-limit bucket.

    Attributes
    ----------
    lock : asyncio.Lock
        Held while a connection waits for its turn to identify.
    last : float or None
        ``loop.time()`` of the last identify in this bucket.
    """

    __slots__ = ("lock", "last")

    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.last: Optional[float] = None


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
        Discord asks sharded bots to start their shards in bucket order.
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
        If the client doesn't have a bot token, or ``large_threshold`` is
        outside 50-250.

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
    # (shard_id % max_concurrency), shared by every connection of a bot.
    # asyncio locks belong to one event loop, so the buckets are kept per
    # loop (dropped when the loop is garbage collected), then keyed by
    # (token, bucket) so two bots in one process don't slow each other down.
    _identify_buckets: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, Dict[Tuple[str, int], _IdentifyBucket]]" = (
        weakref.WeakKeyDictionary()
    )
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
        if not 50 <= large_threshold <= 250:
            raise InvalidParams("large_threshold must be between 50 and 250.")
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
        # Set by close() to cut short any wait in connect(). Created in
        # connect(), because asyncio objects belong to one event loop.
        self._stop: Optional[asyncio.Event] = None
        # True once the current connection reached READY or RESUMED.
        self._established = False
        self._acked = True
        # Set while the heartbeat task is closing a zombied connection.
        self._heartbeat_closing = False
        # Set when Discord asked for a heartbeat, so the regular beat
        # restarts its interval instead of declaring the connection dead.
        self._heartbeat_wake: Optional[asyncio.Event] = None
        self._heartbeat_sent_at: Optional[float] = None
        self._failures = 0
        # Replaced on every connection: the limits are per connection.
        self._send_limiter = AsyncLimiter(_SENDS_PER_MINUTE, 60)
        self._presence_limiter = AsyncLimiter(_PRESENCE_UPDATES, _PRESENCE_PERIOD)

        self.user: Optional[User] = None
        self.latency: Optional[float] = None
        # wait_until_ready() uses plain futures rather than an asyncio.Event,
        # so it works across event loops and can be reset per session.
        self._is_ready = False
        self._ready_waiters: List["asyncio.Future[None]"] = []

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
            The event it was registered for, such as ``"MESSAGE_CREATE"``.
            For a handler registered with :meth:`event`, this is its name
            without ``on_``.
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
            A plain (not async) function called with each payload, as passed
            to handlers. Only a payload it returns True for is accepted.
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
        ValueError
            If ``event`` is ``"*"``: wait for a specific event.
        TypeError
            If ``check`` is an async function. Its result would always be
            truthy, so every event would match.

        Examples
        --------
        >>> reaction = await gateway.wait_for(
        ...     "MESSAGE_REACTION_ADD",
        ...     check=lambda r: r.message_id == prompt.id and r.user_id == author_id,
        ...     timeout=300,
        ... )
        """
        name = event.upper()
        if name == "*":
            raise ValueError("wait_for() needs a specific event name, not '*'.")
        if check is not None and inspect.iscoroutinefunction(check):
            raise TypeError("wait_for()'s check must be a plain function, not async.")
        future: "asyncio.Future[Any]" = asyncio.get_running_loop().create_future()
        entry = (future, check)
        self._waiters.setdefault(name, []).append(entry)
        try:
            return await asyncio.wait_for(future, timeout)
        finally:
            # Cleans up after a timeout or cancellation; already removed if
            # the event arrived. Empty lists are dropped so they don't pile up.
            waiters = self._waiters.get(name, [])
            with suppress(ValueError):
                waiters.remove(entry)
            if not waiters:
                self._waiters.pop(name, None)

    async def wait_until_ready(self) -> None:
        """Wait until the current session's ``READY`` event has arrived.

        Returns straight away if it already has. After the session ends
        (on :meth:`close`, or when Discord makes the bot identify again),
        it waits for the next ``READY``.
        """
        if self._is_ready:
            return
        future: "asyncio.Future[None]" = asyncio.get_running_loop().create_future()
        self._ready_waiters.append(future)
        try:
            await future
        finally:
            with suppress(ValueError):
                self._ready_waiters.remove(future)

    def _set_ready(self, ready: bool) -> None:
        """Mark the session as ready or not, waking :meth:`wait_until_ready`."""
        self._is_ready = ready
        if ready:
            for future in self._ready_waiters:
                if not future.done():
                    future.set_result(None)
            self._ready_waiters.clear()

    # ------------------------------------------------------------------
    # Running the connection
    # ------------------------------------------------------------------

    async def connect(self) -> None:
        """Connect and receive events until :meth:`close` is called.

        Disconnects are handled here: the connection is re-established and
        the session resumed. Failed attempts back off, waiting longer each
        time (up to a minute).

        Raises
        ------
        GatewayClosed
            If Discord closes the connection with a code reconnecting can't
            fix, such as an invalid token or disallowed intents.
        InvalidParams
            If the IDENTIFY payload is over 4096 bytes (usually a very
            large ``presence``).
        Unauthorized
            If the token is rejected when looking up the gateway URL.
        ClientClosed
            If the :class:`DiscordClient` has been closed.
        RuntimeError
            If this gateway is already connected.
        """
        if self._running:
            raise RuntimeError("This gateway is already running.")
        self._running = True
        self._closing = False
        self._failures = 0
        self._stop = asyncio.Event()
        try:
            while not self._closing:
                try:
                    if self._gateway_url is None:
                        await self._refresh_gateway_info()
                    await self._connect_once()
                except (GatewayClosed, InvalidParams, ClientClosed):
                    raise
                except _RETRYABLE as error:
                    if self._closing:
                        break
                    self._failures += 1
                    logger.warning("Gateway connection failed: %r", error)
                else:
                    if self._established:
                        self._failures = 0
                    else:
                        # Closed before READY or RESUMED: back off, so a
                        # connection that keeps failing straight away
                        # doesn't spin or burn through identifies.
                        self._failures += 1
                if self._failures and not self._closing:
                    await self._backoff()
        finally:
            self._running = False
            self._ws = None
            self._stop = None

    async def close(self) -> None:
        """Disconnect and stop :meth:`connect`.

        The session is ended (close code 1000), so the next :meth:`connect`
        starts a new one. :meth:`connect` returns soon after, even if it was
        between attempts or in the middle of connecting. Handlers that are
        still running are left to finish.
        """
        self._closing = True
        self._clear_session()
        if self._stop is not None:
            self._stop.set()
        ws = self._ws
        if ws is not None and not ws.closed:
            await ws.close(code=1000)

    async def _sleep(self, delay: float) -> None:
        """Sleep, but wake early if :meth:`close` is called.

        Parameters
        ----------
        delay : float
            Seconds to sleep.
        """
        if self._stop is None:
            await asyncio.sleep(delay)
            return
        with suppress(asyncio.TimeoutError):
            await asyncio.wait_for(self._stop.wait(), delay)

    async def _backoff(self) -> None:
        """Wait before the next connection attempt, longer after each failure."""
        # 2, 4, 8 ... seconds up to a minute, with jitter so many bots don't
        # reconnect in lockstep.
        delay = min(2**self._failures, _MAX_BACKOFF) * random.uniform(0.5, 1.0)
        logger.info("Reconnecting to the gateway in %.1fs", delay)
        await self._sleep(delay)

    async def _connect_once(self) -> None:
        """Open one WebSocket connection and handle it until it closes.

        Raises
        ------
        GatewayClosed
            For a fatal close code.
        aiohttp.ClientError, asyncio.TimeoutError, OSError
            If the connection can't be made.
        """
        self._established = False
        resume = self._session_id is not None and self._seq is not None
        if not resume:
            # Wait for an identify slot *before* connecting: Discord drops a
            # connection that doesn't identify soon after HELLO, and the
            # wait can be long (5 seconds per shard, or hours if the daily
            # session limit is used up).
            await self._wait_for_identify_slot()
            if self._closing:
                return

        base = (self._resume_url if resume else None) or self._gateway_url
        url = URL(str(base)).update_query(v=self._api_version, encoding="json")
        session = await self._client._ensure_session()

        # Fresh per-connection state.
        self._send_limiter = AsyncLimiter(_SENDS_PER_MINUTE, 60)
        self._presence_limiter = AsyncLimiter(_PRESENCE_UPDATES, _PRESENCE_PERIOD)
        self._acked = True
        self._heartbeat_closing = False
        self._heartbeat_wake = asyncio.Event()

        # max_msg_size=0: GUILD_CREATE for a big server can be several MB.
        # heartbeat=None: Discord's own heartbeat is used, not WebSocket pings.
        async with session.ws_connect(url, max_msg_size=0, heartbeat=None) as ws:
            self._ws = ws
            heartbeat: Optional["asyncio.Task[None]"] = None
            try:
                # close() may have run while the handshake was in progress,
                # when there was no connection for it to close.
                if self._closing:
                    return
                interval = await self._receive_hello(ws)
                if interval is not None:
                    heartbeat = asyncio.create_task(self._heartbeat_loop(ws, interval))
                    if resume:
                        await self._resume(ws)
                    else:
                        await self._identify(ws)
                    await self._read_loop(ws)
            finally:
                if heartbeat is not None:
                    if self._heartbeat_closing:
                        # The heartbeat task is closing the connection with a
                        # resumable code. Cancelling it now would interrupt
                        # aiohttp's close() before the close frame is sent.
                        # Let it finish instead.
                        await heartbeat
                    else:
                        heartbeat.cancel()
                        with suppress(asyncio.CancelledError):
                            await heartbeat
                if not ws.closed:
                    # Leaving the block would otherwise close with 1000,
                    # which ends the session. Keep it resumable unless we're
                    # shutting down.
                    await ws.close(code=1000 if self._closing else _RECONNECT_CLOSE_CODE)
                self._ws = None

        self._handle_close(ws.close_code)

    async def _receive_hello(self, ws: aiohttp.ClientWebSocketResponse) -> Optional[float]:
        """Wait for the ``HELLO`` payload that starts every connection.

        Parameters
        ----------
        ws : aiohttp.ClientWebSocketResponse
            The new connection.

        Returns
        -------
        float or None
            The heartbeat interval in seconds, or None if the connection
            closed first or the first payload wasn't a valid HELLO (the
            connection is then closed).
        """
        msg = await ws.receive(timeout=_HELLO_TIMEOUT)
        if msg.type != aiohttp.WSMsgType.TEXT:
            return None
        try:
            payload = json.loads(msg.data)
            if payload.get("op") != OpCode.HELLO:
                raise ValueError(f"expected HELLO, got op {payload.get('op')}")
            return float(payload["d"]["heartbeat_interval"]) / 1000
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            logger.warning("Bad HELLO from the gateway (%s); reconnecting", error)
            await ws.close(code=_RECONNECT_CLOSE_CODE)
            return None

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
                try:
                    payload = json.loads(msg.data)
                except ValueError:
                    logger.warning("Ignoring a gateway message that isn't valid JSON")
                    continue
                if not isinstance(payload, dict):
                    logger.warning("Ignoring a gateway message that isn't an object")
                    continue
                try:
                    await self._handle_payload(ws, payload)
                except (KeyError, TypeError, ValueError, AttributeError):
                    # One malformed payload shouldn't end the connection.
                    logger.exception("Couldn't handle gateway payload (op %s)", payload.get("op"))
            elif msg.type == aiohttp.WSMsgType.BINARY:
                logger.warning("Ignoring a binary gateway message (compression isn't supported)")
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
        if code == _RECONNECT_CLOSE_CODE:
            logger.info("Gateway closed (code %s); reconnecting", code)
        else:
            logger.warning("Gateway closed (code %s); reconnecting", code)

    def _clear_session(self) -> None:
        """Forget the session, so the next connection identifies afresh."""
        self._session_id = None
        self._resume_url = None
        self._seq = None
        self._set_ready(False)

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
                try:
                    session_id = data["session_id"]
                    user = User.from_dict(data["user"])
                except Exception:
                    # Without a session there's nothing to resume or run:
                    # start again.
                    logger.exception("Malformed READY; reconnecting")
                    await ws.close(code=_RECONNECT_CLOSE_CODE)
                    return
                self._session_id = session_id
                self._resume_url = data.get("resume_gateway_url") or None
                self.user = user
                self._established = True
                self._failures = 0
                self._set_ready(True)
                logger.info("Gateway ready as %s", user.username)
            elif name == "RESUMED":
                self._established = True
                self._failures = 0
                logger.info("Gateway session resumed")
            self._dispatch(name, data)

        elif op == OpCode.HEARTBEAT:
            # Discord wants a heartbeat right now. Afterwards the regular
            # beat restarts its interval, so it doesn't mistake the missing
            # acknowledgement of this one for a dead connection.
            await self._send_heartbeat(ws)
            if self._heartbeat_wake is not None:
                self._heartbeat_wake.set()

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
            await self._sleep(random.uniform(1, 5))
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
            self._spawn(handler, name, data)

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
            self._spawn(handler, parsed)

    def _spawn(self, handler: Handler, *args: Any) -> None:
        """Run a handler in its own task, so a slow one can't hold up others.

        The handler is called inside the task, so even an error from
        calling it (such as the wrong number of parameters) is logged
        rather than stopping the connection.

        Parameters
        ----------
        handler : callable
            The handler.
        *args
            Its arguments.
        """

        async def run() -> None:
            await handler(*args)

        task = asyncio.ensure_future(run())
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
        try:
            # The first heartbeat waits a random fraction of the interval,
            # as Discord asks, so reconnecting bots don't all beat at once.
            await self._wait_heartbeat_interval(interval * random.random())
            while not ws.closed:
                if not self._acked:
                    # The last heartbeat was never acknowledged: the
                    # connection is dead even though it hasn't closed.
                    logger.warning("No heartbeat acknowledgement; reconnecting")
                    break
                await self._send_heartbeat(ws)
                await self._wait_heartbeat_interval(interval)
            else:
                return  # the connection closed by itself
        except asyncio.CancelledError:
            raise
        except Exception:
            # Usually a send on a connection that just dropped. Close it so
            # the read loop ends and the bot reconnects.
            logger.exception("Gateway heartbeat failed; reconnecting")
        # Close with a resumable code. The flag tells _connect_once to let
        # this finish rather than cancel it mid-close.
        self._heartbeat_closing = True
        if not ws.closed:
            await ws.close(code=_RECONNECT_CLOSE_CODE)

    async def _wait_heartbeat_interval(self, delay: float) -> None:
        """Wait for the next regular heartbeat.

        If Discord asks for a heartbeat in the meantime (op 1), the wait
        starts again from that heartbeat.

        Parameters
        ----------
        delay : float
            Seconds to wait.
        """
        wake = self._heartbeat_wake
        if wake is None:
            await asyncio.sleep(delay)
            return
        while True:
            try:
                await asyncio.wait_for(wake.wait(), delay)
            except asyncio.TimeoutError:
                return
            wake.clear()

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
        await self._send_now(ws, {"op": OpCode.HEARTBEAT, "d": self._seq})

    @staticmethod
    async def _send_now(ws: aiohttp.ClientWebSocketResponse, payload: Dict[str, Any]) -> None:
        """Send a payload straight away, checking Discord's size limit.

        Parameters
        ----------
        ws : aiohttp.ClientWebSocketResponse
            The connection.
        payload : dict
            The payload.

        Raises
        ------
        InvalidParams
            If the payload is over 4096 bytes once encoded.
        """
        text = json.dumps(payload, separators=(",", ":"))
        if len(text.encode()) > _MAX_PAYLOAD_BYTES:
            raise InvalidParams(
                f"Gateway payloads must be at most {_MAX_PAYLOAD_BYTES} bytes "
                f"(op {payload.get('op')} was {len(text.encode())})."
            )
        await ws.send_str(text)

    async def _send(self, payload: Dict[str, Any], limiter: Optional[AsyncLimiter] = None) -> None:
        """Send a command, respecting Discord's limit of 120 sends a minute.

        Parameters
        ----------
        payload : dict
            The payload.
        limiter : AsyncLimiter, optional
            An extra, tighter limiter for this kind of command.

        Raises
        ------
        RuntimeError
            If the gateway isn't connected.
        InvalidParams
            If the payload is over 4096 bytes once encoded.
        """
        if self._ws is None or self._ws.closed:
            raise RuntimeError("The gateway isn't connected.")
        if limiter is not None:
            await limiter.acquire()
        async with self._send_limiter:
            # Read the connection only now: it may have been replaced while
            # this waited for the limiter.
            ws = self._ws
            if ws is None or ws.closed:
                raise RuntimeError("The gateway isn't connected.")
            await self._send_now(ws, payload)

    async def _identify(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        """Start a new session.

        The identify slot was already taken in :meth:`_connect_once`.

        Parameters
        ----------
        ws : aiohttp.ClientWebSocketResponse
            The connection.
        """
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
        # IDENTIFY and RESUME skip the command limiter, so a burst of
        # commands queued during a reconnect can't hold them up.
        await self._send_now(ws, {"op": OpCode.IDENTIFY, "d": data})

    async def _resume(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        """Carry on the previous session; Discord replays missed events.

        Parameters
        ----------
        ws : aiohttp.ClientWebSocketResponse
            The connection.
        """
        await self._send_now(
            ws,
            {
                "op": OpCode.RESUME,
                "d": {"token": self._token, "session_id": self._session_id, "seq": self._seq},
            },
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
        Returns early if :meth:`close` is called.
        """
        limit = self._session_start_limit
        if limit is not None and limit.remaining <= 0:
            # Out of session starts for today: wait for the reset.
            wait = limit.reset_after / 1000
            logger.warning("Session start limit reached; waiting %.0fs", wait)
            await self._sleep(wait)
            if self._closing:
                return
            await self._refresh_gateway_info()
            limit = self._session_start_limit

        concurrency = limit.max_concurrency if limit is not None else 1
        bucket_id = (self.shard[0] if self.shard else 0) % max(concurrency, 1)
        loop = asyncio.get_running_loop()
        buckets = Gateway._identify_buckets.setdefault(loop, {})
        bucket = buckets.setdefault((self._token, bucket_id), _IdentifyBucket())
        async with bucket.lock:
            if bucket.last is not None:
                wait = bucket.last + Gateway._identify_interval - loop.time()
                if wait > 0:
                    await self._sleep(wait)
                    if self._closing:
                        return
            bucket.last = loop.time()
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

        Discord allows 5 presence updates per 20 seconds; further calls wait
        their turn.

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
        InvalidParams
            If the payload is over 4096 bytes.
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
            },
            self._presence_limiter,
        )

    async def request_guild_members(
        self,
        guild_id: int,
        *,
        query: str = "",
        limit: int = 0,
        user_ids: Optional[List[int]] = None,
        presences: bool = False,
        nonce: Optional[str] = None,
    ) -> None:
        """Ask for a server's members. They arrive as ``GUILD_MEMBERS_CHUNK`` events.

        Needs the ``GUILD_MEMBERS`` intent to list everyone (``query=""``
        with ``limit=0``), and ``GUILD_PRESENCES`` for ``presences=True``.

        Discord rate limits this per server. A request that is refused gets
        a ``RATE_LIMITED`` event with ``retry_after`` (seconds) and the
        request's ``guild_id`` and ``nonce`` in ``meta``.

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
            Up to 32 bytes, sent back in each chunk so you can match the
            chunks to this request.

        Raises
        ------
        RuntimeError
            If the gateway isn't connected.
        InvalidParams
            If more than 100 ``user_ids`` are given, or ``nonce`` is over
            32 bytes.
        """
        data: Dict[str, Any] = {"guild_id": str(guild_id), "limit": limit, "presences": presences}
        if user_ids is not None:
            if len(user_ids) > 100:
                raise InvalidParams("request_guild_members takes at most 100 user_ids.")
            data["user_ids"] = [str(u) for u in user_ids]
        else:
            data["query"] = query
        if nonce is not None:
            if len(nonce.encode()) > 32:
                raise InvalidParams("The nonce must be at most 32 bytes.")
            data["nonce"] = nonce
        await self._send({"op": OpCode.REQUEST_GUILD_MEMBERS, "d": data})

    async def request_soundboard_sounds(self, guild_ids: List[int]) -> None:
        """Ask for servers' soundboard sounds.

        They arrive as one ``SOUNDBOARD_SOUNDS`` event per server.

        Parameters
        ----------
        guild_ids : list of int
            The servers.

        Raises
        ------
        RuntimeError
            If the gateway isn't connected.
        """
        await self._send(
            {
                "op": OpCode.REQUEST_SOUNDBOARD_SOUNDS,
                "d": {"guild_ids": [str(g) for g in guild_ids]},
            }
        )

    async def request_channel_info(
        self, guild_id: int, fields: Optional[List[str]] = None
    ) -> None:
        """Ask for extra information about a server's channels.

        It arrives as a ``CHANNEL_INFO`` event.

        Parameters
        ----------
        guild_id : int
            The server.
        fields : list of str, optional
            What to include: ``"status"`` (voice channel statuses) and/or
            ``"voice_start_time"``. Default both.

        Raises
        ------
        RuntimeError
            If the gateway isn't connected.
        """
        await self._send(
            {
                "op": OpCode.REQUEST_CHANNEL_INFO,
                "d": {
                    "guild_id": str(guild_id),
                    "fields": fields if fields is not None else ["status", "voice_start_time"],
                },
            }
        )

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
