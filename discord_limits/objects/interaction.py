"""The :class:`Interaction` model, for slash commands, buttons and modals."""

from __future__ import annotations

import enum
from dataclasses import field
from typing import Any

from ..flags import Permissions
from .base import Model, Snowflake, model
from .channel import Channel
from .guild import Member, Role
from .message import Attachment, Message
from .user import User

__all__ = [
    "Interaction",
    "InteractionData",
    "InteractionDataOption",
    "InteractionCallbackResponse",
    "InteractionType",
    "ResolvedData",
]


class InteractionType(enum.IntEnum):
    """What triggered an interaction.

    See https://discord.com/developers/docs/interactions/receiving-and-responding#interaction-object-interaction-type
    """

    #: Discord checking an HTTP interactions endpoint is alive.
    PING = 1
    #: A slash command or a right-click (context menu) command.
    APPLICATION_COMMAND = 2
    #: A button press or select menu choice.
    MESSAGE_COMPONENT = 3
    #: The user is typing in a slash command option that has autocomplete.
    APPLICATION_COMMAND_AUTOCOMPLETE = 4
    #: A modal (pop-up form) was submitted.
    MODAL_SUBMIT = 5


@model
class InteractionDataOption(Model):
    """A slash command option the user filled in, or a subcommand.

    Attributes
    ----------
    name : str
        The option's name.
    type : int
        The option's type, such as 3 for a string or 6 for a user.
    value : str or int or float or bool or None
        What the user entered. User, channel and role options hold the ID
        here, with the full object in :attr:`InteractionData.resolved`.
        None for subcommands.
    options : list of InteractionDataOption
        Nested options, for subcommands and subcommand groups.
    focused : bool
        For autocomplete: whether this is the option the user is typing in.
    """

    name: str
    type: int
    value: str | int | float | bool | None = None
    options: list[InteractionDataOption] = field(default_factory=list)
    focused: bool = False


@model
class ResolvedData(Model):
    """Full objects for the users, roles, channels and so on an interaction mentions.

    Each attribute maps an ID to its object, so for a ``user`` option with
    value ``id`` the full user is ``resolved.users[id]``.

    Attributes
    ----------
    users : dict of int to User
        Users referenced by options or targeted by a user command.
    members : dict of int to Member
        Server memberships for those users. These have no ``user`` set.
    roles : dict of int to Role
        Roles referenced by options.
    channels : dict of int to Channel
        Partial channels referenced by options.
    messages : dict of int to Message
        The message targeted by a message command.
    attachments : dict of int to Attachment
        Files uploaded to attachment options.
    """

    users: dict[Snowflake, User] = field(default_factory=dict)
    members: dict[Snowflake, Member] = field(default_factory=dict)
    roles: dict[Snowflake, Role] = field(default_factory=dict)
    channels: dict[Snowflake, Channel] = field(default_factory=dict)
    messages: dict[Snowflake, Message] = field(default_factory=dict)
    attachments: dict[Snowflake, Attachment] = field(default_factory=dict)


@model
class InteractionData(Model):
    """The ``data`` of an interaction.

    Discord sends a different shape for commands, components and modals.
    This one class covers all three, so only the fields for that kind of
    interaction are set.

    Attributes
    ----------
    id : int or None
        Commands: the command's ID.
    name : str or None
        Commands: the command's name.
    type : int or None
        Commands: 1 for a slash command, 2 for a user command, 3 for a
        message command.
    resolved : ResolvedData or None
        Commands and select menus: full objects for anything referenced.
    options : list of InteractionDataOption
        Commands: the options the user filled in.
    guild_id : int or None
        Commands: the server the command is registered in, for server
        commands.
    target_id : int or None
        User and message commands: the user or message right-clicked.
    custom_id : str or None
        Components and modals: the ``custom_id`` you gave the component.
    component_type : int or None
        Components: the kind of component, such as 2 for a button.
    values : list of str
        Select menus: the values chosen.
    components : list of dict
        Modals: the submitted fields.
    """

    id: Snowflake | None = None
    name: str | None = None
    type: int | None = None
    resolved: ResolvedData | None = None
    options: list[InteractionDataOption] = field(default_factory=list)
    guild_id: Snowflake | None = None
    target_id: Snowflake | None = None
    custom_id: str | None = None
    component_type: int | None = None
    values: list[str] = field(default_factory=list)
    components: list[dict[str, Any]] = field(default_factory=list)

    def get_option(self, name: str, default: Any = None) -> Any:
        """Get the value of a top-level command option.

        Parameters
        ----------
        name : str
            The option's name.
        default : Any, optional
            What to return if the user didn't fill the option in. By default
            None.

        Returns
        -------
        Any
            The option's value, or ``default``. For user, channel and role
            options this is the ID; look it up in :attr:`resolved` for the
            full object.

        Examples
        --------
        >>> reason = interaction.data.get_option("reason", "No reason given")
        """
        for option in self.options:
            if option.name == name:
                return option.value
        return default


@model
class Interaction(Model):
    """A slash command, button press, select menu choice, modal submit, etc.

    See https://discord.com/developers/docs/interactions/receiving-and-responding#interaction-object

    Attributes
    ----------
    id : int
        The interaction's ID. Needed to respond.
    application_id : int
        The application (bot) the interaction is for.
    type : InteractionType or int
        What triggered the interaction.
    token : str
        Needed to respond. Valid for 15 minutes.
    data : InteractionData or None
        Details of the command, component or modal. None for pings.
    guild : dict or None
        A partial server object, if used in a server.
    guild_id : int or None
        The server it was used in.
    channel : Channel or None
        A partial channel object for where it was used.
    channel_id : int or None
        The channel it was used in.
    member : Member or None
        Who used it, when used in a server. Includes their
        :attr:`~Member.permissions` in the channel.
    user : User or None
        Who used it, when used in a DM. See :attr:`author` for either case.
    version : int
        Always 1.
    message : Message or None
        For components: the message the component is on.
    app_permissions : Permissions or None
        The bot's permissions in the channel.
    locale : str or None
        The user's language. Not sent for pings.
    guild_locale : str or None
        The server's preferred language.
    entitlements : list of dict
        The user's and server's premium subscriptions to the app.
    authorizing_integration_owners : dict
        Which installations (server or user) allowed this interaction.
    context : int or None
        Where it was used: 0 a server, 1 a DM with the bot, 2 another DM or
        group DM.
    attachment_size_limit : int or None
        The largest file, in bytes, the response can include.
    """

    id: Snowflake
    application_id: Snowflake
    type: InteractionType | int
    token: str
    data: InteractionData | None = None
    guild: dict[str, Any] | None = None
    guild_id: Snowflake | None = None
    channel: Channel | None = None
    channel_id: Snowflake | None = None
    member: Member | None = None
    user: User | None = None
    version: int = 1
    message: Message | None = None
    app_permissions: Permissions | None = None
    locale: str | None = None
    guild_locale: str | None = None
    entitlements: list[dict[str, Any]] = field(default_factory=list)
    authorizing_integration_owners: dict[str, Any] = field(default_factory=dict)
    context: int | None = None
    attachment_size_limit: int | None = None

    @property
    def author(self) -> User | None:
        """Whoever triggered the interaction, in a server or a DM.

        Returns
        -------
        User or None
            ``member.user`` in a server, ``user`` in a DM. None only for
            pings.
        """
        if self.member is not None and self.member.user is not None:
            return self.member.user
        return self.user


@model
class InteractionCallbackResponse(Model):
    """What Discord sends back for an interaction response sent with
    ``with_response=True``.

    See https://discord.com/developers/docs/interactions/receiving-and-responding#interaction-callback-interaction-callback-response-object

    Attributes
    ----------
    interaction : dict
        The interaction this was a response to: ``id``, ``type`` and, for
        message responses, ``response_message_id`` and whether it was
        ephemeral.
    resource : dict or None
        What the response created. For a message response, ``resource``
        holds the ``message``; see :attr:`message`.
    """

    interaction: dict[str, Any] = field(default_factory=dict)
    resource: dict[str, Any] | None = None

    @property
    def message(self) -> Message | None:
        """The message the response created or updated, if any.

        Returns
        -------
        Message or None
            Set for ``CHANNEL_MESSAGE_WITH_SOURCE`` and ``UPDATE_MESSAGE``
            responses.
        """
        data = (self.resource or {}).get("message")
        return Message.from_dict(data) if data else None
