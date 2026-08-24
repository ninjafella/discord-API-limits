from dataclasses import dataclass
from typing import Optional, List
from datetime import datetime
from .user import User


@dataclass
class Member:
    roles: List[str]
    user: dict  # Raw user data
    joined_at: str
    deaf: bool = False
    mute: bool = False
    pending: bool = False
    nick: Optional[str] = None
    premium_since: Optional[str] = None

    @classmethod
    async def from_response(cls, data: dict) -> "Member":
        return cls(
            roles=data.get("roles", []),
            user=data.get("user", {}),
            joined_at=data.get("joined_at", ""),
            deaf=data.get("deaf", False),
            mute=data.get("mute", False),
            pending=data.get("pending", False),
            nick=data.get("nick"),
            premium_since=data.get("premium_since"),
        )


@dataclass
class MemberUser:
    roles: List[str]
    user: User
    joined_at: str
    deaf: bool = False
    mute: bool = False
    pending: bool = False
    nick: Optional[str] = None
    premium_since: Optional[str] = None

    @classmethod
    async def from_response(cls, data: dict) -> "MemberUser":
        return cls(
            roles=data.get("roles", []),
            user=await User.from_response(data.get("user", {})),
            joined_at=data.get("joined_at", ""),
            deaf=data.get("deaf", False),
            mute=data.get("mute", False),
            pending=data.get("pending", False),
            nick=data.get("nick"),
            premium_since=data.get("premium_since"),
        )
