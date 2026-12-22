"""The :class:`Webhook` and :class:`FollowedChannel` models."""

from __future__ import annotations

from typing import Any

from .base import Model, Snowflake, model
from .user import User

__all__ = ["FollowedChannel", "Webhook"]


@model
class Webhook(Model):
    """A webhook: a way to post messages to a channel without a bot user.

    See https://discord.com/developers/docs/resources/webhook#webhook-object

    Attributes
    ----------
    id : int
        The webhook's ID.
    type : int
        1 for an incoming webhook, 2 for a channel follower webhook (made by
        following an announcement channel), 3 for an application webhook
        (used for interactions).
    guild_id : int or None
        The server the webhook posts in.
    channel_id : int or None
        The channel the webhook posts in.
    user : User or None
        Who created the webhook. Not sent when fetching with the token.
    name : str or None
        The webhook's default name.
    avatar : str or None
        The webhook's default avatar hash.
    token : str or None
        The secret token. Only sent for incoming webhooks. Anyone with the
        token can post as the webhook, so keep it private.
    application_id : int or None
        The bot or app that created the webhook.
    source_guild : dict or None
        For a follower webhook, the (partial) server being followed.
    source_channel : dict or None
        For a follower webhook, the (partial) channel being followed.
    url : str or None
        The URL used to execute the webhook. Incoming webhooks only.
    """

    id: Snowflake
    type: int = 1
    guild_id: Snowflake | None = None
    channel_id: Snowflake | None = None
    user: User | None = None
    name: str | None = None
    avatar: str | None = None
    token: str | None = None
    application_id: Snowflake | None = None
    source_guild: dict[str, Any] | None = None
    source_channel: dict[str, Any] | None = None
    url: str | None = None


@model
class FollowedChannel(Model):
    """The result of following an announcement channel.

    See https://discord.com/developers/docs/resources/channel#followed-channel-object

    Attributes
    ----------
    channel_id : int
        The announcement channel being followed.
    webhook_id : int
        The webhook created in the target channel to receive crossposts.
    """

    channel_id: Snowflake
    webhook_id: Snowflake
