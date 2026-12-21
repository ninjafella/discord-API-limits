"""Tests for the dataclass models and the generic parser behind them."""

import datetime

import pytest

from discord_limits.objects import (
    Channel,
    ChannelType,
    Embed,
    Emoji,
    Guild,
    Interaction,
    InteractionType,
    Member,
    Message,
    MessageReactionAdd,
    MessageType,
    ModelError,
    Role,
    User,
)

USER = {
    "id": "80351110224678912",
    "username": "nelly",
    "discriminator": "0",
    "global_name": "Nelly",
    "avatar": "8342729096ea3675442027381ff50dfe",
    "public_flags": 64,
}

MESSAGE = {
    "id": "1100000000000000001",
    "channel_id": "668872612134256647",
    "guild_id": "668872612134256641",
    "author": USER,
    "member": {
        "roles": ["668872691549470735"],
        "joined_at": "2020-01-20T17:40:57.787000+00:00",
        "nick": None,
        "deaf": False,
        "mute": False,
        "flags": 0,
    },
    "content": "hello googly",
    "timestamp": "2026-12-21T12:00:00.000000+00:00",
    "edited_timestamp": None,
    "tts": False,
    "mention_everyone": False,
    "mentions": [USER],
    "mention_roles": [],
    "attachments": [
        {
            "id": "1100000000000000002",
            "filename": "eyes.png",
            "size": 1234,
            "url": "https://cdn.discordapp.com/x/eyes.png",
            "proxy_url": "https://media.discordapp.net/x/eyes.png",
        }
    ],
    "embeds": [{"type": "rich", "title": "t", "color": 16711680}],
    "reactions": [{"count": 2, "me": True, "emoji": {"id": None, "name": "👀"}}],
    "pinned": False,
    "type": 19,
    "flags": 0,
    "message_reference": {
        "type": 0,
        "message_id": "1100000000000000000",
        "channel_id": "668872612134256647",
    },
    "referenced_message": {
        "id": "1100000000000000000",
        "channel_id": "668872612134256647",
        "author": USER,
        "content": "original",
        "timestamp": "2026-12-21T11:59:00+00:00",
    },
    # A field this version of the library has never heard of.
    "some_field_discord_adds_in_2027": {"x": 1},
}


# --------------------------------------------------------------------------- #
#   Generic parser behaviour
# --------------------------------------------------------------------------- #


def test_snowflakes_become_ints():
    user = User.from_dict(USER)
    assert user.id == 80351110224678912
    assert isinstance(user.id, int)


def test_unknown_fields_are_ignored_but_kept_on_raw():
    msg = Message.from_dict(MESSAGE)
    assert msg.raw["some_field_discord_adds_in_2027"] == {"x": 1}
    assert not hasattr(msg, "some_field_discord_adds_in_2027")


def test_raw_is_not_in_repr_or_equality():
    a = User.from_dict(USER)
    b = User.from_dict({**USER, "extra": True})
    assert a == b
    assert "raw" not in repr(a)


def test_nested_models_are_typed():
    msg = Message.from_dict(MESSAGE)
    assert isinstance(msg.author, User)
    assert isinstance(msg.member, Member)
    assert msg.member.roles == [668872691549470735]
    assert isinstance(msg.mentions[0], User)
    assert msg.attachments[0].filename == "eyes.png"
    assert isinstance(msg.embeds[0], Embed)
    assert msg.reactions[0].emoji.name == "👀"
    assert isinstance(msg.referenced_message, Message)
    assert msg.referenced_message.content == "original"


def test_timestamps_become_aware_datetimes():
    msg = Message.from_dict(MESSAGE)
    assert msg.timestamp == datetime.datetime(
        2026, 12, 21, 12, 0, tzinfo=datetime.timezone.utc
    )
    assert msg.edited_timestamp is None
    assert msg.member.joined_at.year == 2020


def test_known_enum_values_become_enum_members():
    msg = Message.from_dict(MESSAGE)
    assert msg.type is MessageType.REPLY
    assert msg.is_reply


def test_unknown_enum_values_stay_as_ints():
    channel = Channel.from_dict({"id": "1", "type": 99})
    assert channel.type == 99
    assert not isinstance(channel.type, ChannelType)


def test_missing_required_field_raises_model_error():
    with pytest.raises(ModelError, match="missing required field.*username"):
        User.from_dict({"id": "1"})


def test_bad_value_raises_model_error_naming_the_field():
    with pytest.raises(ModelError, match=r"User\.id"):
        User.from_dict({"id": "not-a-number", "username": "x"})


def test_non_mapping_raises_model_error():
    with pytest.raises(ModelError):
        User.from_dict(["not", "a", "dict"])  # type: ignore[arg-type]


def test_from_list():
    users = User.from_list([USER, {**USER, "id": "2"}])
    assert [u.id for u in users] == [80351110224678912, 2]


def test_null_for_optional_field_is_none():
    member = Member.from_dict({"nick": None, "roles": []})
    assert member.nick is None
    assert member.user is None


def test_permission_strings_become_ints():
    role = Role.from_dict({"id": "5", "name": "Mod", "permissions": "1099511627775"})
    assert role.permissions == 1099511627775


# --------------------------------------------------------------------------- #
#   Serialising
# --------------------------------------------------------------------------- #


def test_to_dict_round_trip():
    user = User.from_dict(USER)
    data = user.to_dict()
    assert data["id"] == "80351110224678912"  # snowflakes go back as strings
    assert "raw" not in data
    assert User.from_dict(data) == user


def test_to_dict_omits_none_and_serialises_nested():
    msg = Message.from_dict(MESSAGE)
    data = msg.to_dict()
    assert "edited_timestamp" not in data
    assert data["timestamp"] == "2026-12-21T12:00:00+00:00"
    assert data["member"]["roles"] == ["668872691549470735"]
    assert data["type"] == 19 and type(data["type"]) is int


# --------------------------------------------------------------------------- #
#   Model specific helpers
# --------------------------------------------------------------------------- #


def test_user_helpers():
    user = User.from_dict(USER)
    assert user.mention == "<@80351110224678912>"
    assert user.display_name == "Nelly"
    assert str(user) == "Nelly"
    assert user.avatar_url.endswith(f"/avatars/{user.id}/{user.avatar}.png")
    no_global = User.from_dict({**USER, "global_name": None})
    assert no_global.display_name == "nelly"


def test_animated_avatar_is_gif():
    user = User(id=1, username="a", avatar="a_abc")
    assert user.avatar_url.endswith(".gif")


def test_default_avatar_new_username_system():
    uid = 80351110224678912
    user = User(id=uid, username="a")
    expected = (uid >> 22) % 6
    assert user.avatar_url == f"https://cdn.discordapp.com/embed/avatars/{expected}.png"


def test_default_avatar_legacy_discriminator():
    user = User(id=80351110224678912, username="a", discriminator="1234")
    assert user.avatar_url == "https://cdn.discordapp.com/embed/avatars/4.png"


def test_default_avatar_non_numeric_discriminator_does_not_raise():
    user = User(id=80351110224678912, username="a", discriminator="x")
    assert user.avatar_url.endswith("/0.png")


def test_member_display_name_prefers_nick():
    member = Member(user=User.from_dict(USER), nick="Nick")
    assert member.display_name == "Nick"
    member.nick = None
    assert member.display_name == "Nelly"


def test_emoji_forms():
    custom = Emoji.from_dict({"id": "123", "name": "googly", "animated": True})
    assert custom.mention == "<a:googly:123>"
    assert custom.reaction == "googly:123"
    unicode = Emoji.from_dict({"id": None, "name": "👀"})
    assert not unicode.is_custom
    assert unicode.mention == unicode.reaction == "👀"


def test_channel_thread_detection():
    thread = Channel.from_dict(
        {
            "id": "10",
            "type": 11,
            "parent_id": "9",
            "thread_metadata": {
                "archived": False,
                "auto_archive_duration": 1440,
                "archive_timestamp": "2026-12-21T12:00:00+00:00",
                "locked": False,
            },
        }
    )
    assert thread.is_thread
    assert thread.thread_metadata.auto_archive_duration == 1440
    assert thread.mention == "<#10>"
    assert not Channel(id=1, type=ChannelType.GUILD_TEXT).is_thread


def test_partial_guild_from_user_guilds_endpoint():
    guild = Guild.from_dict(
        {
            "id": "668872612134256641",
            "name": "Googly",
            "icon": None,
            "owner": True,
            "permissions": "2251799813685247",
            "features": ["COMMUNITY"],
        }
    )
    assert guild.owner is True
    assert guild.permissions == 2251799813685247
    assert guild.icon_url is None


def test_guild_default_role():
    guild = Guild.from_dict(
        {
            "id": "1",
            "name": "g",
            "roles": [
                {"id": "1", "name": "@everyone", "permissions": "104324673"},
                {"id": "2", "name": "Mod", "position": 1},
            ],
        }
    )
    assert guild.default_role is not None and guild.default_role.name == "@everyone"
    assert guild.get_role(2).name == "Mod"


def test_interaction_slash_command():
    interaction = Interaction.from_dict(
        {
            "id": "909235039080960081",
            "application_id": "765664194770239531",
            "type": 2,
            "token": "tok",
            "guild_id": "668872612134256641",
            "channel_id": "668872612134256647",
            "member": {
                "user": USER,
                "roles": [],
                "permissions": "1099511627775",
                "joined_at": "2020-01-20T17:40:57.787000+00:00",
            },
            "data": {
                "id": "1",
                "name": "ban",
                "type": 1,
                "options": [
                    {"name": "user", "type": 6, "value": "80351110224678912"},
                    {"name": "reason", "type": 3, "value": "spam"},
                ],
                "resolved": {"users": {"80351110224678912": USER}},
            },
        }
    )
    assert interaction.type is InteractionType.APPLICATION_COMMAND
    assert interaction.author is not None and interaction.author.username == "nelly"
    assert interaction.member.permissions == 1099511627775
    assert interaction.data.get_option("reason") == "spam"
    assert interaction.data.get_option("missing", "default") == "default"
    resolved_user = interaction.data.resolved.users[80351110224678912]
    assert isinstance(resolved_user, User)


def test_reaction_add_event():
    event = MessageReactionAdd.from_dict(
        {
            "user_id": "1",
            "channel_id": "2",
            "message_id": "3",
            "guild_id": "4",
            "emoji": {"id": None, "name": "1️⃣"},
            "burst": False,
            "type": 0,
        }
    )
    assert event.emoji.name == "1️⃣"
    assert event.user_id == 1


# --------------------------------------------------------------------------- #
#   Embed builder
# --------------------------------------------------------------------------- #


def test_embed_builder_chains_and_serialises():
    embed = (
        Embed(title="t", description="d", colour=0x00FF00)
        .set_author("me", icon_url="https://x/y.png")
        .set_footer("foot")
        .add_field("f", "v", inline=True)
    )
    data = embed.to_dict()
    assert data == {
        "title": "t",
        "description": "d",
        "color": 0x00FF00,
        "author": {"name": "me", "icon_url": "https://x/y.png"},
        "footer": {"text": "foot"},
        "fields": [{"name": "f", "value": "v", "inline": True}],
    }


def test_embed_colour_alias():
    embed = Embed(color=1)
    assert embed.colour == 1
    embed.colour = 2
    assert embed.color == 2
    assert Embed(colour=3).color == 3


def test_embed_from_dict():
    embed = Embed.from_dict(
        {"title": "x", "color": 5, "fields": [{"name": "a", "value": "b"}]}
    )
    assert embed.colour == 5
    assert embed.fields[0].value == "b"
