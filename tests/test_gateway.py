"""Tests for the gateway connection, against a scripted fake gateway server.

Each test gives the fake server a *script*: a coroutine run once per
connection that plays Discord's side (send HELLO, read IDENTIFY, send
events, close with a code, ...). The real :class:`Gateway` connects to it.
"""

import asyncio
import json
import logging

import pytest
from aiohttp import WSMsgType, web
from aiohttp.test_utils import TestServer

import discord_limits
from discord_limits import Intents
from discord_limits.errors import GatewayClosed, InvalidParams
from discord_limits.gateway import Gateway, OpCode
from discord_limits.gateway import client as gateway_module
from discord_limits.objects import Message, Ready

USER = {"id": "765664194770239531", "username": "Googly"}
MESSAGE = {
    "id": "10",
    "channel_id": "20",
    "author": {"id": "30", "username": "someone"},
    "content": "!ping",
    "timestamp": "2026-12-22T18:00:00+00:00",
}


def ready(session_id="sess-1"):
    return {
        "v": 10,
        "user": USER,
        "guilds": [{"id": "1", "unavailable": True}],
        "session_id": session_id,
        "resume_gateway_url": "RESUME_URL",  # replaced with the server's URL
        "application": {"id": USER["id"], "flags": 0},
    }


class Conn:
    """Discord's side of one WebSocket connection."""

    def __init__(self, ws, path):
        self.ws = ws
        self.path = path
        self.heartbeats = []  # the d value of each heartbeat received
        self.ack = True  # reply to heartbeats with HEARTBEAT_ACK
        self.close_code = None  # the code the client closed with

    async def send(self, op, d=None, t=None, s=None):
        await self.ws.send_json({"op": op, "d": d, "t": t, "s": s})

    async def hello(self, interval_ms=60_000):
        await self.send(OpCode.HELLO, {"heartbeat_interval": interval_ms})

    async def dispatch(self, t, d, s):
        await self.send(OpCode.DISPATCH, d, t, s)

    async def recv(self):
        """The next payload that isn't a heartbeat (heartbeats are recorded)."""
        while True:
            msg = await self.ws.receive()
            if msg.type != WSMsgType.TEXT:
                if msg.type == WSMsgType.CLOSE:
                    self.close_code = msg.data
                return None
            payload = json.loads(msg.data)
            if payload["op"] == OpCode.HEARTBEAT:
                self.heartbeats.append(payload["d"])
                if self.ack:
                    await self.send(OpCode.HEARTBEAT_ACK)
                continue
            return payload

    async def serve(self):
        """Keep answering heartbeats until the client closes the connection."""
        while await self.recv() is not None:
            pass


class FakeDiscord:
    """A fake REST + gateway server. ``script(conn, index)`` runs per connection."""

    def __init__(self, script):
        self.script = script
        self.conns = []
        self.closed_by_client = []  # close codes the client sent

    async def gateway_bot(self, request):
        return web.json_response(
            {
                "url": self.ws_url("/gateway"),
                "shards": 1,
                "session_start_limit": {
                    "total": 1000,
                    "remaining": 999,
                    "reset_after": 0,
                    "max_concurrency": 1,
                },
            }
        )

    async def websocket(self, request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        conn = Conn(ws, request.path)
        self.conns.append(conn)
        await self.script(conn, len(self.conns) - 1)
        if conn.close_code is not None:
            self.closed_by_client.append(conn.close_code)
        return ws

    def ws_url(self, path):
        return str(self.server.make_url(path)).replace("http://", "ws://")


@pytest.fixture(autouse=True)
def fast_gateway(monkeypatch):
    """Skip Discord's 5s identify spacing and 1-5s invalid-session wait."""
    monkeypatch.setattr(Gateway, "_identify_interval", 0.0)
    monkeypatch.setattr(Gateway, "_last_identify", {})
    monkeypatch.setattr(Gateway, "_identify_locks", {})
    monkeypatch.setattr(gateway_module.random, "uniform", lambda a, b: 0.0)


@pytest.fixture
async def fake_discord():
    """Start a FakeDiscord with the given script; returns (fake, client)."""
    started = []

    async def start(script):
        fake = FakeDiscord(script)
        app = web.Application()
        app.router.add_get("/gateway/bot", fake.gateway_bot)
        app.router.add_get("/gateway", fake.websocket)
        app.router.add_get("/resume", fake.websocket)
        fake.server = TestServer(app)
        await fake.server.start_server()
        client = discord_limits.DiscordClient("TOKEN123", "bot", suppress_warnings=True)
        client._base_url = str(fake.server.make_url("")).rstrip("/")
        started.append((fake, client))
        return fake, client

    yield start
    for fake, client in started:
        await client.close()
        await fake.server.close()


def ready_for(fake, session_id="sess-1"):
    data = ready(session_id)
    data["resume_gateway_url"] = fake.ws_url("/resume")
    return data


async def run_until(gateway, condition, timeout=5.0):
    """Run gateway.connect() in the background until condition() is true."""
    task = asyncio.create_task(gateway.connect())
    try:
        async with asyncio.timeout(timeout):
            while not condition():
                if task.done():
                    task.result()  # re-raise whatever stopped it
                    raise AssertionError("connect() stopped early")
                await asyncio.sleep(0.01)
    finally:
        await gateway.close()
        try:
            async with asyncio.timeout(2):
                await task
        except GatewayClosed:
            pass
    return task


# --- Identify and dispatch --------------------------------------------------


async def test_identify_payload_and_ready(fake_discord):
    received = {}

    async def script(conn, index):
        await conn.hello()
        received["identify"] = await conn.recv()
        await conn.dispatch("READY", ready_for(fake), 1)
        await conn.serve()

    fake, client = await fake_discord(script)
    intents = Intents.default() | Intents.MESSAGE_CONTENT
    presence = {"status": "online", "activities": [{"name": "tests", "type": 0}], "afk": False, "since": None}
    gateway = Gateway(client, intents, shard=(0, 1), presence=presence)
    ready_events = []

    @gateway.on("READY")
    async def on_ready(data):
        ready_events.append((data, gateway.session_id))

    await run_until(gateway, lambda: ready_events)

    identify = received["identify"]
    assert identify["op"] == OpCode.IDENTIFY
    d = identify["d"]
    assert d["token"] == "TOKEN123"  # no "Bot " prefix
    assert d["intents"] == int(intents)
    assert set(d["properties"]) == {"os", "browser", "device"}  # not the old $os
    assert d["shard"] == [0, 1]
    assert d["presence"] == presence
    assert isinstance(ready_events[0][0], Ready)
    assert ready_events[0][1] == "sess-1"
    assert gateway.user.username == "Googly"


async def test_events_reach_handlers_as_models(fake_discord):
    async def script(conn, index):
        await conn.hello()
        await conn.recv()
        await conn.dispatch("READY", ready_for(fake), 1)
        await conn.dispatch("MESSAGE_CREATE", MESSAGE, 2)
        await conn.dispatch("SOMETHING_NEW", {"x": 1}, 3)
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    messages, unknown, everything = [], [], []

    @gateway.event
    async def on_message_create(message):
        messages.append(message)

    @gateway.on("something_new")
    async def on_new(data):
        unknown.append(data)

    @gateway.on("*")
    async def on_any(name, data):
        everything.append(name)

    seq = []
    await run_until(gateway, lambda: messages and unknown and not seq.append(gateway.sequence) and seq[-1] == 3)
    assert isinstance(messages[0], Message) and messages[0].content == "!ping"
    assert unknown == [{"x": 1}]  # events without a model arrive as dicts
    assert everything[:3] == ["READY", "MESSAGE_CREATE", "SOMETHING_NEW"]


async def test_unparseable_payload_falls_back_to_dict(fake_discord):
    async def script(conn, index):
        await conn.hello()
        await conn.recv()
        await conn.dispatch("MESSAGE_UPDATE", {"id": "10", "channel_id": "20"}, 1)
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    updates = []

    @gateway.on("MESSAGE_UPDATE")
    async def on_update(data):
        updates.append(data)

    await run_until(gateway, lambda: updates)
    assert updates == [{"id": "10", "channel_id": "20"}]


async def test_handler_errors_are_logged_and_others_still_run(fake_discord, caplog):
    async def script(conn, index):
        await conn.hello()
        await conn.recv()
        await conn.dispatch("MESSAGE_CREATE", MESSAGE, 1)
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    ran = []

    @gateway.on("MESSAGE_CREATE")
    async def broken(message):
        raise RuntimeError("boom")

    @gateway.on("MESSAGE_CREATE")
    async def fine(message):
        ran.append(message.id)

    with caplog.at_level(logging.ERROR, logger="discord_limits.gateway"):
        await run_until(gateway, lambda: ran and "boom" in caplog.text)
    assert ran == [10]


async def test_wait_for_with_check_and_timeout(fake_discord):
    async def script(conn, index):
        await conn.hello()
        await conn.recv()
        await asyncio.sleep(0.05)
        await conn.dispatch("MESSAGE_CREATE", {**MESSAGE, "id": "1"}, 1)
        await conn.dispatch("MESSAGE_CREATE", {**MESSAGE, "id": "2"}, 2)
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    task = asyncio.create_task(gateway.connect())
    try:
        message = await gateway.wait_for(
            "message_create", check=lambda m: m.id == 2, timeout=5
        )
        assert message.id == 2
        with pytest.raises(asyncio.TimeoutError):
            await gateway.wait_for("GUILD_CREATE", timeout=0.05)
        assert gateway._waiters["GUILD_CREATE"] == []  # cleaned up
    finally:
        await gateway.close()
        await task


# --- Heartbeats -------------------------------------------------------------


async def test_heartbeats_carry_the_sequence_as_an_int(fake_discord):
    async def script(conn, index):
        await conn.hello(interval_ms=50)
        await conn.recv()
        await conn.dispatch("READY", ready_for(fake), 5)
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    await run_until(gateway, lambda: fake.conns and 5 in fake.conns[0].heartbeats)
    beats = fake.conns[0].heartbeats
    assert all(b is None or isinstance(b, int) for b in beats)
    assert gateway.latency is not None


async def test_heartbeat_requested_by_discord_is_sent_straight_away(fake_discord):
    async def script(conn, index):
        await conn.hello()  # a long interval, so only the requested beat is sent
        await conn.recv()
        await conn.dispatch("READY", ready_for(fake), 7)
        await conn.send(OpCode.HEARTBEAT)
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    await run_until(gateway, lambda: fake.conns and fake.conns[0].heartbeats)
    assert fake.conns[0].heartbeats[0] == 7


async def test_missing_heartbeat_ack_reconnects_and_resumes(fake_discord):
    received = []

    async def script(conn, index):
        await conn.hello(interval_ms=50)
        first = await conn.recv()
        received.append(first)
        if index == 0:
            conn.ack = False  # a "zombie" connection: beats go unanswered
            await conn.dispatch("READY", ready_for(fake), 3)
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    await run_until(gateway, lambda: len(received) >= 2)

    assert received[1]["op"] == OpCode.RESUME
    assert received[1]["d"] == {"token": "TOKEN123", "session_id": "sess-1", "seq": 3}
    assert fake.conns[1].path == "/resume"  # resume_gateway_url from READY
    assert fake.conns[0].close_code not in (1000, 1001)  # keeps the session


# --- Reconnecting -----------------------------------------------------------


async def test_reconnect_opcode_resumes_at_resume_url(fake_discord):
    received = []

    async def script(conn, index):
        await conn.hello()
        received.append(await conn.recv())
        if index == 0:
            await conn.dispatch("READY", ready_for(fake), 1)
            await conn.dispatch("MESSAGE_CREATE", MESSAGE, 2)
            await conn.send(OpCode.RECONNECT)
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    await run_until(gateway, lambda: len(received) >= 2)
    assert received[1]["op"] == OpCode.RESUME and received[1]["d"]["seq"] == 2
    assert fake.conns[1].path == "/resume"


async def test_dropped_connection_resumes(fake_discord):
    received = []

    async def script(conn, index):
        await conn.hello()
        received.append(await conn.recv())
        if index == 0:
            await conn.dispatch("READY", ready_for(fake), 4)
            await conn.ws.close(code=4000)  # "unknown error": resumable
            return
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    await run_until(gateway, lambda: len(received) >= 2)
    assert received[1]["op"] == OpCode.RESUME and received[1]["d"]["seq"] == 4


@pytest.mark.parametrize("resumable, expected_op", [(True, OpCode.RESUME), (False, OpCode.IDENTIFY)])
async def test_invalid_session(fake_discord, resumable, expected_op):
    received = []

    async def script(conn, index):
        await conn.hello()
        received.append(await conn.recv())
        if index == 0:
            await conn.dispatch("READY", ready_for(fake), 1)
            await conn.send(OpCode.INVALID_SESSION, resumable)
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    await run_until(gateway, lambda: len(received) >= 2)
    assert received[1]["op"] == expected_op
    if expected_op == OpCode.IDENTIFY:
        assert fake.conns[1].path == "/gateway"  # a new session starts at the main URL


async def test_session_timeout_close_code_identifies_again(fake_discord):
    received = []

    async def script(conn, index):
        await conn.hello()
        received.append(await conn.recv())
        if index == 0:
            await conn.dispatch("READY", ready_for(fake), 1)
            await conn.ws.close(code=4009)  # session timed out: can't resume
            return
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    await run_until(gateway, lambda: len(received) >= 2)
    assert received[1]["op"] == OpCode.IDENTIFY


async def test_fatal_close_code_raises(fake_discord):
    async def script(conn, index):
        await conn.hello()
        await conn.recv()
        await conn.ws.close(code=4014)  # disallowed intents

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.all())
    with pytest.raises(GatewayClosed) as info:
        async with asyncio.timeout(5):
            await gateway.connect()
    assert info.value.code == 4014
    assert "Developer Portal" in info.value.reason
    assert len(fake.conns) == 1  # no pointless reconnect attempts


async def test_close_ends_the_session(fake_discord):
    async def script(conn, index):
        await conn.hello()
        await conn.recv()
        await conn.dispatch("READY", ready_for(fake), 1)
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())
    task = asyncio.create_task(gateway.connect())
    await gateway.wait_until_ready()
    await gateway.close()
    async with asyncio.timeout(2):
        await task  # connect() returns instead of reconnecting
    assert fake.conns[0].close_code == 1000
    assert gateway.session_id is None
    assert len(fake.conns) == 1


# --- Commands ---------------------------------------------------------------


async def test_update_presence_sends_opcode_3(fake_discord):
    received = []

    async def script(conn, index):
        await conn.hello()
        await conn.recv()
        await conn.dispatch("READY", ready_for(fake), 1)
        received.append(await conn.recv())
        await conn.serve()

    fake, client = await fake_discord(script)
    gateway = Gateway(client, Intents.default())

    @gateway.on("READY")
    async def on_ready(data):
        await gateway.update_presence(status="idle", activities=[{"name": "x", "type": 3}])

    await run_until(gateway, lambda: received)
    assert received[0] == {
        "op": OpCode.PRESENCE_UPDATE,
        "d": {"since": None, "activities": [{"name": "x", "type": 3}], "status": "idle", "afk": False},
    }


async def test_commands_need_a_connection():
    client = discord_limits.DiscordClient("TOKEN", "bot", suppress_warnings=True)
    gateway = Gateway(client, Intents.default())
    with pytest.raises(RuntimeError):
        await gateway.update_presence()
    await client.close()


def test_gateway_needs_a_bot_token():
    client = discord_limits.DiscordClient("TOKEN", "bearer", suppress_warnings=True)
    with pytest.raises(InvalidParams):
        Gateway(client, Intents.default())


def test_handlers_must_be_coroutines():
    client = discord_limits.DiscordClient("TOKEN", "bot", suppress_warnings=True)
    gateway = Gateway(client, Intents.default())
    with pytest.raises(TypeError):
        gateway.on("READY")(lambda data: None)
    with pytest.raises(ValueError):

        @gateway.event
        async def not_named_on(data):
            pass
