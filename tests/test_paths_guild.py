"""Tests for :class:`discord_limits.paths.GuildPaths`.

Checks the request each method builds and the model it returns, using the
``capture_client`` fixture (no network).
"""

import datetime

import pytest

from discord_limits.errors import InvalidParams
from discord_limits.objects import (
    Ban,
    BulkBan,
    Channel,
    Guild,
    GuildTemplate,
    GuildWidgetSettings,
    Integration,
    Member,
    Role,
    ScheduledEvent,
    ScheduledEventUser,
    ThreadList,
    VanityURL,
    WelcomeScreen,
)

USER = {"id": "5", "username": "u", "discriminator": "0", "global_name": None, "avatar": None}


# --- Model-returning methods -------------------------------------------------


async def test_get_guild_returns_guild_with_counts(capture_client):
    client, calls = capture_client
    calls.reply = {"id": "1", "name": "g", "approximate_member_count": 10}
    guild = await client.guild.get_guild(1)
    assert calls[-1]["method"] == "GET"
    assert calls[-1]["path"] == "/guilds/1"
    assert calls[-1]["model"] is Guild
    # aiohttp rejects bool query values, so they are sent as strings.
    assert calls[-1]["params"] == {"with_counts": True}  # the client sends it as "true"
    assert isinstance(guild, Guild)
    assert guild.id == 1 and guild.approximate_member_count == 10


async def test_get_guild_channels_returns_list(capture_client):
    client, calls = capture_client
    calls.reply = [{"id": "2", "type": 0, "name": "general"}]
    channels = await client.guild.get_guild_channels(1)
    assert calls[-1]["model"] is Channel and calls[-1]["many"] is True
    assert isinstance(channels[0], Channel) and channels[0].id == 2


async def test_get_members_returns_members(capture_client):
    client, calls = capture_client
    calls.reply = [{"user": USER, "roles": ["9"]}]
    members = await client.guild.get_members(1, limit=10, after=3)
    assert calls[-1]["params"] == {"limit": 10, "after": 3}
    assert calls[-1]["model"] is Member and calls[-1]["many"] is True
    assert members[0].user.id == 5 and members[0].roles == [9]


async def test_get_bans_validates_and_returns_bans(capture_client):
    client, calls = capture_client
    with pytest.raises(InvalidParams):
        await client.guild.get_bans(1, limit=0)
    with pytest.raises(InvalidParams):
        await client.guild.get_bans(1, limit=1001)
    calls.reply = [{"reason": "spam", "user": USER}]
    bans = await client.guild.get_bans(1, limit=5)
    assert calls[-1]["model"] is Ban and calls[-1]["many"] is True
    assert bans[0].reason == "spam" and bans[0].user.id == 5


async def test_get_active_threads_returns_thread_list(capture_client):
    client, calls = capture_client
    calls.reply = {"threads": [{"id": "7", "type": 11}], "members": []}
    result = await client.guild.get_active_threads(1)
    assert calls[-1]["path"] == "/guilds/1/threads/active"
    assert calls[-1]["model"] is ThreadList
    assert isinstance(result, ThreadList) and result.threads[0].id == 7


async def test_modify_guild_member_returns_member_and_sends_datetime(capture_client):
    client, calls = capture_client
    calls.reply = {"user": USER, "nick": "n"}
    until = datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC)
    member = await client.guild.modify_guild_member(5, 1, timeout=until, flags=2)
    body = calls[-1]["json"]
    assert body["communication_disabled_until"] == until.isoformat()
    assert body["flags"] == 2
    assert calls[-1]["model"] is Member
    assert isinstance(member, Member) and member.nick == "n"


async def test_modify_guild_member_can_remove_a_timeout(capture_client):
    client, calls = capture_client
    calls.reply = {"user": USER}
    await client.guild.modify_guild_member(5, 1, remove_timeout=True)
    assert calls[-1]["json"] == {"communication_disabled_until": None}
    with pytest.raises(InvalidParams):
        await client.guild.modify_guild_member(5, 1, timeout="2026-01-01", remove_timeout=True)


async def test_modify_current_member_returns_member(capture_client):
    client, calls = capture_client
    calls.reply = {"user": USER, "nick": "me"}
    member = await client.guild.modify_current_member(1, "me")
    assert calls[-1]["path"] == "/guilds/1/members/@me"
    assert calls[-1]["model"] is Member and member.nick == "me"


async def test_get_vanity_code_returns_vanity_url(capture_client):
    client, calls = capture_client
    calls.reply = {"code": "abc", "uses": 3}
    vanity = await client.guild.get_vanity_code(1)
    assert calls[-1]["model"] is VanityURL
    assert vanity.code == "abc" and vanity.uses == 3


async def test_get_guild_integrations_returns_integrations(capture_client):
    client, calls = capture_client
    calls.reply = [{"id": "8", "name": "i", "type": "discord"}]
    integrations = await client.guild.get_guild_integrations(1)
    assert calls[-1]["model"] is Integration and calls[-1]["many"] is True
    assert integrations[0].id == 8


async def test_edit_widget_returns_settings(capture_client):
    client, calls = capture_client
    calls.reply = {"enabled": True, "channel_id": "4"}
    settings = await client.guild.edit_widget(1, True, 4)
    assert calls[-1]["method"] == "PATCH"
    assert calls[-1]["model"] is GuildWidgetSettings
    assert settings.enabled is True and settings.channel_id == 4


async def test_get_scheduled_event_users_validates_and_returns(capture_client):
    client, calls = capture_client
    with pytest.raises(InvalidParams):
        await client.guild.get_scheduled_event_users(1, 2, 0, False)
    with pytest.raises(InvalidParams):
        await client.guild.get_scheduled_event_users(1, 2, 101, False)
    calls.reply = [{"guild_scheduled_event_id": "2", "user": USER}]
    users = await client.guild.get_scheduled_event_users(1, 2, 50, True)
    assert calls[-1]["params"] == {"limit": 50, "with_member": True}
    assert calls[-1]["model"] is ScheduledEventUser
    assert users[0].user.id == 5


async def test_create_scheduled_event_accepts_recurrence_rule(capture_client):
    client, calls = capture_client
    calls.reply = {
        "id": "3",
        "guild_id": "1",
        "name": "e",
        "scheduled_start_time": "2026-01-01T00:00:00+00:00",
        "entity_type": 2,
    }
    rule = {"start": "2026-01-01T00:00:00+00:00", "frequency": 2, "interval": 1}
    event = await client.guild.create_guild_scheduled_event(
        1, name="e", recurrence_rule=rule, new_field=1
    )
    assert calls[-1]["json"] == {"name": "e", "recurrence_rule": rule, "new_field": 1}
    assert calls[-1]["model"] is ScheduledEvent and event.id == 3


async def test_delete_template_returns_template(capture_client):
    client, calls = capture_client
    calls.reply = {
        "code": "c",
        "creator_id": "5",
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
        "source_guild_id": "1",
    }
    template = await client.guild.delete_template(1, "c")
    assert calls[-1]["method"] == "DELETE"
    assert calls[-1]["model"] is GuildTemplate and template.code == "c"


async def test_get_role_new_method(capture_client):
    client, calls = capture_client
    calls.reply = {"id": "9", "name": "r"}
    role = await client.guild.get_role(1, 9)
    assert calls[-1]["path"] == "/guilds/1/roles/9"
    assert calls[-1]["model"] is Role and role.name == "r"


async def test_create_role_sends_colors(capture_client):
    client, calls = capture_client
    calls.reply = {"id": "9", "name": "r"}
    await client.guild.create_role(1, colors={"primary_color": 1})
    assert calls[-1]["json"] == {"colors": {"primary_color": 1}}


# --- Post-processing and array bodies ---------------------------------------


async def test_estimate_pruned_members_unwraps_count(capture_client):
    client, calls = capture_client
    calls.reply = {"pruned": 4}
    assert await client.guild.estimate_pruned_members(1, days=30) == 4
    assert calls[-1]["method"] == "GET" and calls[-1]["params"] == {"days": 30}
    with pytest.raises(InvalidParams):
        await client.guild.estimate_pruned_members(1, days=31)


async def test_prune_members_unwraps_null_count(capture_client):
    client, calls = capture_client
    calls.reply = {"pruned": None}
    assert await client.guild.prune_members(1) is None
    assert calls[-1]["method"] == "POST"
    assert calls[-1]["json"] == {"days": 7, "compute_prune_count": False}
    calls.reply = {"pruned": 2}
    assert await client.guild.prune_members(1, compute_prune_count=True) == 2


async def test_move_role_position_sends_array_returns_roles(capture_client):
    client, calls = capture_client
    calls.reply = [{"id": "9", "name": "r", "position": 2}]
    roles = await client.guild.move_role_position(1, 9, 2)
    assert calls[-1]["json"] == [{"id": 9, "position": 2}]
    assert calls[-1]["model"] is Role and calls[-1]["many"] is True
    assert roles[0].position == 2


async def test_edit_channel_position_sends_array_returns_none(capture_client):
    client, calls = capture_client
    result = await client.guild.edit_channel_position(1, 2, 3, True, 4)
    assert result is None
    assert calls[-1]["json"] == [{"id": 2, "position": 3, "lock_permissions": True, "parent_id": 4}]
    assert calls[-1]["model"] is None


async def test_edit_welcome_screen_leaves_out_unset_fields(capture_client):
    client, calls = capture_client
    calls.reply = {"description": "hi", "welcome_channels": []}
    screen = await client.guild.edit_guild_welcome_screen(1, description="hi")
    assert calls[-1]["json"] == {"description": "hi"}
    assert isinstance(screen, WelcomeScreen) and screen.description == "hi"


# --- None-returning methods --------------------------------------------------


@pytest.mark.parametrize(
    "call, method, path",
    [
        (lambda c: c.guild.ban(5, 1), "PUT", "/guilds/1/bans/5"),
        (lambda c: c.guild.unban(5, 1), "DELETE", "/guilds/1/bans/5"),
        (lambda c: c.guild.kick(5, 1), "DELETE", "/guilds/1/members/5"),
        (lambda c: c.guild.add_role(1, 5, 9), "PUT", "/guilds/1/members/5/roles/9"),
        (lambda c: c.guild.remove_role(1, 5, 9), "DELETE", "/guilds/1/members/5/roles/9"),
        (lambda c: c.guild.delete_role(1, 9), "DELETE", "/guilds/1/roles/9"),
        (
            lambda c: c.guild.delete_guild_integration(1, 8),
            "DELETE",
            "/guilds/1/integrations/8",
        ),
        (
            lambda c: c.guild.delete_scheduled_event(1, 3),
            "DELETE",
            "/guilds/1/scheduled-events/3",
        ),
        (lambda c: c.guild.edit_voice_state(1, 2), "PATCH", "/guilds/1/voice-states/@me"),
        (
            lambda c: c.guild.edit_users_voice_state(1, 5, 2),
            "PATCH",
            "/guilds/1/voice-states/5",
        ),
    ],
)
async def test_none_returning_methods(capture_client, call, method, path):
    client, calls = capture_client
    assert await call(client) is None
    assert calls[-1]["method"] == method
    assert calls[-1]["path"] == path
    assert calls[-1]["model"] is None


async def test_edit_voice_state_formats_datetime(capture_client):
    client, calls = capture_client
    when = datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC)
    await client.guild.edit_voice_state(1, 2, request_to_speak_timestamp=when)
    assert calls[-1]["json"]["request_to_speak_timestamp"] == when.isoformat()


# --- add_guild_member: 201 member or 204 -------------------------------------


async def test_add_guild_member_returns_member_or_none(capture_client):
    client, calls = capture_client
    calls.reply = {"user": USER}
    member = await client.guild.add_guild_member(1, 5, "tok")
    assert calls[-1]["method"] == "PUT" and calls[-1]["model"] is Member
    assert isinstance(member, Member)
    calls.reply = None  # 204: already a member
    assert await client.guild.add_guild_member(1, 5, "tok") is None


# --- New method: bulk_ban ----------------------------------------------------


async def test_bulk_ban(capture_client):
    client, calls = capture_client
    calls.reply = {"banned_users": ["5"], "failed_users": ["6"]}
    result = await client.guild.bulk_ban(1, [5, 6], delete_message_seconds=60, reason="raid")
    call = calls[-1]
    assert call["method"] == "POST" and call["path"] == "/guilds/1/bulk-ban"
    assert call["json"] == {"user_ids": [5, 6], "delete_message_seconds": 60}
    assert call["headers"] == {"X-Audit-Log-Reason": "raid"}
    assert call["model"] is BulkBan
    assert result.banned_users == [5] and result.failed_users == [6]


async def test_bulk_ban_validation(capture_client):
    client, _ = capture_client
    with pytest.raises(InvalidParams):
        await client.guild.bulk_ban(1, [])
    with pytest.raises(InvalidParams):
        await client.guild.bulk_ban(1, list(range(201)))
    with pytest.raises(InvalidParams):
        await client.guild.bulk_ban(1, [5], delete_message_seconds=604801)


# --- Removed methods ---------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    [
        "create_guild",
        "delete_guild",
        "create_from_template",
        "change_vanity_code",
        "create_integration",
        "edit_integration",
        "sync_integration",
    ],
)
async def test_undocumented_methods_removed(capture_client, name):
    client, _ = capture_client
    assert not hasattr(client.guild, name)
