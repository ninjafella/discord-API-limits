"""Tests for :class:`discord_limits.paths.channelPaths.ChannelPaths`.

Each test checks the request a method builds (method, path, body, params)
and what it returns, using the ``capture_client`` fixture so no network is
involved.
"""

import datetime

import pytest

from discord_limits.errors import InvalidParams
from discord_limits.objects import (
    Channel,
    FollowedChannel,
    Invite,
    Message,
    MessagePins,
    ThreadList,
    ThreadMember,
    User,
)

USER = {"id": "80351110224678912", "username": "nelly"}
MESSAGE = {
    "id": "5",
    "channel_id": "1",
    "author": USER,
    "timestamp": "2026-01-01T00:00:00+00:00",
    "content": "hi",
}
CHANNEL = {"id": "1", "type": 0, "name": "general"}
THREAD = {"id": "9", "type": 11, "name": "thread"}


# --- Model-returning methods -------------------------------------------------


async def test_get_channel_returns_channel(capture_client):
    client, calls = capture_client
    calls.reply = CHANNEL
    channel = await client.channel.get_channel(1)
    assert calls[-1]["method"] == "GET"
    assert calls[-1]["path"] == "/channels/1"
    assert calls[-1]["model"] is Channel
    assert isinstance(channel, Channel)
    assert channel.name == "general"


async def test_edit_and_delete_channel_return_channel(capture_client):
    client, calls = capture_client
    calls.reply = CHANNEL
    edited = await client.channel.edit_channel(1, name="general", new_field=1)
    # Every option is sent, so fields Discord adds later work straight away.
    assert calls[-1]["json"] == {"name": "general", "new_field": 1}
    assert isinstance(edited, Channel)
    deleted = await client.channel.delete_channel(1, reason="why")
    assert calls[-1]["method"] == "DELETE"
    assert calls[-1]["headers"] == {"X-Audit-Log-Reason": "why"}
    assert isinstance(deleted, Channel)


async def test_get_channel_messages_returns_messages(capture_client):
    client, calls = capture_client
    calls.reply = [MESSAGE, MESSAGE]
    messages = await client.channel.get_channel_messages(1, before=4)
    assert calls[-1]["model"] is Message
    assert calls[-1]["many"] is True
    assert calls[-1]["params"] == {"limit": 50, "before": 4}
    assert len(messages) == 2
    assert all(isinstance(m, Message) for m in messages)
    assert messages[0].author.username == "nelly"


async def test_get_channel_messages_anchors_are_exclusive(capture_client):
    client, _ = capture_client
    with pytest.raises(InvalidParams):
        await client.channel.get_channel_messages(1, before=1, after=2)


async def test_create_message_returns_message(capture_client):
    client, calls = capture_client
    calls.reply = MESSAGE
    message = await client.channel.create_message(1, content="hi")
    assert calls[-1]["method"] == "POST"
    assert calls[-1]["path"] == "/channels/1/messages"
    assert isinstance(message, Message)
    assert message.content == "hi"


async def test_create_message_accepts_poll_components_and_forwards(capture_client):
    client, calls = capture_client
    await client.channel.create_message(1, poll={"question": {"text": "?"}})
    assert calls[-1]["json"] == {"poll": {"question": {"text": "?"}}}
    await client.channel.create_message(1, components=[{"type": 1}])
    await client.channel.create_message(
        1, message_reference={"type": 1, "message_id": 5, "channel_id": 2}
    )
    with pytest.raises(InvalidParams):
        await client.channel.create_message(1)


async def test_edit_message_flags_and_attachments(capture_client):
    client, calls = capture_client
    calls.reply = MESSAGE
    message = await client.channel.edit_message(1, 5, flags=4, attachments=[])
    assert calls[-1]["json"] == {"flags": 4, "attachments": []}
    assert calls[-1]["method"] == "PATCH"
    assert isinstance(message, Message)


async def test_crosspost_returns_message(capture_client):
    client, calls = capture_client
    calls.reply = MESSAGE
    message = await client.channel.crosspost_message(1, 5)
    assert calls[-1]["path"] == "/channels/1/messages/5/crosspost"
    assert isinstance(message, Message)


async def test_get_reactions_returns_users(capture_client):
    client, calls = capture_client
    calls.reply = [USER]
    users = await client.channel.get_reactions(1, 2, "x", after=3, type=0)
    assert calls[-1]["model"] is User
    assert calls[-1]["many"] is True
    assert calls[-1]["params"] == {"limit": 25, "after": 3, "type": 0}
    assert users[0].username == "nelly"
    with pytest.raises(InvalidParams):
        await client.channel.get_reactions(1, 2, "x", type=2)


async def test_invites(capture_client):
    client, calls = capture_client
    calls.reply = [{"code": "abc"}]
    invites = await client.channel.get_channel_invites(1)
    assert calls[-1]["many"] is True
    assert invites[0].code == "abc"

    calls.reply = {"code": "xyz"}
    invite = await client.channel.create_channel_invite(1, max_age=60, role_ids=[7])
    assert calls[-1]["json"]["role_ids"] == [7]
    assert calls[-1]["model"] is Invite
    assert isinstance(invite, Invite)
    assert invite.code == "xyz"


async def test_create_invite_validates_ranges(capture_client):
    client, _ = capture_client
    with pytest.raises(InvalidParams):
        await client.channel.create_channel_invite(1, max_age=604801)
    with pytest.raises(InvalidParams):
        await client.channel.create_channel_invite(1, max_uses=101)


async def test_follow_news_channel_returns_followed_channel(capture_client):
    client, calls = capture_client
    calls.reply = {"channel_id": "1", "webhook_id": "2"}
    followed = await client.channel.follow_news_channel(1, 3)
    assert calls[-1]["json"] == {"webhook_channel_id": 3}
    assert isinstance(followed, FollowedChannel)
    assert followed.webhook_id == 2


# --- Pins (paths changed) ----------------------------------------------------


async def test_get_pinned_messages_uses_new_path(capture_client):
    client, calls = capture_client
    calls.reply = {
        "items": [{"pinned_at": "2026-01-01T00:00:00+00:00", "message": MESSAGE}],
        "has_more": True,
    }
    when = datetime.datetime(2026, 2, 1, tzinfo=datetime.timezone.utc)
    pins = await client.channel.get_pinned_messages(1, before=when, limit=10)
    assert calls[-1]["method"] == "GET"
    assert calls[-1]["path"] == "/channels/1/messages/pins"
    assert calls[-1]["params"] == {"before": when.isoformat(), "limit": 10}
    assert calls[-1]["model"] is MessagePins
    assert isinstance(pins, MessagePins)
    assert pins.has_more is True
    assert pins.items[0].message.content == "hi"


async def test_get_pinned_messages_defaults_and_limit(capture_client):
    client, calls = capture_client
    await client.channel.get_pinned_messages(1)
    assert calls[-1]["params"] == {}
    await client.channel.get_pinned_messages(1, before="2026-01-01T00:00:00Z")
    assert calls[-1]["params"] == {"before": "2026-01-01T00:00:00Z"}
    with pytest.raises(InvalidParams):
        await client.channel.get_pinned_messages(1, limit=51)


async def test_pin_and_unpin_use_new_path_and_return_none(capture_client):
    client, calls = capture_client
    calls.reply = {"ignored": True}  # a None-returning method must not return this
    assert await client.channel.pin_message(1, 5, reason="r") is None
    assert calls[-1]["method"] == "PUT"
    assert calls[-1]["path"] == "/channels/1/messages/pins/5"
    assert calls[-1]["headers"] == {"X-Audit-Log-Reason": "r"}
    assert await client.channel.unpin_message(1, 5) is None
    assert calls[-1]["method"] == "DELETE"
    assert calls[-1]["path"] == "/channels/1/messages/pins/5"


# --- None-returning methods --------------------------------------------------


@pytest.mark.parametrize(
    "name, args",
    [
        ("add_reaction", (1, 2, "x")),
        ("remove_own_reaction", (1, 2, "x")),
        ("remove_reaction", (1, 2, "x", 3)),
        ("clear_reactions", (1, 2)),
        ("clear_single_reaction", (1, 2, "x")),
        ("delete_message", (1, 2)),
        ("edit_channel_permissions", (1, 2, "0", "0", 0)),
        ("delete_channel_permissions", (1, 2)),
        ("start_typing", (1,)),
        ("add_group_recipient", (1, 2, "token")),
        ("remove_group_recipient", (1, 2)),
        ("join_thread", (1,)),
        ("add_user_to_thread", (1, 2)),
        ("leave_thread", (1,)),
        ("remove_user_from_thread", (1, 2)),
    ],
)
async def test_no_content_methods_return_none(capture_client, name, args):
    client, calls = capture_client
    calls.reply = {"ignored": True}
    assert await getattr(client.channel, name)(*args) is None
    assert calls[-1]["model"] is None


async def test_bulk_delete_returns_none_and_checks_count(capture_client):
    client, calls = capture_client
    now = datetime.datetime.now(datetime.timezone.utc)
    # Build a fresh snowflake from the current time so the age check passes.
    fresh = (int(now.timestamp() * 1000) - 1420070400000) << 22
    assert await client.channel.bulk_delete_messages(1, [fresh, fresh + 1]) is None
    assert calls[-1]["json"] == {"messages": [fresh, fresh + 1]}
    with pytest.raises(InvalidParams):
        await client.channel.bulk_delete_messages(1, [fresh])
    with pytest.raises(InvalidParams):
        await client.channel.bulk_delete_messages(1, [fresh + i for i in range(101)])


async def test_add_group_recipient_omits_missing_nick(capture_client):
    client, calls = capture_client
    await client.channel.add_group_recipient(1, 2, "token")
    assert calls[-1]["json"] == {"access_token": "token"}
    await client.channel.add_group_recipient(1, 2, "token", nickname="n")
    assert calls[-1]["json"] == {"access_token": "token", "nick": "n"}


# --- Threads -----------------------------------------------------------------


async def test_start_thread_from_message_optional_fields(capture_client):
    client, calls = capture_client
    calls.reply = THREAD
    thread = await client.channel.start_thread_from_message(1, 5, name="t")
    assert calls[-1]["json"] == {"name": "t"}
    assert calls[-1]["path"] == "/channels/1/messages/5/threads"
    assert isinstance(thread, Channel)
    assert thread.id == 9


async def test_start_thread_without_message_returns_channel(capture_client):
    client, calls = capture_client
    calls.reply = THREAD
    thread = await client.channel.start_thread_without_message(1, "t", 60, 11)
    assert "rate_limit_per_user" not in calls[-1]["json"]
    assert isinstance(thread, Channel)


async def test_start_thread_in_forum_keeps_nested_message(capture_client):
    client, calls = capture_client
    calls.reply = {**THREAD, "message": MESSAGE}
    thread = await client.channel.start_thread_in_forum(
        1, "t", 60, {"components": [{"type": 1}], "flags": 4}, applied_tags=[3]
    )
    body = calls[-1]["json"]
    assert body["applied_tags"] == [3]
    assert body["message"] == {"components": [{"type": 1}], "flags": 4}
    assert isinstance(thread, Channel)
    assert thread.raw["message"]["id"] == "5"


async def test_get_thread_member_with_member(capture_client):
    client, calls = capture_client
    calls.reply = {"id": "9", "user_id": "2", "flags": 0}
    member = await client.channel.get_thread_member(9, 2, with_member=True)
    assert calls[-1]["params"] == {"with_member": True}
    assert calls[-1]["model"] is ThreadMember
    assert member.user_id == 2


async def test_get_thread_members_params(capture_client):
    client, calls = capture_client
    calls.reply = [{"id": "9", "user_id": "2"}]
    members = await client.channel.get_thread_members(
        9, with_member=True, after=1, limit=10
    )
    assert calls[-1]["params"] == {"with_member": True, "after": 1, "limit": 10}
    assert calls[-1]["many"] is True
    assert isinstance(members[0], ThreadMember)
    with pytest.raises(InvalidParams):
        await client.channel.get_thread_members(9, limit=101)


@pytest.mark.parametrize(
    "name, suffix",
    [
        ("get_public_archived_threads", "/threads/archived/public"),
        ("get_private_archived_threads", "/threads/archived/private"),
        ("get_joined_private_archived_threads", "/users/@me/threads/archived/private"),
    ],
)
async def test_archived_threads_return_thread_list(capture_client, name, suffix):
    client, calls = capture_client
    calls.reply = {"threads": [THREAD], "members": [], "has_more": False}
    result = await getattr(client.channel, name)(1)
    assert calls[-1]["path"] == "/channels/1" + suffix
    assert calls[-1]["model"] is ThreadList
    assert isinstance(result, ThreadList)
    assert result.threads[0].name == "thread"


async def test_archived_threads_datetime_before_is_iso8601(capture_client):
    client, calls = capture_client
    when = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
    await client.channel.get_public_archived_threads(1, before=when)
    assert calls[-1]["params"]["before"] == when.isoformat()
