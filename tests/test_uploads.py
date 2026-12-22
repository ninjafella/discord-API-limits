"""Tests for file uploads, image data URIs and models in request bodies."""

import base64
import io
import json
import time

import pytest
from aiohttp import web

from discord_limits import File, image_data
from discord_limits.errors import InvalidParams
from discord_limits.file import _attachments_for
from discord_limits.objects import Embed, Emoji, Message, Sticker

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
USER = {"id": "3", "username": "u"}
MESSAGE = {
    "id": "1",
    "channel_id": "2",
    "author": USER,
    "timestamp": "2026-12-22T18:00:00+00:00",
}


def _rl_headers():
    return {
        "X-RateLimit-Limit": "5",
        "X-RateLimit-Remaining": "4",
        "X-RateLimit-Reset": str(time.time() + 5),
        "X-RateLimit-Reset-After": "5",
        "X-RateLimit-Bucket": "b",
    }


async def _read_form(request):
    """Return a multipart request's parts as {name: (filename, bytes)}."""
    parts = {}
    reader = await request.multipart()
    async for part in reader:
        parts[part.name] = (part.filename, await part.read())
    return parts


# --- File -------------------------------------------------------------------


def test_file_from_bytes_needs_a_filename():
    with pytest.raises(ValueError):
        File(b"data")
    f = File(b"data", "notes.txt", description="Some notes")
    assert (f.filename, f.data, f.description) == ("notes.txt", b"data", "Some notes")
    assert f.content_type == "text/plain"


def test_file_from_path_and_spoiler(tmp_path):
    path = tmp_path / "cat.png"
    path.write_bytes(PNG)
    f = File(path, spoiler=True)
    assert f.data == PNG
    assert f.filename == "SPOILER_cat.png"
    assert f.content_type == "image/png"
    # The prefix isn't added twice.
    assert File(PNG, "SPOILER_x.png", spoiler=True).filename == "SPOILER_x.png"


def test_file_from_open_file_object():
    buffer = io.BytesIO(b"hello")
    with pytest.raises(ValueError):
        File(buffer)  # BytesIO has no name to fall back on
    buffer.seek(0)
    assert File(buffer, "hello.txt").data == b"hello"


def test_attachments_entries_follow_file_order():
    files = [File(b"a", "a.txt", description="first"), File(b"b", "b.txt")]
    assert _attachments_for(files) == [
        {"id": 0, "filename": "a.txt", "description": "first"},
        {"id": 1, "filename": "b.txt"},
    ]


def test_attachments_keep_existing_entries():
    keep = [{"id": 999}]
    result = _attachments_for([File(b"a", "a.txt")], keep)
    assert result == [{"id": 999}, {"id": 0, "filename": "a.txt"}]
    assert keep == [{"id": 999}]  # the caller's list isn't changed


# --- image_data -------------------------------------------------------------


def test_image_data_builds_a_data_uri():
    uri = image_data(PNG)
    assert uri.startswith("data:image/png;base64,")
    assert base64.b64decode(uri.split(",", 1)[1]) == PNG
    assert image_data(File(PNG, "x.png")) == uri


def test_image_data_recognises_webp_and_rejects_other_files():
    webp = b"RIFF\x00\x00\x00\x00WEBPVP8 "
    assert image_data(webp).startswith("data:image/webp;base64,")
    with pytest.raises(ValueError):
        image_data(b"just some text")


# --- Through the real client ------------------------------------------------


async def test_message_with_file_is_sent_as_multipart(make_client):
    seen = {}

    async def create(request):
        seen["content_type"] = request.content_type
        seen["parts"] = await _read_form(request)
        return web.json_response(MESSAGE, headers=_rl_headers())

    client = await make_client([("POST", "/channels/{cid}/messages", create)])
    message = await client.channel.create_message(
        2, "Here you go", files=[File(PNG, "chart.png", description="A chart")]
    )

    assert isinstance(message, Message)
    assert seen["content_type"] == "multipart/form-data"
    payload = json.loads(seen["parts"]["payload_json"][1])
    assert payload["content"] == "Here you go"
    assert payload["attachments"] == [
        {"id": 0, "filename": "chart.png", "description": "A chart"}
    ]
    assert seen["parts"]["files[0]"] == ("chart.png", PNG)


async def test_rate_limited_upload_is_sent_again_in_full(make_client):
    attempts = []

    async def create(request):
        attempts.append(await _read_form(request))
        if len(attempts) == 1:
            return web.json_response(
                {"message": "slow down", "retry_after": 0.05, "global": False},
                status=429,
                headers={
                    **_rl_headers(),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset-After": "0.05",
                    "X-RateLimit-Reset": str(time.time() + 0.05),
                },
            )
        return web.json_response(MESSAGE, headers=_rl_headers())

    client = await make_client([("POST", "/channels/{cid}/messages", create)])
    await client.channel.create_message(2, files=[File(PNG, "a.png")])

    # A form body can only be read once, so the retry needs a fresh one.
    assert len(attempts) == 2
    assert attempts[1]["files[0]"] == ("a.png", PNG)


async def test_sticker_upload_uses_plain_form_fields(make_client):
    seen = {}

    async def create(request):
        seen["parts"] = await _read_form(request)
        return web.json_response(
            {"id": "5", "name": "wave", "tags": "wave"}, headers=_rl_headers()
        )

    client = await make_client([("POST", "/guilds/{gid}/stickers", create)])
    sticker = await client.sticker.create_guild_sticker(
        1, "wave", "wave", File(PNG, "wave.png"), description="Hello there"
    )

    assert isinstance(sticker, Sticker)
    parts = seen["parts"]
    assert "payload_json" not in parts
    assert parts["name"] == (None, b"wave")
    assert parts["description"] == (None, b"Hello there")
    assert parts["file"] == ("wave.png", PNG)


async def test_embed_models_are_sent_as_json(make_client):
    seen = {}

    async def create(request):
        seen["body"] = await request.json()
        return web.json_response(MESSAGE, headers=_rl_headers())

    client = await make_client([("POST", "/channels/{cid}/messages", create)])
    embed = Embed(title="Stats").add_field(name="Servers", value="12")
    await client.channel.create_message(2, embeds=[embed, {"title": "raw dict"}])

    assert seen["body"]["embeds"][0]["title"] == "Stats"
    assert seen["body"]["embeds"][0]["fields"][0]["value"] == "12"
    assert seen["body"]["embeds"][1] == {"title": "raw dict"}


# --- What the path methods build --------------------------------------------


async def test_create_message_accepts_files_alone(capture_client):
    client, calls = capture_client
    with pytest.raises(InvalidParams):
        await client.channel.create_message(1)
    await client.channel.create_message(1, files=[File(b"x", "x.txt")])
    assert calls[-1]["json"]["attachments"] == [{"id": 0, "filename": "x.txt"}]
    assert calls[-1]["files"][0].filename == "x.txt"


async def test_edit_message_keeps_listed_attachments(capture_client):
    client, calls = capture_client
    await client.channel.edit_message(
        1, 2, attachments=[{"id": 123}], files=[File(b"x", "new.txt")]
    )
    assert calls[-1]["json"]["attachments"] == [
        {"id": 123},
        {"id": 0, "filename": "new.txt"},
    ]


async def test_forum_post_attachments_go_in_the_message(capture_client):
    client, calls = capture_client
    await client.channel.start_thread_in_forum(
        1, "Post", 1440, {}, files=[File(b"x", "x.txt")]
    )
    body = calls[-1]["json"]
    assert body["message"]["attachments"] == [{"id": 0, "filename": "x.txt"}]
    assert "attachments" not in body


async def test_interaction_response_attachments_go_in_data(capture_client):
    client, calls = capture_client
    data = {"content": "done"}
    await client.interactions.create_interaction_response(
        1, "token", 4, data, files=[File(b"x", "x.txt")]
    )
    body = calls[-1]["json"]
    assert body["data"]["attachments"] == [{"id": 0, "filename": "x.txt"}]
    assert "attachments" not in data  # the caller's dict isn't changed


async def test_webhook_and_followup_send_files(capture_client):
    client, calls = capture_client
    calls.reply = MESSAGE
    await client.webhook.execute_webhook(1, "tok", wait=True, files=[File(b"x", "x.txt")])
    assert calls[-1]["files"] and calls[-1]["json"]["attachments"][0]["id"] == 0
    await client.interactions.create_followup_message(1, "tok", files=[File(b"x", "x.txt")])
    assert calls[-1]["files"] and calls[-1]["json"]["attachments"][0]["id"] == 0


async def test_create_guild_emoji_converts_the_image(capture_client):
    client, calls = capture_client
    calls.reply = {"id": "9", "name": "blob"}
    emoji = await client.emoji.create_guild_emoji(1, "blob", PNG, roles=[2])
    body = calls[-1]["json"]
    assert body["image"].startswith("data:image/png;base64,")
    assert body["roles"] == [2]
    assert isinstance(emoji, Emoji)
    # A ready-made data URI is passed through untouched.
    await client.emoji.create_guild_emoji(1, "blob", "data:image/png;base64,AAAA")
    assert calls[-1]["json"]["image"] == "data:image/png;base64,AAAA"


async def test_sticker_lengths_are_checked(capture_client):
    client, _ = capture_client
    with pytest.raises(InvalidParams):
        await client.sticker.create_guild_sticker(1, "x", "tag", File(PNG, "a.png"))
    with pytest.raises(InvalidParams):
        await client.sticker.create_guild_sticker(
            1, "name", "tag", File(PNG, "a.png"), description="x"
        )


# --- Review fixes -----------------------------------------------------------


def test_attachments_accept_attachment_models():
    from discord_limits.objects import Attachment

    kept = Attachment.from_dict(
        {"id": "123", "filename": "a.png", "size": 1, "url": "u", "proxy_url": "p"}
    )
    result = _attachments_for([File(b"x", "b.png")], [kept])
    assert result[0]["id"] == "123"
    assert result[1] == {"id": 0, "filename": "b.png"}


def test_attachments_compare_ids_as_strings():
    # The caller already described file 0, with its ID as a string.
    result = _attachments_for([File(b"x", "b.png")], [{"id": "0", "filename": "keep"}])
    assert result == [{"id": "0", "filename": "keep"}]


async def test_non_ascii_filenames_are_not_percent_encoded(make_client):
    seen = {}

    async def create(request):
        seen["body"] = await request.read()
        return web.json_response(MESSAGE, headers=_rl_headers())

    client = await make_client([("POST", "/channels/{cid}/messages", create)])
    await client.channel.create_message(2, files=[File(PNG, "ü.png")])
    assert 'filename="ü.png"'.encode("utf8") in seen["body"]
    assert b"%C3%BC" not in seen["body"]


async def test_more_than_ten_files_are_refused(make_client):
    calls = []

    async def create(request):
        calls.append(request)
        return web.json_response(MESSAGE, headers=_rl_headers())

    client = await make_client([("POST", "/channels/{cid}/messages", create)])
    files = [File(b"x", f"{i}.txt") for i in range(11)]
    with pytest.raises(InvalidParams):
        await client.channel.create_message(2, files=files)
    assert calls == []  # refused before anything was sent
    # Ten is still fine.
    await client.channel.create_message(2, files=files[:10])
    assert len(calls) == 1


async def test_edit_message_accepts_attachment_models(capture_client):
    client, calls = capture_client
    message = Message.from_dict(
        {
            **MESSAGE,
            "attachments": [
                {"id": "123", "filename": "a.png", "size": 1, "url": "u", "proxy_url": "p"}
            ],
        }
    )
    await client.channel.edit_message(
        1, 2, attachments=message.attachments, files=[File(b"x", "new.txt")]
    )
    sent = calls[-1]["json"]["attachments"]
    assert sent[0]["id"] == "123"
    assert sent[1] == {"id": 0, "filename": "new.txt"}


def test_dump_handles_tuples_like_lists():
    from discord_limits.objects.base import _dump

    # Tuples become JSON lists, with models dumped and snowflakes as strings.
    assert _dump((Embed(title="a"),)) == [Embed(title="a").to_dict()]
    assert _dump((1, 2), snowflake=True) == ["1", "2"]
