"""Tests for the object models (import surface + default avatar logic)."""

from discord_limits.objects import (
    Embed,
    Emoji,
    Member,
    Message,
    ReactionAdd,
    Thread,
    User,
)


def test_objects_are_importable():
    # Regression: objects/ had no __init__.py and was never packaged.
    assert all(
        cls is not None
        for cls in (Embed, Emoji, Member, Message, ReactionAdd, Thread, User)
    )


def test_pfp_uses_custom_avatar_when_present():
    user = User(id="123", username="a", discriminator="0", avatar="abc")
    assert user.pfp == "https://cdn.discordapp.com/avatars/123/abc.png"


def test_pfp_legacy_discriminator():
    # Legacy users: default avatar index is discriminator % 5.
    user = User(id="80351110224678912", username="a", discriminator="1234")
    assert user.pfp == "https://cdn.discordapp.com/embed/avatars/4.png"


def test_pfp_new_username_system():
    # New system (discriminator "0"): index is (id >> 22) % 6.
    uid = 80351110224678912
    user = User(id=str(uid), username="a", discriminator="0")
    expected = (uid >> 22) % 6
    assert user.pfp == f"https://cdn.discordapp.com/embed/avatars/{expected}.png"


def test_pfp_non_numeric_discriminator_does_not_raise():
    user = User(id="80351110224678912", username="a", discriminator="x")
    # Falls back to index 0 rather than raising ValueError.
    assert user.pfp.endswith("/0.png")


def test_embed_builds_payload():
    embed = Embed(title="t", description="d", colour=0x00FF00)
    embed.set_author(name="me")
    embed.add_field(name="f", value="v", inline=True)
    data = embed.get_dict()
    assert data["title"] == "t"
    assert data["color"] == 0x00FF00
    assert data["author"] == {"name": "me", "icon_url": ""}
    assert data["fields"] == [{"name": "f", "value": "v", "inline": True}]
