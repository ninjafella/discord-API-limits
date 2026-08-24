from dataclasses import dataclass
from typing import Optional


@dataclass
class User:
    id: str
    username: str
    discriminator: str
    avatar: Optional[str] = None
    public_flags: Optional[int] = None
    bot: bool = False
    system: bool = False
    mfa_enabled: bool = False
    locale: Optional[str] = None
    verified: Optional[bool] = None
    email: Optional[str] = None
    flags: Optional[int] = None
    premium_type: Optional[int] = None

    @property
    def pfp(self) -> str:
        if self.avatar:
            return f"https://cdn.discordapp.com/avatars/{self.id}/{self.avatar}.png"
        number = int(self.discriminator) % 5
        return f"https://cdn.discordapp.com/embed/avatars/{number}.png"

    @classmethod
    async def from_response(cls, data: dict) -> "User":
        return cls(
            id=data.get("id", ""),
            username=data.get("username", ""),
            discriminator=data.get("discriminator", ""),
            avatar=data.get("avatar"),
            public_flags=data.get("public_flags"),
            bot=data.get("bot", False),
            system=data.get("system", False),
            mfa_enabled=data.get("mfa_enabled", False),
            locale=data.get("locale"),
            verified=data.get("verified"),
            email=data.get("email"),
            flags=data.get("flags"),
            premium_type=data.get("premium_type"),
        )
