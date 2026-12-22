from typing import TYPE_CHECKING, Any, Dict, List, Optional

from discord_limits.objects import ApplicationCommand, GuildApplicationCommandPermissions

if TYPE_CHECKING:
    from discord_limits import DiscordClient


class ApplicationPaths:
    """Endpoints for application (slash, user and message) commands and their permissions.
    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    # Application commands (global)

    async def get_global_application_commands(
        self, application_id: int, with_localisations: bool = False
    ) -> List[ApplicationCommand]:
        """Fetch all of the global commands for an application.

        Parameters
        ----------
        application_id : int
            The application ID.
        with_localisations : bool, optional
            Whether to include full localisations dictionaries, by default False

        Returns
        -------
        List[ApplicationCommand]
            The application's global commands.
        """
        path = f"/applications/{application_id}/commands"
        params: Dict[str, Any] = {}
        if with_localisations:
            params["with_localizations"] = with_localisations
        return await self._client._request(
            "GET", path, params=params, model=ApplicationCommand, many=True
        )

    async def create_global_application_command(
        self, application_id: int, payload: Dict[str, Any]
    ) -> ApplicationCommand:
        """Create a global command.

        Parameters
        ----------
        application_id : int
            The application ID.
        payload : Dict[str, Any]
            The command as JSON: ``name`` is required; see Discord's
            application command docs for the other fields. If a command with
            the same name already exists it is overwritten.
            ``dm_permission`` is deprecated (use ``contexts``) and
            ``default_permission`` is deprecated (use
            ``default_member_permissions``).

        Returns
        -------
        ApplicationCommand
            The new command, or the existing one it overwrote if a command
            with that name already existed.
        """
        path = f"/applications/{application_id}/commands"
        return await self._client._request(
            "POST", path, json=payload, model=ApplicationCommand
        )

    async def get_global_application_command(
        self, application_id: int, command_id: int
    ) -> ApplicationCommand:
        """Get a global command.

        Parameters
        ----------
        application_id : int
            The application ID.
        command_id : int
            The command ID.

        Returns
        -------
        ApplicationCommand
            The command.
        """
        path = f"/applications/{application_id}/commands/{command_id}"
        return await self._client._request("GET", path, model=ApplicationCommand)

    async def edit_global_application_command(
        self, application_id: int, command_id: int, payload: Dict[str, Any]
    ) -> ApplicationCommand:
        """Edit a global command.

        Parameters
        ----------
        application_id : int
            The application ID.
        command_id : int
            The command ID.
        payload : Dict[str, Any]
            The fields to change. Keys Discord doesn't accept here are dropped.
            ``dm_permission`` is deprecated (use ``contexts``) and
            ``default_permission`` is deprecated (use
            ``default_member_permissions``).

        Returns
        -------
        ApplicationCommand
            The updated command.
        """
        path = f"/applications/{application_id}/commands/{command_id}"
        valid_keys = (
            "name",
            "name_localizations",
            "description",
            "description_localizations",
            "options",
            "default_member_permissions",
            "dm_permission",
            "default_permission",
            "nsfw",
            "contexts",
            "integration_types",
        )
        payload = {k: v for k, v in payload.items() if k in valid_keys}
        return await self._client._request(
            "PATCH", path, json=payload, model=ApplicationCommand
        )

    async def delete_global_application_command(
        self, application_id: int, command_id: int
    ) -> None:
        """Delete a global command.

        Parameters
        ----------
        application_id : int
            The application ID.
        command_id : int
            The command ID.
        """
        path = f"/applications/{application_id}/commands/{command_id}"
        await self._client._request("DELETE", path)

    async def bulk_overwrite_global_application_commands(
        self, application_id: int, payload: List[Dict[str, Any]]
    ) -> List[ApplicationCommand]:
        """Replace all of an application's global commands at once.

        Parameters
        ----------
        application_id : int
            The application ID.
        payload : List[Dict[str, Any]]
            Every command the application should have, as JSON. Commands not
            in the list are deleted, and new ones count towards the daily
            command creation limit.

        Returns
        -------
        List[ApplicationCommand]
            The application's global commands after the overwrite.
        """
        path = f"/applications/{application_id}/commands"
        return await self._client._request(
            "PUT", path, json=payload, model=ApplicationCommand, many=True
        )

    # Application commands (guild)

    async def get_guild_application_commands(
        self, application_id: int, guild_id: int, with_localisations: bool = False
    ) -> List[ApplicationCommand]:
        """Fetch all of the guild commands for an application.

        Parameters
        ----------
        application_id : int
            The application ID.
        guild_id : int
            The guild ID.
        with_localisations : bool, optional
            Whether to include full localisations dictionaries, by default False

        Returns
        -------
        List[ApplicationCommand]
            The application's commands in that guild.
        """
        path = f"/applications/{application_id}/guilds/{guild_id}/commands"
        params: Dict[str, Any] = {}
        if with_localisations:
            params["with_localizations"] = with_localisations
        return await self._client._request(
            "GET", path, params=params, model=ApplicationCommand, many=True
        )

    async def create_guild_application_command(
        self, application_id: int, guild_id: int, payload: Dict[str, Any]
    ) -> ApplicationCommand:
        """Create a guild command.

        Parameters
        ----------
        application_id : int
            The application ID.
        guild_id : int
            The guild ID.
        payload : Dict[str, Any]
            The command as JSON: ``name`` is required; see Discord's
            application command docs for the other fields. If a command with
            the same name already exists it is overwritten.
            ``dm_permission`` is deprecated (use ``contexts``) and
            ``default_permission`` is deprecated (use
            ``default_member_permissions``).

        Returns
        -------
        ApplicationCommand
            The new command, or the existing one it overwrote if a command
            with that name already existed.
        """
        path = f"/applications/{application_id}/guilds/{guild_id}/commands"
        return await self._client._request(
            "POST", path, json=payload, model=ApplicationCommand
        )

    async def get_guild_application_command(
        self, application_id: int, guild_id: int, command_id: int
    ) -> ApplicationCommand:
        """Get a guild command.

        Parameters
        ----------
        application_id : int
            The application ID.
        guild_id : int
            The guild ID.
        command_id : int
            The command ID.

        Returns
        -------
        ApplicationCommand
            The command.
        """
        path = f"/applications/{application_id}/guilds/{guild_id}/commands/{command_id}"
        return await self._client._request("GET", path, model=ApplicationCommand)

    async def edit_guild_application_command(
        self, application_id: int, guild_id: int, command_id: int, payload: Dict[str, Any]
    ) -> ApplicationCommand:
        """Edit a guild command.

        Parameters
        ----------
        application_id : int
            The application ID.
        guild_id : int
            The guild ID.
        command_id : int
            The command ID.
        payload : Dict[str, Any]
            The fields to change. Keys Discord doesn't accept here are dropped.
            ``dm_permission`` is deprecated (use ``contexts``) and
            ``default_permission`` is deprecated (use
            ``default_member_permissions``).

        Returns
        -------
        ApplicationCommand
            The updated command.
        """
        path = f"/applications/{application_id}/guilds/{guild_id}/commands/{command_id}"
        valid_keys = (
            "name",
            "name_localizations",
            "description",
            "description_localizations",
            "options",
            "default_member_permissions",
            "dm_permission",
            "default_permission",
            "nsfw",
            "contexts",
            "integration_types",
        )
        payload = {k: v for k, v in payload.items() if k in valid_keys}
        return await self._client._request(
            "PATCH", path, json=payload, model=ApplicationCommand
        )

    async def delete_guild_application_command(
        self, application_id: int, guild_id: int, command_id: int
    ) -> None:
        """Delete a guild command.

        Parameters
        ----------
        application_id : int
            The application ID.
        guild_id : int
            The guild ID.
        command_id : int
            The command ID.
        """
        path = f"/applications/{application_id}/guilds/{guild_id}/commands/{command_id}"
        await self._client._request("DELETE", path)

    async def bulk_overwrite_guild_application_commands(
        self, application_id: int, guild_id: int, payload: List[Dict[str, Any]]
    ) -> List[ApplicationCommand]:
        """Replace all of an application's commands in a guild at once.

        Parameters
        ----------
        application_id : int
            The application ID.
        guild_id : int
            The guild ID.
        payload : List[Dict[str, Any]]
            Every command the application should have in this guild, as JSON.
            Commands not in the list are deleted.

        Returns
        -------
        List[ApplicationCommand]
            The application's commands in that guild after the overwrite.
        """
        path = f"/applications/{application_id}/guilds/{guild_id}/commands"
        return await self._client._request(
            "PUT", path, json=payload, model=ApplicationCommand, many=True
        )

    async def get_guild_application_command_permissions(
        self, application_id: int, guild_id: int
    ) -> List[GuildApplicationCommandPermissions]:
        """Fetch all of the guild application command permissions for an application.

        Parameters
        ----------
        application_id : int
            The application ID.
        guild_id : int
            The guild ID.

        Returns
        -------
        List[GuildApplicationCommandPermissions]
            The permissions of every command in the guild that has any set.
        """
        path = f"/applications/{application_id}/guilds/{guild_id}/commands/permissions"
        return await self._client._request(
            "GET", path, model=GuildApplicationCommandPermissions, many=True
        )

    async def get_application_command_permissions(
        self, application_id: int, guild_id: int, command_id: int
    ) -> GuildApplicationCommandPermissions:
        """Get permissions for a specific command for your application in a guild.

        Parameters
        ----------
        application_id : int
            The application ID.
        guild_id : int
            The guild ID.
        command_id : int
            The command ID.

        Returns
        -------
        GuildApplicationCommandPermissions
            The command's permissions in that guild.
        """
        path = f"/applications/{application_id}/guilds/{guild_id}/commands/{command_id}/permissions"
        return await self._client._request(
            "GET", path, model=GuildApplicationCommandPermissions
        )

    async def edit_application_command_permissions(
        self,
        application_id: int,
        guild_id: int,
        command_id: int,
        payload: Dict[str, Any],
        *,
        bearer_token: Optional[str] = None,
    ) -> GuildApplicationCommandPermissions:
        """Overwrite a command's permissions in a guild.

        Discord only accepts this with an OAuth2 bearer token that has the
        ``applications.commands.permissions.update`` scope, issued to a user
        who can manage the guild and its roles and can run the command. A bot
        token is refused, so pass ``bearer_token``.

        Parameters
        ----------
        application_id : int
            The application ID.
        guild_id : int
            The guild ID.
        command_id : int
            The command ID.
        payload : Dict[str, Any]
            ``{"permissions": [...]}``: up to 100 permission overwrites. They
            replace all the command's existing overwrites in the guild.
        bearer_token : str, optional
            The OAuth2 access token to send. None sends the bot token, which
            Discord will refuse, by default None

        Returns
        -------
        GuildApplicationCommandPermissions
            The command's permissions after the change.
        """
        path = f"/applications/{application_id}/guilds/{guild_id}/commands/{command_id}/permissions"
        if bearer_token is None:
            return await self._client._request(
                "PUT", path, json=payload, model=GuildApplicationCommandPermissions
            )
        return await self._client._request(
            "PUT",
            path,
            json=payload,
            headers={"Authorization": f"Bearer {bearer_token}"},
            auth=False,  # the bearer token replaces the bot token
            model=GuildApplicationCommandPermissions,
        )
