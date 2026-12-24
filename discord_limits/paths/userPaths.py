from typing import TYPE_CHECKING, Any

from discord_limits.errors import InvalidParams
from discord_limits.objects import Channel, Connection, Guild, Member, User

if TYPE_CHECKING:
    from discord_limits import DiscordClient


class UserPaths:
    """Endpoints for users: the current user, other users, DMs and connections.

    Some of these are only useful with an OAuth2 bearer token for a user
    rather than the bot token; their docstrings say which.

    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    async def _bearer_request(
        self, path: str, bearer_token: str | None, **kwargs: Any
    ) -> Any:
        """Send a GET with the bot token, or with ``bearer_token`` if one is given.

        Parameters
        ----------
        path : str
            The API path.
        bearer_token : str or None
            An OAuth2 access token. None means use the bot token.
        **kwargs : Any
            Passed on to ``DiscordClient._request`` (e.g. ``model``, ``many``).

        Returns
        -------
        Any
            Whatever ``_request`` returns.
        """
        if bearer_token is None:
            return await self._client._request("GET", path, **kwargs)
        return await self._client._request(
            "GET",
            path,
            headers={"Authorization": f"Bearer {bearer_token}"},
            auth=False,  # the bearer token replaces the bot token
            **kwargs,
        )

    async def get_current_user(self) -> User:
        """Get the current user.

        Returns
        -------
        User
            The user the token belongs to. ``email`` is only filled in for an
            OAuth2 token with the ``email`` scope.
        """
        path = "/users/@me"
        return await self._client._request("GET", path, model=User)

    async def get_user(self, user_id: int) -> User:
        """Get a user.

        Parameters
        ----------
        user_id : int
            The ID of the user to get.

        Returns
        -------
        User
            The user.
        """
        path = f"/users/{user_id}"
        return await self._client._request("GET", path, model=User)

    async def edit_current_user(
        self,
        username: str | None = None,
        avatar: str | None = None,
        banner: str | None = None,
    ) -> User:
        """Edit the current user.

        Parameters
        ----------
        username : str, optional
            The new username, by default None
        avatar : str, optional
            The new avatar as image data, by default None
        banner : str, optional
            The new banner as image data, by default None

        Returns
        -------
        User
            The updated user.
        """
        path = "/users/@me"
        payload: dict[str, Any] = {}
        if username is not None:
            payload["username"] = username
        if avatar is not None:
            payload["avatar"] = avatar
        if banner is not None:
            payload["banner"] = banner
        return await self._client._request("PATCH", path, json=payload, model=User)

    async def get_current_user_guilds(
        self,
        limit: int = 200,
        before: int | None = None,
        after: int | None = None,
        with_counts: bool = False,
    ) -> list[Guild]:
        """Get the guilds the current user is in.

        For an OAuth2 token this needs the ``guilds`` scope. With the default
        limit of 200, paging is only needed for bots in more than 200 guilds.

        Parameters
        ----------
        limit : int, optional
            Max number of guilds to return (1-200), by default 200
        before : int, optional
            Get guilds before this guild ID, by default None
        after : int, optional
            Get guilds after this guild ID, by default None
        with_counts : bool, optional
            Include ``approximate_member_count`` and
            ``approximate_presence_count`` on each guild, by default False

        Returns
        -------
        List[Guild]
            Partial guilds: only ``id``, ``name``, ``icon``, ``banner``,
            ``owner``, ``permissions``, ``features`` and (with
            ``with_counts``) the approximate counts are filled in.

        Raises
        ------
        InvalidParams
            If the limit is not between 1 and 200.
        """
        path = "/users/@me/guilds"
        # Discord rejects anything outside 1-200; fail early with a clear error.
        if limit < 1 or limit > 200:
            raise InvalidParams("limit must be between 1 and 200")

        params: dict[str, Any] = {"limit": limit}
        if before is not None:
            params["before"] = before
        if after is not None:
            params["after"] = after
        if with_counts:
            params["with_counts"] = with_counts

        return await self._client._request(
            "GET", path, params=params, model=Guild, many=True
        )

    async def get_current_user_guild_member(
        self, guild_id: int, *, bearer_token: str | None = None
    ) -> Member:
        """Get the current user's member object in a guild.

        Discord documents this for OAuth2 tokens with the
        ``guilds.members.read`` scope; pass ``bearer_token`` to use one.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get the member for.
        bearer_token : str, optional
            An OAuth2 access token with the ``guilds.members.read`` scope.
            None uses the bot token, by default None

        Returns
        -------
        Member
            The current user's member object in that guild.
        """
        path = f"/users/@me/guilds/{guild_id}/member"
        return await self._bearer_request(path, bearer_token, model=Member)

    async def leave_guild(self, guild_id: int) -> None:
        """Leave a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to leave.
        """
        path = f"/users/@me/guilds/{guild_id}"
        await self._client._request("DELETE", path)

    async def create_DM(self, recipient_id: int) -> Channel:  # noqa: N802 (public 2.x name)
        """Open a DM with a user.

        If a DM with that user already exists, Discord returns it instead of
        making a new one. Don't use this to message a whole server: opening
        many DMs quickly can get a bot rate limited or blocked.

        Parameters
        ----------
        recipient_id : int
            The ID of the user to open a DM with.

        Returns
        -------
        Channel
            The DM channel.
        """
        payload = {
            "recipient_id": recipient_id,
        }
        path = "/users/@me/channels"

        return await self._client._request("POST", path, json=payload, model=Channel)

    async def create_group_DM(  # noqa: N802 (public 2.x name)
        self, access_tokens: list[str], nicks: dict[int, str] | None = None
    ) -> Channel:
        """Open a group DM.

        Discord documents this endpoint as meant for the deprecated GameBridge
        SDK. A user can be in at most 10 active group DMs made this way.

        Parameters
        ----------
        access_tokens : List[str]
            Access tokens of users that have granted your app the ``gdm.join`` scope
        nicks : Dict[int, str], optional
            A dictionary of user IDs to their nicknames, by default None

        Returns
        -------
        Channel
            The group DM channel.
        """
        payload: dict[str, Any] = {
            "access_tokens": access_tokens,
        }
        if nicks is not None:
            payload["nicks"] = nicks
        path = "/users/@me/channels"

        return await self._client._request("POST", path, json=payload, model=Channel)

    async def get_connections(
        self, *, bearer_token: str | None = None
    ) -> list[Connection]:
        """Get the current user's connected accounts (Twitch, GitHub, ...).

        This needs an OAuth2 bearer token with the ``connections`` scope; a
        bot token can't read connections. Pass it as ``bearer_token``.

        Parameters
        ----------
        bearer_token : str, optional
            An OAuth2 access token with the ``connections`` scope. None uses
            the bot token, which Discord will refuse, by default None

        Returns
        -------
        List[Connection]
            The user's connections.
        """
        path = "/users/@me/connections"
        return await self._bearer_request(
            path, bearer_token, model=Connection, many=True
        )
