from dataclasses import dataclass
from typing import Optional
from .emoji import Emoji
from .member import MemberUser


@dataclass
class ReactionAdd:
    user_id: str
    message_id: str
    channel_id: str
    guild_id: str
    member: Optional[MemberUser] = None
    emoji: Optional[Emoji] = None

    @classmethod
    async def from_response(cls, data: dict) -> "ReactionAdd":
        return cls(
            user_id=data.get("user_id", ""),
            message_id=data.get("message_id", ""),
            channel_id=data.get("channel_id", ""),
            guild_id=data.get("guild_id", ""),
            member=(
                await MemberUser.from_response(data.get("member", {}))
                if data.get("member")
                else None
            ),
            emoji=(
                await Emoji.from_response(data.get("emoji", {}))
                if data.get("emoji")
                else None
            ),
        )


@dataclass
class ReactionRemove:
    user_id: str
    message_id: str
    channel_id: str
    guild_id: str
    emoji: Optional[Emoji] = None

    @classmethod
    async def from_response(cls, data: dict) -> "ReactionRemove":
        return cls(
            user_id=data.get("user_id", ""),
            message_id=data.get("message_id", ""),
            channel_id=data.get("channel_id", ""),
            guild_id=data.get("guild_id", ""),
            emoji=(
                await Emoji.from_response(data.get("emoji", {}))
                if data.get("emoji")
                else None
            ),
        )
