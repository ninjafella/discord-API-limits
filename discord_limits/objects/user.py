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
        # Users on the new username system have a discriminator of "0"; their
        # default avatar is derived from the user ID rather than the
        # discriminator. Fall back gracefully if the discriminator isn't numeric.
        if self.discriminator in (None, "", "0"):
            index = (int(self.id) >> 22) % 6 if self.id else 0
        else:
            try:
                index = int(self.discriminator) % 5
            except ValueError:
                index = 0
        return f"https://cdn.discordapp.com/embed/avatars/{index}.png"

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
