"""Server scheduled events and stage instances."""

from __future__ import annotations

import datetime
from typing import Any

from .base import Model, Snowflake, model
from .guild import Member
from .user import User

__all__ = ["ScheduledEvent", "ScheduledEventUser", "StageInstance"]


@model
class ScheduledEvent(Model):
    """An event scheduled in a server.

    See https://discord.com/developers/docs/resources/guild-scheduled-event#guild-scheduled-event-object

    Attributes
    ----------
    id : int
        The event's ID.
    guild_id : int
        The server the event belongs to.
    channel_id : int or None
        The stage or voice channel it happens in. None for external events.
    creator_id : int or None
        Who created the event. None for events made before October 2021.
    name : str
        The event's name.
    description : str or None
        The event's description.
    scheduled_start_time : datetime.datetime
        When the event starts.
    scheduled_end_time : datetime.datetime or None
        When the event ends. Required for external events.
    privacy_level : int
        Always 2 (server only).
    status : int
        1 scheduled, 2 active, 3 completed, 4 cancelled.
    entity_type : int
        1 stage instance, 2 voice channel, 3 external.
    entity_id : int or None
        The ID of the thing hosting the event, such as the stage instance.
    entity_metadata : dict or None
        Extra details. For external events this holds the ``location``.
    creator : User or None
        The user who created the event.
    user_count : int or None
        How many users are interested. Only sent when asked for with
        ``with_user_count``.
    image : str or None
        The cover image hash.
    recurrence_rule : dict or None
        How often the event repeats, if it does.
    """

    id: Snowflake
    guild_id: Snowflake
    channel_id: Snowflake | None = None
    creator_id: Snowflake | None = None
    name: str
    description: str | None = None
    scheduled_start_time: datetime.datetime
    scheduled_end_time: datetime.datetime | None = None
    privacy_level: int = 2
    status: int = 1
    entity_type: int
    entity_id: Snowflake | None = None
    entity_metadata: dict[str, Any] | None = None
    creator: User | None = None
    user_count: int | None = None
    image: str | None = None
    recurrence_rule: dict[str, Any] | None = None


@model
class ScheduledEventUser(Model):
    """A user who is interested in a scheduled event.

    See https://discord.com/developers/docs/resources/guild-scheduled-event#guild-scheduled-event-user-object

    Attributes
    ----------
    guild_scheduled_event_id : int
        The event the user is interested in.
    user : User
        The user.
    member : Member or None
        The user's server membership. Only sent when asked for with
        ``with_member``.
    """

    guild_scheduled_event_id: Snowflake
    user: User
    member: Member | None = None


@model
class StageInstance(Model):
    """A live stage in a stage channel.

    See https://discord.com/developers/docs/resources/stage-instance#stage-instance-object

    Attributes
    ----------
    id : int
        The stage instance's ID.
    guild_id : int
        The server the stage is in.
    channel_id : int
        The stage channel.
    topic : str
        What the stage is about, 1 to 120 characters.
    privacy_level : int
        Always 2 (server only). 1 (public) is deprecated.
    discoverable_disabled : bool
        Deprecated. Whether stage discovery is turned off.
    guild_scheduled_event_id : int or None
        The scheduled event this stage is for, if any.
    """

    id: Snowflake
    guild_id: Snowflake
    channel_id: Snowflake
    topic: str = ""
    privacy_level: int = 2
    discoverable_disabled: bool = False
    guild_scheduled_event_id: Snowflake | None = None
