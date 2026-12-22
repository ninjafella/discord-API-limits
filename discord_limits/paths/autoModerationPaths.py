from typing import TYPE_CHECKING, Any, List, Optional

from discord_limits.objects import AutoModerationRule

if TYPE_CHECKING:
    from discord_limits import DiscordClient


class AutoModerationPaths:
    """Endpoints for a guild's AutoMod rules. All need the ``MANAGE_GUILD`` permission.

    Parameters
    ----------
    client : discord_limits.DiscordClient
        The DiscordClient instance to use.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client

    async def list_auto_moderation_rules(self, guild_id: int) -> List[AutoModerationRule]:
        """Get every rule currently configured for a guild.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get rules from.

        Returns
        -------
        List[AutoModerationRule]
            The guild's rules.
        """
        path = f"/guilds/{guild_id}/auto-moderation/rules"
        return await self._client._request(
            "GET", path, model=AutoModerationRule, many=True
        )

    async def get_auto_moderation_rule(
        self, guild_id: int, rule_id: int
    ) -> AutoModerationRule:
        """Get a single rule.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to get the rule from.
        rule_id : int
            The ID of the rule to get.

        Returns
        -------
        AutoModerationRule
            The rule.
        """
        path = f"/guilds/{guild_id}/auto-moderation/rules/{rule_id}"
        return await self._client._request("GET", path, model=AutoModerationRule)

    async def create_auto_moderation_rule(
        self, guild_id: int, reason: Optional[str] = None, **options: Any
    ) -> AutoModerationRule:
        """Create a new rule.

        Parameters
        ----------
        guild_id : int
            The ID of the guild to create the rule in.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        options : Any
            The JSON body. ``name``, ``event_type``, ``trigger_type`` and
            ``actions`` are required; ``trigger_metadata``, ``enabled``
            (defaults to False), ``exempt_roles`` and ``exempt_channels`` are
            optional. Other keys are dropped.

        Returns
        -------
        AutoModerationRule
            The rule that was created.
        """
        path = f"/guilds/{guild_id}/auto-moderation/rules"
        valid_keys = (
            "name",
            "event_type",
            "trigger_type",
            "trigger_metadata",
            "actions",
            "enabled",
            "exempt_roles",
            "exempt_channels",
        )
        payload = {k: v for k, v in options.items() if k in valid_keys}
        return await self._client._request(
            "POST",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=AutoModerationRule,
        )

    async def modify_auto_moderation_rule(
        self, guild_id: int, rule_id: int, reason: Optional[str] = None, **options: Any
    ) -> AutoModerationRule:
        """Modify an existing rule.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the rule is in.
        rule_id : int
            The ID of the rule to modify.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        options : Any
            The fields to change: ``name``, ``event_type``,
            ``trigger_metadata``, ``actions``, ``enabled``, ``exempt_roles``
            and ``exempt_channels``. A rule's ``trigger_type`` can't be
            changed after it is created, so it isn't accepted here. Other
            keys are dropped.

        Returns
        -------
        AutoModerationRule
            The updated rule.
        """
        path = f"/guilds/{guild_id}/auto-moderation/rules/{rule_id}"
        valid_keys = (
            "name",
            "event_type",
            "trigger_metadata",
            "actions",
            "enabled",
            "exempt_roles",
            "exempt_channels",
        )
        payload = {k: v for k, v in options.items() if k in valid_keys}
        return await self._client._request(
            "PATCH",
            path,
            json=payload,
            headers={"X-Audit-Log-Reason": reason},
            model=AutoModerationRule,
        )

    async def delete_auto_moderation_rule(
        self, guild_id: int, rule_id: int, reason: Optional[str] = None
    ) -> None:
        """Delete a rule.

        Parameters
        ----------
        guild_id : int
            The ID of the guild the rule is in.
        rule_id : int
            The ID of the rule to delete.
        reason : str, optional
            A reason for this action that will be displayed in the audit log, by default None
        """
        path = f"/guilds/{guild_id}/auto-moderation/rules/{rule_id}"
        await self._client._request(
            "DELETE", path, headers={"X-Audit-Log-Reason": reason}
        )
