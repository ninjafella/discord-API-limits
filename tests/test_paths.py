"""Accuracy tests: assert each path helper builds the request Discord expects.

Uses the ``capture_client`` fixture, which records the (method, path, json,
params, headers) passed to ``_request`` without any network activity.
"""

import pytest

from discord_limits.errors import InvalidParams


async def test_get_channel_messages_limit_validation(capture_client):
    client, calls = capture_client
    with pytest.raises(InvalidParams):
        await client.channel.get_channel_messages(1, limit=0)
    with pytest.raises(InvalidParams):
        await client.channel.get_channel_messages(1, limit=101)
    await client.channel.get_channel_messages(1, limit=50)
    assert calls[-1]["params"]["limit"] == 50


async def test_get_reactions_limit_validation_and_type(capture_client):
    client, calls = capture_client
    with pytest.raises(InvalidParams):
        await client.channel.get_reactions(1, 2, "x", limit=0)
    await client.channel.get_reactions(1, 2, "x", limit=10, type=1)
    assert calls[-1]["params"]["type"] == 1


async def test_reaction_emoji_is_url_encoded(capture_client):
    client, calls = capture_client
    await client.channel.add_reaction(1, 2, "👍")
    assert "%F0%9F%91%8D" in calls[-1]["path"]
    assert calls[-1]["method"] == "PUT"
    assert calls[-1]["path"].endswith("/@me")


async def test_start_thread_in_forum_valid_duration(capture_client):
    client, calls = capture_client
    await client.channel.start_thread_in_forum(
        1, "name", 1440, {"content": "hi"}, rate_limit_per_user=None
    )
    body = calls[-1]["json"]
    assert body["auto_archive_duration"] == 1440
    assert "rate_limit_per_user" not in body  # None omitted
    assert body["message"] == {"content": "hi"}


async def test_start_thread_in_forum_invalid_duration_raises(capture_client):
    client, _ = capture_client
    with pytest.raises(InvalidParams):
        await client.channel.start_thread_in_forum(1, "name", 999, {"content": "hi"})


async def test_start_thread_in_forum_requires_message_content(capture_client):
    client, _ = capture_client
    with pytest.raises(InvalidParams):
        await client.channel.start_thread_in_forum(1, "name", 1440, {})


async def test_create_message_new_fields(capture_client):
    client, calls = capture_client
    await client.channel.create_message(1, content="hi", flags=4, nonce="abc")
    body = calls[-1]["json"]
    assert body["flags"] == 4
    assert body["nonce"] == "abc"


async def test_edit_channel_accepts_forum_fields(capture_client):
    client, calls = capture_client
    await client.channel.edit_channel(1, available_tags=[{"name": "t"}], default_forum_layout=1)
    body = calls[-1]["json"]
    assert body["available_tags"] == [{"name": "t"}]
    assert body["default_forum_layout"] == 1


async def test_modify_guild_member_uses_communication_disabled_until(capture_client):
    client, calls = capture_client
    await client.guild.modify_guild_member(1, 2, timeout="2026-01-01T00:00:00Z")
    body = calls[-1]["json"]
    assert body.get("communication_disabled_until") == "2026-01-01T00:00:00Z"
    assert "timeout" not in body


async def test_ban_uses_delete_message_seconds_in_body(capture_client):
    client, calls = capture_client
    await client.guild.ban(1, 2, delete_message_days=1)
    assert calls[-1]["json"] == {"delete_message_seconds": 86400}
    assert calls[-1]["params"] is None
    assert calls[-1]["method"] == "PUT"


async def test_ban_seconds_takes_precedence(capture_client):
    client, calls = capture_client
    await client.guild.ban(1, 2, delete_message_seconds=3600)
    assert calls[-1]["json"] == {"delete_message_seconds": 3600}


async def test_ban_validates_range(capture_client):
    client, _ = capture_client
    with pytest.raises(InvalidParams):
        await client.guild.ban(1, 2, delete_message_seconds=999999)


async def test_prune_members_include_roles_is_array(capture_client):
    client, calls = capture_client
    calls.reply = {"pruned": 0}  # the methods unwrap "pruned"
    await client.guild.prune_members(1, roles=[10, 20])
    assert calls[-1]["json"]["include_roles"] == [10, 20]


async def test_estimate_pruned_members_include_roles_comma_joined(capture_client):
    client, calls = capture_client
    calls.reply = {"pruned": 0}  # the methods unwrap "pruned"
    await client.guild.estimate_pruned_members(1, roles=[10, 20])
    assert calls[-1]["params"]["include_roles"] == "10,20"


async def test_create_role_accepts_icon(capture_client):
    client, calls = capture_client
    await client.guild.create_role(1, name="r", icon="data")
    assert calls[-1]["json"]["icon"] == "data"


async def test_edit_guild_accepts_image_fields(capture_client):
    client, calls = capture_client
    await client.guild.edit_guild(1, icon="i", banner="b", splash="s")
    body = calls[-1]["json"]
    assert body["icon"] == "i" and body["banner"] == "b" and body["splash"] == "s"


async def test_get_webhook_message_thread_id_in_params(capture_client):
    client, calls = capture_client
    await client.webhook.get_webhook_message(1, "t", 2, thread_id=99)
    assert calls[-1]["params"].get("thread_id") == 99


async def test_edit_webhook_message_no_null_wipe(capture_client):
    client, calls = capture_client
    await client.webhook.edit_webhook_message(1, "t", 2, thread_id=99, embeds=[{"x": 1}])
    assert calls[-1]["params"].get("thread_id") == 99
    assert set(calls[-1]["json"].keys()) == {"embeds"}


async def test_delete_webhook_message_thread_id_in_params(capture_client):
    client, calls = capture_client
    await client.webhook.delete_webhook_message(1, "t", 2, thread_id=99)
    assert calls[-1]["params"].get("thread_id") == 99


async def test_execute_webhook_allows_components_only(capture_client):
    client, calls = capture_client
    await client.webhook.execute_webhook(1, "t", components=[{"type": 1}])
    assert calls[-1]["json"]["components"] == [{"type": 1}]


async def test_execute_webhook_requires_some_content(capture_client):
    client, _ = capture_client
    with pytest.raises(InvalidParams):
        await client.webhook.execute_webhook(1, "t")


async def test_edit_original_interaction_response_no_null_wipe(capture_client):
    client, calls = capture_client
    await client.interactions.edit_original_interaction_response(1, "t", content="hey")
    assert set(calls[-1]["json"].keys()) == {"content"}


async def test_delete_followup_thread_id_in_params_not_body(capture_client):
    client, calls = capture_client
    await client.interactions.delete_followup_message(1, "t", 2, thread_id=99)
    assert calls[-1]["params"].get("thread_id") == 99
    assert calls[-1]["json"] is None


async def test_get_audit_logs_after_param(capture_client):
    client, calls = capture_client
    await client.audit_logs.get_audit_logs(1, after=5)
    assert calls[-1]["params"].get("after") == 5


async def test_get_audit_logs_limit_validation(capture_client):
    client, _ = capture_client
    with pytest.raises(InvalidParams):
        await client.audit_logs.get_audit_logs(1, limit=101)


async def test_app_commands_with_localizations_sent(capture_client):
    client, calls = capture_client
    await client.application.get_guild_application_commands(1, 2, with_localisations=True)
    assert calls[-1]["params"].get("with_localizations") is True


async def test_edit_command_sends_every_key(capture_client):
    client, calls = capture_client
    await client.application.edit_global_application_command(
        1, 2, {"name": "n", "nsfw": True, "default_member_permissions": "8", "new_field": 1}
    )
    body = calls[-1]["json"]
    assert body["nsfw"] is True
    assert body["default_member_permissions"] == "8"
    # Fields Discord adds later go straight through: there's no allowlist.
    assert body["new_field"] == 1


async def test_automod_create_sends_reason(capture_client):
    client, calls = capture_client
    await client.auto_moderation.create_auto_moderation_rule(1, reason="because", name="r")
    assert calls[-1]["headers"].get("X-Audit-Log-Reason") == "because"
    assert calls[-1]["json"]["name"] == "r"


async def test_automod_delete_sends_reason(capture_client):
    client, calls = capture_client
    await client.auto_moderation.delete_auto_moderation_rule(1, 2, reason="cleanup")
    assert calls[-1]["headers"].get("X-Audit-Log-Reason") == "cleanup"


async def test_edit_current_user_accepts_avatar_and_banner(capture_client):
    client, calls = capture_client
    await client.user.edit_current_user(avatar="a", banner="b")
    assert calls[-1]["json"] == {"avatar": "a", "banner": "b"}


async def test_create_group_dm_sends_nicks(capture_client):
    client, calls = capture_client
    await client.user.create_group_DM(["tok"], nicks={1: "n"})
    assert calls[-1]["json"].get("nicks") == {1: "n"}


async def test_bulk_delete_rejects_old_messages(capture_client):
    client, _ = capture_client
    # Snowflake 0 -> 2015, older than 14 days.
    from discord_limits.errors import OldMessageID

    with pytest.raises(OldMessageID):
        await client.channel.bulk_delete_messages(1, [0])
