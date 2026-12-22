"""Application and application (slash) command models."""

from __future__ import annotations

import datetime
from dataclasses import field
from typing import Any

from ..flags import Permissions
from .base import Model, Snowflake, model
from .user import User

__all__ = [
    "Application",
    "ApplicationCommand",
    "ApplicationCommandOption",
    "ApplicationCommandOptionChoice",
    "ApplicationCommandPermission",
    "AuthorizationInformation",
    "GuildApplicationCommandPermissions",
]


@model
class ApplicationCommandOptionChoice(Model):
    """One of the fixed choices offered for a command option.

    See https://discord.com/developers/docs/interactions/application-commands#application-command-object-application-command-option-choice-structure

    Attributes
    ----------
    name : str
        The name shown to the user, 1 to 100 characters.
    name_localizations : dict of str to str or None
        Translations of ``name``, keyed by locale (``"en-GB"``, ...).
    value : str, int or float
        The value sent back to the bot when this choice is picked.
    """

    name: str
    name_localizations: dict[str, str] | None = None
    value: str | int | float


@model
class ApplicationCommandOption(Model):
    """An option (argument) of an application command.

    Sub-commands and sub-command groups are options too, holding their own
    nested :attr:`options`.

    See https://discord.com/developers/docs/interactions/application-commands#application-command-object-application-command-option-structure

    Attributes
    ----------
    type : int
        The option type: 1 sub-command, 2 sub-command group, 3 string,
        4 integer, 5 boolean, 6 user, 7 channel, 8 role, 9 mentionable,
        10 number, 11 attachment.
    name : str
        The option's name, 1 to 32 characters.
    name_localizations : dict of str to str or None
        Translations of ``name``.
    description : str
        The option's description, 1 to 100 characters.
    description_localizations : dict of str to str or None
        Translations of ``description``.
    required : bool
        Whether the user must fill the option in.
    choices : list of ApplicationCommandOptionChoice
        Fixed choices for string, integer and number options.
    options : list of ApplicationCommandOption
        Nested options of a sub-command or sub-command group.
    channel_types : list of int
        The channel types a channel option accepts. Empty means any.
    min_value, max_value : int, float or None
        The allowed range of an integer or number option.
    min_length, max_length : int or None
        The allowed length of a string option.
    autocomplete : bool
        Whether the bot suggests values as the user types.
    """

    type: int
    name: str
    name_localizations: dict[str, str] | None = None
    description: str = ""
    description_localizations: dict[str, str] | None = None
    required: bool = False
    choices: list[ApplicationCommandOptionChoice] = field(default_factory=list)
    options: list[ApplicationCommandOption] = field(default_factory=list)
    channel_types: list[int] = field(default_factory=list)
    min_value: int | float | None = None
    max_value: int | float | None = None
    min_length: int | None = None
    max_length: int | None = None
    autocomplete: bool = False


@model
class ApplicationCommand(Model):
    """A slash command, user command or message command.

    See https://discord.com/developers/docs/interactions/application-commands#application-command-object

    Attributes
    ----------
    id : int
        The command's ID.
    type : int
        1 for a slash command, 2 for a user context-menu command, 3 for a
        message context-menu command, 4 for an activity entry point.
    application_id : int
        The ID of the application that owns the command.
    guild_id : int or None
        The server the command belongs to. None for a global command.
    name : str
        The command's name, 1 to 32 characters.
    name_localizations : dict of str to str or None
        Translations of ``name``.
    description : str
        The command's description. Empty for user and message commands.
    description_localizations : dict of str to str or None
        Translations of ``description``.
    options : list of ApplicationCommandOption
        The command's options. Slash commands only.
    default_member_permissions : Permissions or None
        The permissions a member needs to use the command by default (see
        :class:`~discord_limits.Permissions`). None means everyone can use it; ``Permissions(0)``
        means only admins.
    dm_permission : bool or None
        Deprecated. Use :attr:`contexts` instead.
    nsfw : bool
        Whether the command is age-restricted.
    integration_types : list of int
        Where the command can be installed: 0 for servers, 1 for users.
    contexts : list of int or None
        Where the command can be used: 0 servers, 1 the bot's DMs,
        2 other DMs and group DMs.
    version : int
        Changes whenever the command is updated.
    handler : int or None
        For entry point commands, who handles the interaction.
    """

    id: Snowflake
    type: int = 1
    application_id: Snowflake
    guild_id: Snowflake | None = None
    name: str
    name_localizations: dict[str, str] | None = None
    description: str = ""
    description_localizations: dict[str, str] | None = None
    options: list[ApplicationCommandOption] = field(default_factory=list)
    default_member_permissions: Permissions | None = None
    dm_permission: bool | None = None
    nsfw: bool = False
    integration_types: list[int] = field(default_factory=list)
    contexts: list[int] | None = None
    version: Snowflake = 0
    handler: int | None = None

    @property
    def mention(self) -> str:
        """A clickable mention of this slash command.

        Returns
        -------
        str
            For example ``"</ping:1234567890>"``. Mentions of a sub-command
            need the sub-command's name added after the command's.
        """
        return f"</{self.name}:{self.id}>"


@model
class ApplicationCommandPermission(Model):
    """Whether a role, user or channel may use a command.

    See https://discord.com/developers/docs/interactions/application-commands#application-command-permissions-object-application-command-permissions-structure

    Attributes
    ----------
    id : int
        The role, user or channel ID. The server ID means ``@everyone``, and
        the server ID minus 1 means every channel.
    type : int
        1 for a role, 2 for a user, 3 for a channel.
    permission : bool
        True to allow, False to deny.
    """

    id: Snowflake
    type: int
    permission: bool


@model
class GuildApplicationCommandPermissions(Model):
    """The permission overrides for a command (or the whole app) in a server.

    See https://discord.com/developers/docs/interactions/application-commands#application-command-permissions-object-guild-application-command-permissions-structure

    Attributes
    ----------
    id : int
        The command's ID, or the application's ID when the overrides apply
        to every command.
    application_id : int
        The application's ID.
    guild_id : int
        The server's ID.
    permissions : list of ApplicationCommandPermission
        Up to 100 overrides.
    """

    id: Snowflake
    application_id: Snowflake
    guild_id: Snowflake
    permissions: list[ApplicationCommandPermission] = field(default_factory=list)


@model
class Application(Model):
    """A Discord application (the thing a bot belongs to).

    See https://discord.com/developers/docs/resources/application#application-object

    Attributes
    ----------
    id : int
        The application's ID.
    name : str
        The application's name.
    icon : str or None
        The icon hash.
    description : str
        The description shown on the app's profile.
    rpc_origins : list of str
        RPC origin URLs, if RPC is enabled.
    bot_public : bool
        Whether anyone can add the bot, rather than only its owner.
    bot_require_code_grant : bool
        Whether adding the bot needs the full OAuth2 code grant flow.
    bot : User or None
        The application's bot user.
    terms_of_service_url, privacy_policy_url : str or None
        Links to the app's terms of service and privacy policy.
    owner : User or None
        The owner, unless a team owns the app.
    verify_key : str
        The key used to verify interactions sent over HTTP.
    team : dict or None
        The team that owns the app, if any.
    guild_id : int or None
        The server linked to the app, for example its support server.
    primary_sku_id : int or None
        The app's main SKU, if it sells anything.
    slug : str or None
        The URL slug of the app's store page.
    cover_image : str or None
        The default rich presence invite cover image hash.
    flags : int
        Application flags, as a bitset. These include whether the bot may
        use the privileged intents.
    approximate_guild_count : int or None
        Roughly how many servers the app is in.
    approximate_user_install_count : int or None
        Roughly how many users have installed the app.
    redirect_uris : list of str
        The app's OAuth2 redirect URIs.
    interactions_endpoint_url : str or None
        Where Discord sends interactions over HTTP, if set.
    role_connections_verification_url : str or None
        The app's role connection verification URL.
    tags : list of str
        Up to 5 tags describing the app.
    install_params : dict or None
        The scopes and permissions used by the in-app authorisation link.
    integration_types_config : dict or None
        Install settings for each installation context.
    custom_install_url : str or None
        The app's custom authorisation link.
    """

    id: Snowflake
    name: str = ""
    icon: str | None = None
    description: str = ""
    rpc_origins: list[str] = field(default_factory=list)
    bot_public: bool = False
    bot_require_code_grant: bool = False
    bot: User | None = None
    terms_of_service_url: str | None = None
    privacy_policy_url: str | None = None
    owner: User | None = None
    verify_key: str = ""
    team: dict[str, Any] | None = None
    guild_id: Snowflake | None = None
    primary_sku_id: Snowflake | None = None
    slug: str | None = None
    cover_image: str | None = None
    flags: int = 0
    approximate_guild_count: int | None = None
    approximate_user_install_count: int | None = None
    redirect_uris: list[str] = field(default_factory=list)
    interactions_endpoint_url: str | None = None
    role_connections_verification_url: str | None = None
    tags: list[str] = field(default_factory=list)
    install_params: dict[str, Any] | None = None
    integration_types_config: dict[str, Any] | None = None
    custom_install_url: str | None = None


@model
class AuthorizationInformation(Model):
    """What an OAuth2 bearer token was granted.

    See https://discord.com/developers/docs/topics/oauth2#get-current-authorization-information

    Attributes
    ----------
    application : Application
        The (partial) application the token was issued to.
    scopes : list of str
        The scopes the user granted.
    expires : datetime.datetime
        When the token expires.
    user : User or None
        The user who authorised, if the ``identify`` scope was granted.
    """

    application: Application
    scopes: list[str] = field(default_factory=list)
    expires: datetime.datetime
    user: User | None = None
