from typing import TYPE_CHECKING, List

from discord_limits.objects import (
    Application,
    AuthorizationInformation,
    GatewayBot,
    VoiceRegion,
)

if TYPE_CHECKING:
    from discord_limits.client import DiscordClient

from .applicationPaths import ApplicationPaths
from .auditPaths import AuditPaths
from .autoModerationPaths import AutoModerationPaths
from .channelPaths import ChannelPaths
from .emojiPaths import EmojiPaths
from .guildPaths import GuildPaths
from .interationsPaths import InteractionsPaths
from .invitePaths import InvitePaths
from .stagePaths import StagePaths
from .stickerPaths import StickerPaths
from .userPaths import UserPaths
from .webhookPaths import WebhookPaths


class Paths:
    """Every REST endpoint group, plus the few endpoints that belong to none.

    :class:`~discord_limits.DiscordClient` inherits from this class, so each
    group is reachable as an attribute of the client (``client.guild``,
    ``client.webhook`` ...). The methods defined directly here cover voice
    regions, the gateway and OAuth2 information.

    Parameters
    ----------
    client : DiscordClient
        The client to use for the paths.

    Attributes
    ----------
    application : ApplicationPaths
        The application paths.
    audit_logs : AuditPaths
        The audit log paths.
    auto_moderation : AutoModerationPaths
        The auto moderation paths.
    channel : ChannelPaths
        The channel paths.
    emoji : EmojiPaths
        The emoji paths.
    guild : GuildPaths
        The guild paths.
    interactions : InteractionsPaths
        The interactions paths.
    invite : InvitePaths
        The invite paths.
    stage : StagePaths
        The stage paths.
    sticker : StickerPaths
        The sticker paths.
    user : UserPaths
        The users paths.
    webhook : WebhookPaths
        The webhook paths.
    """

    def __init__(self, client: "DiscordClient"):
        self._client = client
        self.application: ApplicationPaths = ApplicationPaths(
            self._client
        )  #: ApplicationPaths: The application paths.
        self.audit_logs: AuditPaths = AuditPaths(
            self._client
        )  #: AuditPaths: The audit log paths.
        self.auto_moderation: AutoModerationPaths = AutoModerationPaths(
            self._client
        )  #: AutoModerationPaths: The auto moderation paths
        self.channel: ChannelPaths = ChannelPaths(
            self._client
        )  #: ChannelPaths: The channel paths.
        self.emoji: EmojiPaths = EmojiPaths(
            self._client
        )  #: EmojiPaths: The emoji paths.
        self.guild: GuildPaths = GuildPaths(
            self._client
        )  #: GuildPaths: The guild paths.
        self.interactions: InteractionsPaths = InteractionsPaths(
            self._client
        )  #: InteractionsPaths: The interactions paths
        self.invite: InvitePaths = InvitePaths(
            self._client
        )  #: InvitePaths: The invite paths.
        self.stage: StagePaths = StagePaths(
            self._client
        )  #: StagePaths: The stage paths.
        self.sticker: StickerPaths = StickerPaths(
            self._client
        )  #: StickerPaths: The sticker paths.
        self.user: UserPaths = UserPaths(self._client)  #: UserPaths: The users paths.
        self.webhook: WebhookPaths = WebhookPaths(
            self._client
        )  #: WebhookPaths: The webhook paths.

    async def list_voice_regions(self) -> List[VoiceRegion]:
        """Get the voice regions that can be used as a channel's ``rtc_region``.

        Returns
        -------
        List[VoiceRegion]
            Every voice region available to the current user.
        """
        path = "/voice/regions"
        return await self._client._request("GET", path, model=VoiceRegion, many=True)

    async def get_gateway(self) -> str:
        """Get the WSS URL to open a Gateway connection with.

        Discord asks apps to cache this URL and only call the endpoint again
        when they can no longer connect with the cached value.

        Returns
        -------
        str
            The Gateway WSS URL, e.g. ``"wss://gateway.discord.gg"``.
        """
        path = "/gateway"
        # No authentication is needed. Discord answers {"url": "..."}, so the
        # only useful field is unwrapped here.
        data = await self._client._request("GET", path, auth=False)
        return data["url"]

    async def get_bot_gateway(self) -> GatewayBot:
        """Get the Gateway URL plus sharding information for a bot.

        The values change as the bot joins or leaves guilds, so don't cache
        the result for long.

        Returns
        -------
        GatewayBot
            The Gateway URL, the recommended shard count and the current
            session start limits.
        """
        path = "/gateway/bot"
        return await self._client._request("GET", path, model=GatewayBot)

    async def application_info(self) -> Application:
        """Get the application that owns the bot.

        Returns
        -------
        Application
            The bot's application.
        """
        path = "/oauth2/applications/@me"
        return await self._client._request("GET", path, model=Application)

    async def authorisation_info(self, bearer_token: str) -> AuthorizationInformation:
        """Get information about an OAuth2 authorisation.

        Parameters
        ----------
        bearer_token : str
            The OAuth2 access token to look up.

        Returns
        -------
        AuthorizationInformation
            The (partial) application, the authorised scopes, when the token
            expires, and the user if the ``identify`` scope was granted.
        """
        path = "/oauth2/@me"
        return await self._client._request(
            "GET",
            path,
            headers={"Authorization": f"Bearer {bearer_token}"},
            auth=False,  # the bearer token replaces the bot token
            model=AuthorizationInformation,
        )
