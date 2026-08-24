from dataclasses import dataclass
from typing import Optional, List
from .user import User


@dataclass
class Emoji:
    id: str
    name: str
    roles: List[str]
    user: Optional[User] = None
    require_colons: bool = False
    managed: bool = False
    animated: bool = False
    available: bool = True

    @classmethod
    async def from_response(cls, data: dict) -> "Emoji":
        return cls(
            id=data["id"],
            name=data["name"],
            roles=data.get("roles", []),
            user=await User.from_response(data["user"]) if data.get("user") else None,
            require_colons=data.get("require_colons", False),
            managed=data.get("managed", False),
            animated=data.get("animated", False),
            available=data.get("available", True),
        )
