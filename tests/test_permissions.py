"""Tests for the Intents/Permissions flags and the permission calculation."""

import datetime
import time

import pytest
from aiohttp import web

from discord_limits import (
    Intents,
    Permissions,
    base_permissions,
    channel_permissions,
)
from discord_limits.objects import (
    ApplicationCommand,
    Channel,
    Guild,
    Member,
    PermissionOverwrite,
    Role,
)

P = Permissions
GUILD_ID = 100
OWNER_ID = 1
USER_ID = 2
MODS = 200
MUTED = 300


def _guild(everyone=P.VIEW_CHANNEL | P.SEND_MESSAGES, mods=P.KICK_MEMBERS):
    return Guild.from_dict(
        {
            "id": str(GUILD_ID),
            "owner_id": str(OWNER_ID),
            "roles": [
                {"id": str(GUILD_ID), "name": "@everyone", "permissions": str(int(everyone))},
                {"id": str(MODS), "name": "Mods", "permissions": str(int(mods))},
                {"id": str(MUTED), "name": "Muted", "permissions": "0"},
            ],
        }
    )


def _member(user_id=USER_ID, roles=(), timed_out_until=None, with_user=True):
    data = {"roles": [str(r) for r in roles]}
    if with_user:
        data["user"] = {"id": str(user_id), "username": "someone"}
    if timed_out_until is not None:
        data["communication_disabled_until"] = timed_out_until.isoformat()
    return Member.from_dict(data)


def _channel(*overwrites, type=0, channel_id=500, parent_id=None):
    return Channel(
        id=channel_id,
        type=type,
        parent_id=parent_id,
        permission_overwrites=[
            PermissionOverwrite(id=i, type=t, allow=a, deny=d)
            for i, t, a, d in overwrites
        ],
    )


# --- Flags ------------------------------------------------------------------


def test_default_intents_leave_out_the_privileged_ones():
    default = Intents.default()
    assert Intents.GUILD_MESSAGES in default
    for intent in Intents.privileged():
        assert intent not in default
    assert Intents.all() == default | Intents.privileged()


def test_intent_values_match_discord():
    assert Intents.MESSAGE_CONTENT == 1 << 15
    assert Intents.DIRECT_MESSAGE_POLLS == 1 << 25


def test_permission_values_match_discord():
    assert P.ADMINISTRATOR == 8
    assert P.PIN_MESSAGES == 1 << 51
    assert P.BYPASS_SLOWMODE == 1 << 52
    assert P.ADMINISTRATOR in P.requiring_2fa()
    assert P.SEND_MESSAGES not in P.requiring_2fa()


def test_unknown_permission_bits_are_kept():
    future = 1 << 60
    perms = Permissions(future | int(P.SEND_MESSAGES))
    assert int(perms) == future | int(P.SEND_MESSAGES)
    assert P.SEND_MESSAGES in perms


def test_models_parse_and_dump_permissions_as_strings():
    role = Role.from_dict({"id": "1", "name": "r", "permissions": "2112"})
    assert isinstance(role.permissions, Permissions)
    assert role.permissions == P.SEND_MESSAGES | P.ADD_REACTIONS
    assert role.to_dict()["permissions"] == "2112"

    overwrite = PermissionOverwrite.from_dict(
        {"id": "1", "type": 0, "allow": "1024", "deny": "2048"}
    )
    assert overwrite.allow == P.VIEW_CHANNEL and overwrite.deny == P.SEND_MESSAGES

    cmd = ApplicationCommand.from_dict(
        {"id": "1", "application_id": "2", "name": "ban", "default_member_permissions": "4"}
    )
    assert cmd.default_member_permissions == P.BAN_MEMBERS


async def test_client_sends_permissions_as_strings(make_client):
    seen = {}

    async def create_role(request):
        seen["body"] = await request.json()
        return web.json_response(
            {"id": "1", "name": "r"},
            headers={
                "X-RateLimit-Limit": "5",
                "X-RateLimit-Remaining": "4",
                "X-RateLimit-Reset": str(time.time() + 5),
                "X-RateLimit-Reset-After": "5",
                "X-RateLimit-Bucket": "b",
            },
        )

    client = await make_client([("POST", "/guilds/{gid}/roles", create_role)])
    await client.guild.create_role(1, name="r", permissions=P.KICK_MEMBERS | P.BAN_MEMBERS)
    assert seen["body"]["permissions"] == "6"


async def test_edit_channel_permissions_accepts_flags(capture_client):
    client, calls = capture_client
    await client.channel.edit_channel_permissions(1, 2, P.VIEW_CHANNEL, 0, 0)
    assert calls[-1]["json"] == {"allow": "1024", "deny": "0", "type": 0}


# --- Server-wide permissions ------------------------------------------------


def test_owner_has_every_permission():
    perms = base_permissions(_guild(everyone=P(0)), _member(user_id=OWNER_ID))
    assert perms == P.all()


def test_everyone_and_roles_are_combined():
    perms = base_permissions(_guild(), _member(roles=[MODS]))
    assert perms == P.VIEW_CHANNEL | P.SEND_MESSAGES | P.KICK_MEMBERS


def test_administrator_grants_everything():
    perms = base_permissions(_guild(mods=P.ADMINISTRATOR), _member(roles=[MODS]))
    assert perms == P.all()


def test_timed_out_member_keeps_only_viewing():
    later = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
    perms = base_permissions(_guild(), _member(roles=[MODS], timed_out_until=later))
    assert perms == P.VIEW_CHANNEL  # READ_MESSAGE_HISTORY wasn't granted


def test_expired_timeout_is_ignored():
    earlier = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)
    perms = base_permissions(_guild(), _member(timed_out_until=earlier))
    assert P.SEND_MESSAGES in perms


def test_owner_without_user_needs_user_id():
    guild, member = _guild(everyone=P(0)), _member(with_user=False)
    assert base_permissions(guild, member) == P(0)
    assert base_permissions(guild, member, user_id=OWNER_ID) == P.all()


# --- Channel overwrites -----------------------------------------------------


def test_everyone_overwrite_applies_first():
    channel = _channel((GUILD_ID, 0, P(0), P.SEND_MESSAGES))
    perms = channel_permissions(_guild(), _member(), channel)
    assert P.SEND_MESSAGES not in perms and P.VIEW_CHANNEL in perms


def test_role_allow_beats_everyone_deny():
    channel = _channel(
        (GUILD_ID, 0, P(0), P.SEND_MESSAGES),
        (MODS, 0, P.SEND_MESSAGES, P(0)),
    )
    assert P.SEND_MESSAGES in channel_permissions(_guild(), _member(roles=[MODS]), channel)


def test_one_roles_allow_beats_another_roles_deny():
    channel = _channel(
        (MUTED, 0, P(0), P.SEND_MESSAGES),
        (MODS, 0, P.SEND_MESSAGES, P(0)),
    )
    perms = channel_permissions(_guild(), _member(roles=[MUTED, MODS]), channel)
    assert P.SEND_MESSAGES in perms


def test_member_overwrite_comes_last():
    channel = _channel(
        (MODS, 0, P.SEND_MESSAGES, P(0)),
        (USER_ID, 1, P(0), P.SEND_MESSAGES),
    )
    perms = channel_permissions(_guild(), _member(roles=[MODS]), channel)
    assert P.SEND_MESSAGES not in perms


def test_administrators_ignore_overwrites():
    channel = _channel((GUILD_ID, 0, P(0), P.VIEW_CHANNEL))
    perms = channel_permissions(_guild(mods=P.ADMINISTRATOR), _member(roles=[MODS]), channel)
    assert perms == P.all()


def test_no_view_channel_means_no_permissions():
    channel = _channel((GUILD_ID, 0, P(0), P.VIEW_CHANNEL))
    assert channel_permissions(_guild(), _member(roles=[MODS]), channel) == P(0)


def test_no_send_messages_removes_what_depends_on_it():
    guild = _guild(everyone=P.VIEW_CHANNEL | P.SEND_MESSAGES | P.ATTACH_FILES | P.EMBED_LINKS)
    channel = _channel((GUILD_ID, 0, P(0), P.SEND_MESSAGES))
    perms = channel_permissions(guild, _member(), channel)
    assert perms == P.VIEW_CHANNEL


def test_thread_uses_parent_overwrites_and_thread_send_permission():
    guild = _guild(everyone=P.VIEW_CHANNEL | P.SEND_MESSAGES)
    parent = _channel((GUILD_ID, 0, P.SEND_MESSAGES_IN_THREADS, P(0)))
    thread = _channel(type=11, channel_id=501, parent_id=parent.id)
    perms = channel_permissions(guild, _member(), thread, parent=parent)
    assert P.SEND_MESSAGES in perms

    no_thread_send = _channel()
    perms = channel_permissions(guild, _member(), thread, parent=no_thread_send)
    assert P.SEND_MESSAGES not in perms  # SEND_MESSAGES alone isn't enough
    with pytest.raises(ValueError):
        channel_permissions(guild, _member(), thread)


def test_guild_permissions_for_shortcut():
    guild = _guild()
    member = _member(roles=[MODS])
    assert guild.permissions_for(member) == base_permissions(guild, member)
    channel = _channel((GUILD_ID, 0, P(0), P.SEND_MESSAGES))
    assert guild.permissions_for(member, channel) == channel_permissions(guild, member, channel)


# --- Review fixes -----------------------------------------------------------


def test_removing_a_flag_keeps_unknown_bits():
    future = 1 << 53
    perms = P(future | int(P.SEND_MESSAGES))
    assert int(perms & ~P.SEND_MESSAGES) == future
    # The same holds for intents.
    intents = Intents(1 << 40 | int(Intents.GUILDS))
    assert int(intents & ~Intents.GUILDS) == 1 << 40
    # Inverting is still its own undo for known values.
    assert ~~P.SEND_MESSAGES == P.SEND_MESSAGES


def test_everyone_in_member_roles_isnt_applied_twice():
    # Some payloads list the @everyone role (the server's ID) among the
    # member's roles. Its overwrite must not then count as a role overwrite,
    # where its allow would beat the Mods deny.
    guild = _guild(everyone=P.VIEW_CHANNEL | P.SEND_MESSAGES | P.ATTACH_FILES)
    channel = _channel(
        (GUILD_ID, 0, P.ATTACH_FILES, P(0)),
        (MODS, 0, P(0), P.ATTACH_FILES),
    )
    perms = channel_permissions(guild, _member(roles=[MODS, GUILD_ID]), channel)
    assert P.ATTACH_FILES not in perms
    # And the base permissions are the same with or without it listed.
    assert base_permissions(guild, _member(roles=[MODS, GUILD_ID])) == base_permissions(
        guild, _member(roles=[MODS])
    )


@pytest.mark.parametrize("channel_type", [2, 13])
def test_voice_channel_without_connect_keeps_only_viewing(channel_type):
    everyone = (
        P.VIEW_CHANNEL
        | P.CONNECT
        | P.SPEAK
        | P.SEND_MESSAGES
        | P.SET_VOICE_CHANNEL_STATUS
    )
    guild = _guild(everyone=everyone, mods=P.MANAGE_CHANNELS)
    channel = _channel((GUILD_ID, 0, P(0), P.CONNECT), type=channel_type)
    perms = channel_permissions(guild, _member(roles=[MODS]), channel)
    assert perms == P.VIEW_CHANNEL | P.SET_VOICE_CHANNEL_STATUS

    # With CONNECT nothing is taken away.
    open_channel = _channel(type=channel_type)
    perms = channel_permissions(guild, _member(roles=[MODS]), open_channel)
    assert P.SPEAK in perms and P.MANAGE_CHANNELS in perms


def test_text_channel_ignores_the_connect_rule():
    guild = _guild(everyone=P.VIEW_CHANNEL | P.SEND_MESSAGES)
    assert P.SEND_MESSAGES in channel_permissions(guild, _member(), _channel(type=0))
