from typing import TYPE_CHECKING, Any, Dict, Optional

from discord_limits.objects import Invite

if TYPE_CHECKING:
    from discord_limits import DiscordClient


class InvitePaths:
    """Endpoints for looking up and deleting invites.

    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    async def get_invite(
        self,
        invite_id: str,
        *,
        with_counts: bool = True,
        with_expiration: bool = True,
        guild_scheduled_event_id: Optional[int] = None,
    ) -> Invite:
        """Get an invite.

        Parameters
        ----------
        invite_id : str
            The code of the invite to get.
        with_counts : bool, optional
            Whether the invite should contain approximate member counts, by default True
        with_expiration : bool, optional
            Deprecated and ignored. Discord no longer documents this query
            parameter and always includes ``expires_at``. Kept so existing
            calls keep working, by default True
        guild_scheduled_event_id : int, optional
            The guild scheduled event to include with the invite, by default None

        Returns
        -------
        Invite
            The invite for the given code.
        """
        path = f"/invites/{invite_id}"
        # with_expiration is deliberately not sent: see the docstring.
        params: Dict[str, Any] = {"with_counts": with_counts}

        if guild_scheduled_event_id is not None:
            params["guild_scheduled_event_id"] = guild_scheduled_event_id

        return await self._client._request("GET", path, params=params, model=Invite)

    async def delete_invite(self, invite_id: str, reason: Optional[str] = None) -> Invite:
        """Delete an invite.

        Needs ``MANAGE_CHANNELS`` on the invite's channel, or ``MANAGE_GUILD``
        to delete any invite in the guild.

        Parameters
        ----------
        invite_id : str
            The code of the invite to delete.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None

        Returns
        -------
        Invite
            The invite that was deleted.
        """
        path = f"/invites/{invite_id}"
        return await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}, model=Invite
        )
