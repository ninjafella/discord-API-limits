from typing import TYPE_CHECKING, Any, Optional

from discord_limits.objects import StageInstance

if TYPE_CHECKING:
    from discord_limits import DiscordClient


class StagePaths:
    """Endpoints for stage instances (the live session in a stage channel).

    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    async def create_stage_instance(
        self, *, reason: Optional[str] = None, **payload: Any
    ) -> StageInstance:
        """Create a stage instance. The caller must be a moderator of the stage channel.

        Parameters
        ----------
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        payload : Any
            The JSON body. Accepted keys: ``channel_id`` (required),
            ``topic`` (required, 1-120 characters), ``privacy_level``
            (2 = GUILD_ONLY; 1 = PUBLIC is deprecated),
            ``send_start_notification`` (needs ``MENTION_EVERYONE``) and
            ``guild_scheduled_event_id``. Other keys are dropped.

        Returns
        -------
        StageInstance
            The stage instance that was created.
        """
        path = "/stage-instances"
        valid_keys = (
            "channel_id",
            "topic",
            "privacy_level",
            "send_start_notification",
            "guild_scheduled_event_id",
        )
        payload = {k: v for k, v in payload.items() if k in valid_keys}

        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=StageInstance,
        )

    async def get_stage_instance(self, channel_id: int) -> StageInstance:
        """Get the stage instance of a stage channel.

        Parameters
        ----------
        channel_id : int
            The ID of the stage channel.

        Returns
        -------
        StageInstance
            The stage channel's current stage instance.
        """
        path = f"/stage-instances/{channel_id}"
        return await self._client._request("GET", path, model=StageInstance)

    async def edit_stage_instance(
        self, channel_id: int, *, reason: Optional[str] = None, **payload: Any
    ) -> StageInstance:
        """Edit a stage instance. The caller must be a moderator of the stage channel.

        Parameters
        ----------
        channel_id : int
            The ID of the stage channel.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        payload : Any
            The JSON body. Accepted keys: ``topic`` (1-120 characters) and
            ``privacy_level``. Other keys are dropped.

        Returns
        -------
        StageInstance
            The updated stage instance.
        """
        path = f"/stage-instances/{channel_id}"
        valid_keys = (
            "topic",
            "privacy_level",
        )
        payload = {k: v for k, v in payload.items() if k in valid_keys}

        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=StageInstance,
        )

    async def delete_stage_instance(
        self, channel_id: int, reason: Optional[str] = None
    ) -> None:
        """Delete a stage instance. The caller must be a moderator of the stage channel.

        Parameters
        ----------
        channel_id : int
            The ID of the stage channel.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/stage-instances/{channel_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )
