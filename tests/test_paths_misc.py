"""Tests for the smaller path groups returning models.

Covers paths.py (voice regions, gateway, OAuth2), application commands, audit
log, AutoMod, emojis, interactions, invites, stage instances, stickers, users
and webhooks. Everything goes through the ``capture_client`` fixture, so no
network is used.
"""

import datetime

import pytest

from discord_limits.errors import InvalidParams
from discord_limits.objects import (
    Application,
    ApplicationCommand,
    AuditLog,
    AuthorizationInformation,
    AutoModerationRule,
    Channel,
    Connection,
    Emoji,
    GatewayBot,
    Guild,
    GuildApplicationCommandPermissions,
    InteractionCallbackResponse,
    Invite,
    Member,
    Message,
    StageInstance,
    Sticker,
    StickerPack,
    User,
    VoiceRegion,
    Webhook,
)

USER = {"id": "10", "username": "someone"}
MESSAGE = {
    "id": "50",
    "channel_id": "5",
    "author": USER,
    "timestamp": "2026-12-22T12:00:00+00:00",
    "content": "hi",
}
STICKER = {"id": "70", "name": "wave"}
PACK = {"id": "80", "name": "Pack", "sku_id": "81", "stickers": [STICKER]}
COMMAND = {"id": "90", "application_id": "1", "name": "ping"}
COMMAND_PERMS = {
    "id": "90",
    "application_id": "1",
    "guild_id": "2",
    "permissions": [{"id": "3", "type": 1, "permission": True}],
}
WEBHOOK = {"id": "60", "type": 1, "name": "hook"}


# paths.py ------------------------------------------------------------------


async def test_list_voice_regions_returns_models(capture_client):
    client, calls = capture_client
    calls.reply = [{"id": "rotterdam", "name": "Rotterdam", "optimal": True}]
    regions = await client.list_voice_regions()
    assert calls[-1]["model"] is VoiceRegion and calls[-1]["many"] is True
    assert isinstance(regions[0], VoiceRegion) and regions[0].optimal is True


async def test_get_gateway_unwraps_url(capture_client):
    client, calls = capture_client
    calls.reply = {"url": "wss://gateway.discord.gg"}
    assert await client.get_gateway() == "wss://gateway.discord.gg"
    assert calls[-1]["auth"] is False and calls[-1]["model"] is None


async def test_get_bot_gateway_returns_gateway_bot(capture_client):
    client, calls = capture_client
    calls.reply = {
        "url": "wss://gateway.discord.gg",
        "shards": 2,
        "session_start_limit": {"total": 1000, "remaining": 999, "reset_after": 1},
    }
    gateway = await client.get_bot_gateway()
    assert isinstance(gateway, GatewayBot) and gateway.shards == 2
    assert gateway.session_start_limit.remaining == 999


async def test_application_info_returns_application(capture_client):
    client, calls = capture_client
    calls.reply = {"id": "1", "name": "Googly"}
    app = await client.application_info()
    assert calls[-1]["path"] == "/oauth2/applications/@me"
    assert isinstance(app, Application) and app.name == "Googly"


async def test_authorisation_info_uses_bearer_and_returns_model(capture_client):
    client, calls = capture_client
    calls.reply = {
        "application": {"id": "1"},
        "scopes": ["identify"],
        "expires": "2026-12-29T12:00:00+00:00",
        "user": USER,
    }
    info = await client.authorisation_info("tok")
    assert calls[-1]["headers"] == {"Authorization": "Bearer tok"}
    assert calls[-1]["auth"] is False
    assert isinstance(info, AuthorizationInformation)
    assert info.scopes == ["identify"]
    assert isinstance(info.expires, datetime.datetime)


# Application commands ------------------------------------------------------


async def test_get_global_commands_returns_list(capture_client):
    client, calls = capture_client
    calls.reply = [COMMAND]
    commands = await client.application.get_global_application_commands(1)
    assert calls[-1]["model"] is ApplicationCommand and calls[-1]["many"] is True
    assert commands[0].name == "ping"


async def test_bulk_overwrite_sends_list_and_returns_list(capture_client):
    client, calls = capture_client
    calls.reply = [COMMAND]
    result = await client.application.bulk_overwrite_guild_application_commands(
        1, 2, [{"name": "ping"}]
    )
    assert calls[-1]["method"] == "PUT"
    assert calls[-1]["json"] == [{"name": "ping"}]
    assert isinstance(result[0], ApplicationCommand)


async def test_delete_global_command_returns_none(capture_client):
    client, calls = capture_client
    assert await client.application.delete_global_application_command(1, 2) is None
    assert calls[-1]["method"] == "DELETE"


async def test_get_command_permissions_returns_model(capture_client):
    client, calls = capture_client
    calls.reply = COMMAND_PERMS
    perms = await client.application.get_application_command_permissions(1, 2, 90)
    assert isinstance(perms, GuildApplicationCommandPermissions)
    assert perms.permissions[0].permission is True


async def test_edit_command_permissions_with_bearer_token(capture_client):
    client, calls = capture_client
    calls.reply = COMMAND_PERMS
    body = {"permissions": [{"id": "3", "type": 1, "permission": True}]}
    perms = await client.application.edit_application_command_permissions(
        1, 2, 90, body, bearer_token="tok"
    )
    assert calls[-1]["method"] == "PUT"
    assert calls[-1]["headers"] == {"Authorization": "Bearer tok"}
    assert calls[-1]["auth"] is False
    assert isinstance(perms, GuildApplicationCommandPermissions)


async def test_edit_command_permissions_default_uses_bot_token(capture_client):
    client, calls = capture_client
    calls.reply = COMMAND_PERMS
    await client.application.edit_application_command_permissions(1, 2, 90, {})
    assert calls[-1]["auth"] is True and calls[-1]["headers"] is None


# Audit log / AutoMod / emoji -----------------------------------------------


async def test_get_audit_logs_returns_audit_log(capture_client):
    client, calls = capture_client
    calls.reply = {
        "audit_log_entries": [{"id": "1", "action_type": 22}],
        "users": [USER],
    }
    log = await client.audit_logs.get_audit_logs(1)
    assert isinstance(log, AuditLog)
    assert log.audit_log_entries[0].action_type == 22


async def test_list_automod_rules_returns_list(capture_client):
    client, calls = capture_client
    calls.reply = [
        {
            "id": "1",
            "guild_id": "2",
            "name": "r",
            "creator_id": "3",
            "event_type": 1,
            "trigger_type": 1,
        }
    ]
    rules = await client.auto_moderation.list_auto_moderation_rules(2)
    assert calls[-1]["model"] is AutoModerationRule and calls[-1]["many"] is True
    assert rules[0].name == "r"


async def test_delete_automod_rule_returns_none(capture_client):
    client, _ = capture_client
    assert await client.auto_moderation.delete_auto_moderation_rule(1, 2) is None


async def test_edit_custom_emoji_returns_emoji(capture_client):
    client, calls = capture_client
    calls.reply = {"id": "5", "name": "smile"}
    emoji = await client.emoji.edit_custom_emoji(1, 5, name="smile")
    assert calls[-1]["json"] == {"name": "smile"}
    assert isinstance(emoji, Emoji) and emoji.name == "smile"


async def test_delete_custom_emoji_returns_none(capture_client):
    client, _ = capture_client
    assert await client.emoji.delete_custom_emoji(1, 5) is None


# Interactions ----------------------------------------------------------------


async def test_create_interaction_response_default_returns_none(capture_client):
    client, calls = capture_client
    result = await client.interactions.create_interaction_response(1, "t", 4, {"content": "x"})
    assert result is None
    assert calls[-1]["params"] is None and calls[-1]["model"] is None
    assert calls[-1]["json"] == {"type": 4, "data": {"content": "x"}}


async def test_create_interaction_response_with_response(capture_client):
    client, calls = capture_client
    calls.reply = {"interaction": {"id": "1", "type": 2}, "resource": {"type": 4}}
    result = await client.interactions.create_interaction_response(
        1, "t", 4, with_response=True
    )
    assert calls[-1]["params"] == {"with_response": True}
    assert isinstance(result, InteractionCallbackResponse)
    assert result.resource == {"type": 4}


async def test_original_interaction_response_returns_message(capture_client):
    client, calls = capture_client
    calls.reply = MESSAGE
    msg = await client.interactions.get_original_interaction_response(1, "t")
    assert calls[-1]["path"] == "/webhooks/1/t/messages/@original"
    assert isinstance(msg, Message) and msg.content == "hi"


async def test_followup_messages_return_message(capture_client):
    client, calls = capture_client
    calls.reply = MESSAGE
    sent = await client.interactions.create_followup_message(1, "t", content="hi", flags=64)
    assert calls[-1]["json"] == {"content": "hi", "flags": 64}
    fetched = await client.interactions.get_followup_message(1, "t", 50)
    edited = await client.interactions.edit_followup_message(1, "t", 50, content="hi")
    assert all(isinstance(m, Message) for m in (sent, fetched, edited))


async def test_delete_interaction_messages_return_none(capture_client):
    client, _ = capture_client
    assert await client.interactions.delete_original_interaction_response(1, "t") is None
    assert await client.interactions.delete_followup_message(1, "t", 2) is None


# Invites / stage -------------------------------------------------------------


async def test_get_invite_returns_invite_and_drops_with_expiration(capture_client):
    client, calls = capture_client
    calls.reply = {"code": "abc", "approximate_member_count": 5}
    invite = await client.invite.get_invite("abc", guild_scheduled_event_id=7)
    assert calls[-1]["params"] == {"with_counts": True, "guild_scheduled_event_id": 7}
    assert isinstance(invite, Invite) and invite.approximate_member_count == 5


async def test_delete_invite_returns_invite(capture_client):
    client, calls = capture_client
    calls.reply = {"code": "abc"}
    invite = await client.invite.delete_invite("abc", reason="spam")
    assert calls[-1]["headers"] == {"X-Audit-Log-Reason": "spam"}
    assert invite.code == "abc"


async def test_stage_instance_create_and_delete(capture_client):
    client, calls = capture_client
    calls.reply = {"id": "1", "guild_id": "2", "channel_id": "3", "topic": "t"}
    stage = await client.stage.create_stage_instance(
        channel_id=3, topic="t", send_start_notification=True, new_field=1
    )
    assert calls[-1]["json"] == {
        "channel_id": 3,
        "topic": "t",
        "send_start_notification": True,
        "new_field": 1,
    }
    assert isinstance(stage, StageInstance) and stage.topic == "t"
    assert await client.stage.delete_stage_instance(3) is None


# Stickers --------------------------------------------------------------------


async def test_list_nitro_sticker_packs_unwraps(capture_client):
    client, calls = capture_client
    calls.reply = {"sticker_packs": [PACK]}
    packs = await client.sticker.list_nitro_sticker_packs()
    assert calls[-1]["path"] == "/sticker-packs" and calls[-1]["model"] is None
    assert isinstance(packs[0], StickerPack)
    assert packs[0].stickers[0].name == "wave"


async def test_get_sticker_pack(capture_client):
    client, calls = capture_client
    calls.reply = PACK
    pack = await client.sticker.get_sticker_pack(80)
    assert calls[-1]["method"] == "GET" and calls[-1]["path"] == "/sticker-packs/80"
    assert isinstance(pack, StickerPack) and pack.name == "Pack"


async def test_guild_stickers_return_models(capture_client):
    client, calls = capture_client
    calls.reply = [STICKER]
    stickers = await client.sticker.list_guild_stickers(1)
    assert isinstance(stickers[0], Sticker)
    assert await client.sticker.delete_guild_sticker(1, 70) is None


# Users -----------------------------------------------------------------------


async def test_get_user_returns_user(capture_client):
    client, calls = capture_client
    calls.reply = USER
    user = await client.user.get_user(10)
    assert isinstance(user, User) and user.username == "someone"


async def test_get_current_user_guilds_params_and_models(capture_client):
    client, calls = capture_client
    calls.reply = [{"id": "1", "name": "g", "approximate_member_count": 3}]
    guilds = await client.user.get_current_user_guilds(limit=10, after=5, with_counts=True)
    assert calls[-1]["params"] == {"limit": 10, "after": 5, "with_counts": True}
    assert isinstance(guilds[0], Guild) and guilds[0].approximate_member_count == 3


async def test_get_current_user_guilds_limit_validation(capture_client):
    client, _ = capture_client
    with pytest.raises(InvalidParams):
        await client.user.get_current_user_guilds(limit=201)


async def test_get_current_user_guild_member_returns_member(capture_client):
    client, calls = capture_client
    calls.reply = {"user": USER, "nick": "n"}
    member = await client.user.get_current_user_guild_member(1)
    assert isinstance(member, Member) and member.nick == "n"
    assert calls[-1]["auth"] is True


async def test_get_connections_with_bearer_token(capture_client):
    client, calls = capture_client
    calls.reply = [{"id": "c1", "name": "me", "type": "github"}]
    connections = await client.user.get_connections(bearer_token="tok")
    assert calls[-1]["headers"] == {"Authorization": "Bearer tok"}
    assert calls[-1]["auth"] is False
    assert isinstance(connections[0], Connection) and connections[0].type == "github"


async def test_create_dm_returns_channel(capture_client):
    client, calls = capture_client
    calls.reply = {"id": "5", "type": 1, "recipients": [USER]}
    channel = await client.user.create_DM(10)
    assert isinstance(channel, Channel) and channel.recipients[0].username == "someone"


async def test_leave_guild_returns_none(capture_client):
    client, _ = capture_client
    assert await client.user.leave_guild(1) is None


# Webhooks ----------------------------------------------------------------------


async def test_create_webhook_with_avatar(capture_client):
    client, calls = capture_client
    calls.reply = WEBHOOK
    hook = await client.webhook.create_webhook(5, "hook", avatar="data:image/png;base64,x")
    assert calls[-1]["json"] == {"name": "hook", "avatar": "data:image/png;base64,x"}
    assert isinstance(hook, Webhook) and hook.name == "hook"


async def test_get_guild_webhooks_returns_list(capture_client):
    client, calls = capture_client
    calls.reply = [WEBHOOK]
    hooks = await client.webhook.get_guild_webhooks(1)
    assert calls[-1]["model"] is Webhook and calls[-1]["many"] is True
    assert hooks[0].id == 60


async def test_execute_webhook_without_wait_returns_none(capture_client):
    client, calls = capture_client
    result = await client.webhook.execute_webhook(1, "t", content="hi")
    assert result is None
    assert calls[-1]["model"] is None
    assert "wait" not in calls[-1]["params"]


async def test_execute_webhook_with_wait_returns_message(capture_client):
    client, calls = capture_client
    calls.reply = MESSAGE
    msg = await client.webhook.execute_webhook(
        1, "t", wait=True, content="hi", with_components=True, applied_tags=[4]
    )
    assert calls[-1]["params"] == {"wait": True, "with_components": True}
    assert calls[-1]["json"]["applied_tags"] == [4]
    assert isinstance(msg, Message) and msg.id == 50


async def test_execute_webhook_poll_counts_as_content(capture_client):
    client, calls = capture_client
    await client.webhook.execute_webhook(1, "t", poll={"question": {"text": "?"}})
    assert calls[-1]["json"]["poll"] == {"question": {"text": "?"}}


async def test_webhook_messages_return_message_or_none(capture_client):
    client, calls = capture_client
    calls.reply = MESSAGE
    fetched = await client.webhook.get_webhook_message(1, "t", 50)
    edited = await client.webhook.edit_webhook_message(1, "t", 50, content="x")
    assert isinstance(fetched, Message) and isinstance(edited, Message)
    calls.reply = None
    assert await client.webhook.delete_webhook_message(1, "t", 50) is None
    assert await client.webhook.delete_webhook(1) is None
    assert await client.webhook.delete_webhook_with_token(1, "t") is None
