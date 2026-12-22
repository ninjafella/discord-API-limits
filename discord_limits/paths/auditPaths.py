from typing import TYPE_CHECKING, Any, Dict, Optional

from discord_limits.errors import InvalidParams
from discord_limits.objects import AuditLog

if TYPE_CHECKING:
    from discord_limits import DiscordClient


class AuditPaths:
    """Endpoints for reading a guild's audit log.

    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    async def get_audit_logs(
        self,
        guild_id: int,
        limit: int = 50,
        before: Optional[int] = None,
        after: Optional[int] = None,
        user_id: Optional[int] = None,
        action_type: Optional[int] = None,
    ) -> AuditLog:
        """Get the audit log for a guild. Needs the ``VIEW_AUDIT_LOG`` permission.

        Parameters
        ----------
        guild_id : int
            The ID of the guild.
        limit : int, optional
            The maximum number of entries to return (1-100), by default 50
        before : int, optional
            Only return entries with an ID lower than this entry ID, newest
            first, by default None
        after : int, optional
            Only return entries with an ID higher than this entry ID, oldest
            first, by default None
        user_id : int, optional
            Only return entries made by this user, by default None
        action_type : int, optional
            Only return entries of this audit log event type, by default None

        Returns
        -------
        AuditLog
            The matching entries together with the users, webhooks,
            integrations and other objects they refer to.

        Raises
        ------
        InvalidParams
            The limit is not between 1 and 100.
        """
        # Discord rejects anything outside 1-100; fail early with a clear error.
        if 1 > limit or limit > 100:
            raise InvalidParams("limit must be between 1 and 100")

        path = f"/guilds/{guild_id}/audit-logs"

        params: Dict[str, Any] = {"limit": limit}
        if before is not None:
            params["before"] = before
        if after is not None:
            params["after"] = after
        if user_id is not None:
            params["user_id"] = user_id
        if action_type is not None:
            params["action_type"] = action_type

        return await self._client._request("GET", path, params=params, model=AuditLog)
