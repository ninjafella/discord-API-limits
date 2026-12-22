"""Tests for turning gateway event payloads into models with parse_event.

The payloads are shaped like the examples in Discord's gateway events
documentation (https://docs.discord.com/developers/events/gateway-events).
"""

import datetime
import logging

import pytest

from discord_limits.gateway.events import EVENT_MODELS, parse_event
from discord_limits.objects import (
    AuditLogEntry,
    AutoModerationAction,
    AutoModerationActionExecution,
    Channel,
    ChannelPinsUpdate,
    ChannelType,
    Emoji,
    Guild,
    GuildAuditLogEntryCreate,
    GuildMembersChunk,
    InviteCreate,
    InviteDelete,
    Member,
    MessageReactionRemoveAll,
    MessageReactionRemoveEmoji,
    PartialApplication,
    PresenceUpdate,
    RateLimited,
    Ready,
    ThreadDelete,
    ThreadListSync,
    ThreadMember,
    ThreadMembersUpdate,
    ThreadMemberUpdate,
    TypingStart,
    UnavailableGuild,
    User,
    VoiceServerUpdate,
    VoiceState,
)

GUILD_ID = "197038439483310086"
CHANNEL_ID = "41771983444115456"
MESSAGE_ID = "1046124485939957760"
THREAD_ID = "1049478223478411264"

USER = {
    "id": "80351110224678912",
    "username": "nelly",
    "discriminator": "0",
    "global_name": "Nelly",
    "avatar": "8342729096ea3675442027381ff50dfe",
}

MEMBER = {
    "user": USER,
    "nick": None,
    "roles": ["41771983423143936"],
    "joined_at": "2015-04-26T06:26:56.936000+00:00",
    "deaf": False,
    "mute": False,
    "flags": 0,
}

READY = {
    "v": 10,
    "user": USER,
    "guilds": [{"id": GUILD_ID, "unavailable": True}],
    "session_id": "c5d8b6f4a3e2",
    "resume_gateway_url": "wss://gateway-us-east1-b.discord.gg",
    "shard": [0, 1],
    "application": {"id": "1046124485939957761", "flags": 8667136},
}


# --------------------------------------------------------------------------- #
#   READY and GUILD_CREATE
# --------------------------------------------------------------------------- #


def test_ready_parses_with_required_fields():
    ready = parse_event("READY", READY)
    assert isinstance(ready, Ready)
    assert ready.v == 10
    assert ready.resume_gateway_url == "wss://gateway-us-east1-b.discord.gg"
    assert isinstance(ready.application, PartialApplication)
    assert ready.application.id == 1046124485939957761
    assert ready.application.flags == 8667136
    assert ready.guilds == [UnavailableGuild(id=int(GUILD_ID), unavailable=True)]


@pytest.mark.parametrize("missing", ["resume_gateway_url", "v", "application"])
def test_ready_without_required_field_falls_back_to_dict(missing, caplog):
    payload = {k: v for k, v in READY.items() if k != missing}
    with caplog.at_level(logging.WARNING, logger="discord_limits.gateway"):
        result = parse_event("READY", payload)
    # No made-up default: the raw payload is passed on and a warning logged.
    assert result is payload
    assert "Couldn't parse READY" in caplog.text


def test_unavailable_guild_create_becomes_unavailable_guild(caplog):
    payload = {"id": GUILD_ID, "unavailable": True}
    with caplog.at_level(logging.WARNING, logger="discord_limits.gateway"):
        result = parse_event("GUILD_CREATE", payload)
    assert isinstance(result, UnavailableGuild)
    assert result.id == int(GUILD_ID)
    assert result.unavailable is True
    assert caplog.text == ""  # not a failed Guild parse


def test_available_guild_create_is_still_a_guild():
    payload = {"id": GUILD_ID, "name": "Test", "owner_id": USER["id"], "roles": []}
    assert isinstance(parse_event("GUILD_CREATE", payload), Guild)


# --------------------------------------------------------------------------- #
#   Server events
# --------------------------------------------------------------------------- #


def test_audit_log_entry_create_keeps_guild_id():
    payload = {
        "id": "1046124485939957762",
        "action_type": 20,
        "target_id": USER["id"],
        "user_id": "1046124485939957763",
        "changes": [],
        "reason": "spam",
        "guild_id": GUILD_ID,
    }
    entry = parse_event("GUILD_AUDIT_LOG_ENTRY_CREATE", payload)
    assert isinstance(entry, GuildAuditLogEntryCreate)
    assert isinstance(entry, AuditLogEntry)  # still usable as an entry
    assert entry.guild_id == int(GUILD_ID)
    assert entry.action_type == 20
    assert entry.reason == "spam"
    assert entry.to_dict()["guild_id"] == GUILD_ID


def test_guild_members_chunk():
    payload = {
        "guild_id": GUILD_ID,
        "members": [MEMBER],
        "chunk_index": 0,
        "chunk_count": 1,
        "not_found": ["123"],
        "presences": [
            {
                "user": {"id": USER["id"]},
                "status": "online",
                "activities": [{"name": "Rocket League", "type": 0}],
                "client_status": {"desktop": "online"},
            }
        ],
        "nonce": "abc",
    }
    chunk = parse_event("GUILD_MEMBERS_CHUNK", payload)
    assert isinstance(chunk, GuildMembersChunk)
    assert chunk.guild_id == int(GUILD_ID)
    assert isinstance(chunk.members[0], Member)
    assert chunk.members[0].user is not None
    assert chunk.chunk_index == 0 and chunk.chunk_count == 1
    assert chunk.not_found == [123]
    assert isinstance(chunk.presences[0], PresenceUpdate)
    assert chunk.presences[0].guild_id is None
    assert chunk.nonce == "abc"


def test_presence_update():
    payload = {
        "user": {"id": USER["id"]},
        "guild_id": GUILD_ID,
        "status": "dnd",
        "activities": [{"name": "Rocket League", "type": 0, "created_at": 1}],
        "client_status": {"desktop": "dnd", "mobile": "idle"},
    }
    presence = parse_event("PRESENCE_UPDATE", payload)
    assert isinstance(presence, PresenceUpdate)
    assert presence.user == {"id": USER["id"]}
    assert presence.guild_id == int(GUILD_ID)
    assert presence.status == "dnd"
    assert presence.activities[0]["name"] == "Rocket League"
    assert presence.client_status == {"desktop": "dnd", "mobile": "idle"}


def test_invite_create():
    payload = {
        "channel_id": CHANNEL_ID,
        "code": "abc123",
        "created_at": "2026-12-22T18:00:00.000000+00:00",
        "guild_id": GUILD_ID,
        "inviter": USER,
        "max_age": 86400,
        "max_uses": 0,
        "temporary": False,
        "uses": 0,
        "expires_at": "2026-12-23T18:00:00.000000+00:00",
    }
    invite = parse_event("INVITE_CREATE", payload)
    assert isinstance(invite, InviteCreate)
    assert invite.channel_id == int(CHANNEL_ID)
    assert invite.code == "abc123"
    assert invite.created_at == datetime.datetime(
        2026, 12, 22, 18, tzinfo=datetime.timezone.utc
    )
    assert isinstance(invite.inviter, User)
    assert invite.max_age == 86400
    assert invite.expires_at is not None


def test_invite_delete():
    payload = {"channel_id": CHANNEL_ID, "guild_id": GUILD_ID, "code": "abc123"}
    invite = parse_event("INVITE_DELETE", payload)
    assert isinstance(invite, InviteDelete)
    assert invite.code == "abc123"
    assert invite.guild_id == int(GUILD_ID)


def test_auto_moderation_action_execution():
    payload = {
        "guild_id": GUILD_ID,
        "action": {"type": 1, "metadata": {"custom_message": "no"}},
        "rule_id": "1046124485939957764",
        "rule_trigger_type": 1,
        "user_id": USER["id"],
        "channel_id": CHANNEL_ID,
        "message_id": MESSAGE_ID,
        "content": "bad word",
        "matched_keyword": "bad*",
        "matched_content": "bad",
    }
    execution = parse_event("AUTO_MODERATION_ACTION_EXECUTION", payload)
    assert isinstance(execution, AutoModerationActionExecution)
    assert isinstance(execution.action, AutoModerationAction)
    assert execution.action.type == 1
    assert execution.rule_id == 1046124485939957764
    assert execution.alert_system_message_id is None
    assert execution.matched_content == "bad"


def test_rate_limited():
    payload = {
        "opcode": 8,
        "retry_after": 1.5,
        "meta": {"guild_id": GUILD_ID, "nonce": "abc"},
    }
    limited = parse_event("RATE_LIMITED", payload)
    assert isinstance(limited, RateLimited)
    assert limited.opcode == 8
    assert limited.retry_after == 1.5
    assert limited.meta["nonce"] == "abc"


# --------------------------------------------------------------------------- #
#   Channel and thread events
# --------------------------------------------------------------------------- #


def test_channel_pins_update():
    payload = {
        "guild_id": GUILD_ID,
        "channel_id": CHANNEL_ID,
        "last_pin_timestamp": "2026-12-22T18:00:00+00:00",
    }
    pins = parse_event("CHANNEL_PINS_UPDATE", payload)
    assert isinstance(pins, ChannelPinsUpdate)
    assert pins.channel_id == int(CHANNEL_ID)
    assert pins.last_pin_timestamp is not None

    # Unpinning the last message sends a null timestamp.
    cleared = parse_event(
        "CHANNEL_PINS_UPDATE", {"channel_id": CHANNEL_ID, "last_pin_timestamp": None}
    )
    assert cleared.last_pin_timestamp is None


def test_thread_create_newly_created():
    payload = {
        "id": THREAD_ID,
        "type": 11,
        "guild_id": GUILD_ID,
        "parent_id": CHANNEL_ID,
        "name": "thread",
        "thread_metadata": {"archived": False, "auto_archive_duration": 1440},
        "newly_created": True,
    }
    thread = parse_event("THREAD_CREATE", payload)
    assert isinstance(thread, Channel)
    assert thread.newly_created is True
    assert thread.is_thread


def test_thread_delete():
    payload = {
        "id": THREAD_ID,
        "guild_id": GUILD_ID,
        "parent_id": CHANNEL_ID,
        "type": 11,
    }
    deleted = parse_event("THREAD_DELETE", payload)
    assert isinstance(deleted, ThreadDelete)
    assert deleted.id == int(THREAD_ID)
    assert deleted.parent_id == int(CHANNEL_ID)
    assert deleted.type is ChannelType.PUBLIC_THREAD


def test_thread_list_sync():
    payload = {
        "guild_id": GUILD_ID,
        "channel_ids": [CHANNEL_ID],
        "threads": [
            {"id": THREAD_ID, "type": 11, "guild_id": GUILD_ID, "name": "t"}
        ],
        "members": [
            {
                "id": THREAD_ID,
                "user_id": USER["id"],
                "join_timestamp": "2026-12-22T18:00:00+00:00",
                "flags": 1,
            }
        ],
    }
    sync = parse_event("THREAD_LIST_SYNC", payload)
    assert isinstance(sync, ThreadListSync)
    assert sync.channel_ids == [int(CHANNEL_ID)]
    assert isinstance(sync.threads[0], Channel)
    assert isinstance(sync.members[0], ThreadMember)
    assert sync.members[0].flags == 1


def test_thread_member_update_keeps_guild_id():
    payload = {
        "id": THREAD_ID,
        "user_id": USER["id"],
        "join_timestamp": "2026-12-22T18:00:00+00:00",
        "flags": 0,
        "guild_id": GUILD_ID,
    }
    update = parse_event("THREAD_MEMBER_UPDATE", payload)
    assert isinstance(update, ThreadMemberUpdate)
    assert isinstance(update, ThreadMember)
    assert update.guild_id == int(GUILD_ID)


def test_thread_members_update():
    payload = {
        "id": THREAD_ID,
        "guild_id": GUILD_ID,
        "member_count": 3,
        "added_members": [
            {
                "id": THREAD_ID,
                "user_id": USER["id"],
                "join_timestamp": "2026-12-22T18:00:00+00:00",
                "flags": 0,
                "member": MEMBER,
                "presence": None,
            }
        ],
        "removed_member_ids": ["1046124485939957765"],
    }
    update = parse_event("THREAD_MEMBERS_UPDATE", payload)
    assert isinstance(update, ThreadMembersUpdate)
    assert update.member_count == 3
    assert isinstance(update.added_members[0].member, Member)
    assert update.removed_member_ids == [1046124485939957765]


def test_typing_start():
    payload = {
        "channel_id": CHANNEL_ID,
        "guild_id": GUILD_ID,
        "user_id": USER["id"],
        "timestamp": 1766426400,
        "member": MEMBER,
    }
    typing = parse_event("TYPING_START", payload)
    assert isinstance(typing, TypingStart)
    assert typing.timestamp == 1766426400
    assert typing.started_at == datetime.datetime.fromtimestamp(
        1766426400, datetime.timezone.utc
    )
    assert isinstance(typing.member, Member)


def test_typing_start_in_dm():
    payload = {"channel_id": CHANNEL_ID, "user_id": USER["id"], "timestamp": 1}
    typing = parse_event("TYPING_START", payload)
    assert isinstance(typing, TypingStart)
    assert typing.guild_id is None and typing.member is None


# --------------------------------------------------------------------------- #
#   Reaction events
# --------------------------------------------------------------------------- #


def test_message_reaction_remove_all():
    payload = {"channel_id": CHANNEL_ID, "message_id": MESSAGE_ID, "guild_id": GUILD_ID}
    event = parse_event("MESSAGE_REACTION_REMOVE_ALL", payload)
    assert isinstance(event, MessageReactionRemoveAll)
    assert event.message_id == int(MESSAGE_ID)


def test_message_reaction_remove_emoji():
    payload = {
        "channel_id": CHANNEL_ID,
        "guild_id": GUILD_ID,
        "message_id": MESSAGE_ID,
        "emoji": {"id": None, "name": "🔥"},
    }
    event = parse_event("MESSAGE_REACTION_REMOVE_EMOJI", payload)
    assert isinstance(event, MessageReactionRemoveEmoji)
    assert isinstance(event.emoji, Emoji)
    assert event.emoji.name == "🔥"


# --------------------------------------------------------------------------- #
#   Voice events
# --------------------------------------------------------------------------- #


def test_voice_state_update():
    payload = {
        "guild_id": GUILD_ID,
        "channel_id": CHANNEL_ID,
        "user_id": USER["id"],
        "member": MEMBER,
        "session_id": "90326bd25d71d39b9ef95b299e3872ff",
        "deaf": False,
        "mute": False,
        "self_deaf": False,
        "self_mute": True,
        "self_stream": False,
        "self_video": False,
        "suppress": False,
        "request_to_speak_timestamp": "2026-12-22T18:00:00+00:00",
    }
    state = parse_event("VOICE_STATE_UPDATE", payload)
    assert isinstance(state, VoiceState)
    assert state.user_id == int(USER["id"])
    assert state.self_mute is True
    assert isinstance(state.member, Member)
    assert state.request_to_speak_timestamp is not None

    # Leaving a voice channel sends a null channel_id.
    left = parse_event("VOICE_STATE_UPDATE", {**payload, "channel_id": None})
    assert isinstance(left, VoiceState) and left.channel_id is None


def test_voice_server_update():
    payload = {
        "token": "my_token",
        "guild_id": GUILD_ID,
        "endpoint": "sweetwater-12345.discord.media:2048",
    }
    update = parse_event("VOICE_SERVER_UPDATE", payload)
    assert isinstance(update, VoiceServerUpdate)
    assert update.token == "my_token"
    assert update.endpoint == "sweetwater-12345.discord.media:2048"

    gone = parse_event("VOICE_SERVER_UPDATE", {**payload, "endpoint": None})
    assert isinstance(gone, VoiceServerUpdate) and gone.endpoint is None


# --------------------------------------------------------------------------- #
#   Mapping table
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "event, model",
    [
        ("GUILD_AUDIT_LOG_ENTRY_CREATE", GuildAuditLogEntryCreate),
        ("GUILD_MEMBERS_CHUNK", GuildMembersChunk),
        ("PRESENCE_UPDATE", PresenceUpdate),
        ("INVITE_CREATE", InviteCreate),
        ("INVITE_DELETE", InviteDelete),
        ("AUTO_MODERATION_ACTION_EXECUTION", AutoModerationActionExecution),
        ("RATE_LIMITED", RateLimited),
        ("CHANNEL_PINS_UPDATE", ChannelPinsUpdate),
        ("THREAD_DELETE", ThreadDelete),
        ("THREAD_LIST_SYNC", ThreadListSync),
        ("THREAD_MEMBER_UPDATE", ThreadMemberUpdate),
        ("THREAD_MEMBERS_UPDATE", ThreadMembersUpdate),
        ("TYPING_START", TypingStart),
        ("MESSAGE_REACTION_REMOVE_ALL", MessageReactionRemoveAll),
        ("MESSAGE_REACTION_REMOVE_EMOJI", MessageReactionRemoveEmoji),
        ("VOICE_STATE_UPDATE", VoiceState),
        ("VOICE_SERVER_UPDATE", VoiceServerUpdate),
    ],
)
def test_event_models_mapping(event, model):
    assert EVENT_MODELS[event] is model


def test_unmapped_event_stays_a_dict():
    payload = {"guild_id": GUILD_ID}
    assert parse_event("WEBHOOKS_UPDATE", payload) is payload
