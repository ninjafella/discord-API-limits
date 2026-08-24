from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime
from .member import Member
from .user import User


@dataclass
class Message:
    id: str
    channel_id: str
    content: str
    timestamp: str
    mentions: List[Dict[str, Any]] = field(default_factory=list)
    mention_roles: List[str] = field(default_factory=list)
    embeds: List[Dict[str, Any]] = field(default_factory=list)
    components: List[Dict[str, Any]] = field(default_factory=list)
    attachments: List[Dict[str, Any]] = field(default_factory=list)
    type: int = 0
    tts: bool = False
    referenced_message: Optional[Dict[str, Any]] = None
    pinned: bool = False
    mention_everyone: bool = False
    nonce: Optional[str] = None
    member: Optional[Member] = None
    flags: Optional[int] = None
    edited_timestamp: Optional[str] = None
    author: Optional[User] = None
    guild_id: Optional[str] = None
    thread: Optional[Dict[str, Any]] = None

    @classmethod
    async def from_response(cls, data: dict) -> "Message":
        try:
            member = (
                await Member.from_response(data.get("member", {}))
                if data.get("member")
                else None
            )
        except Exception:
            member = None

        try:
            author = (
                await User.from_response(data.get("author", {}))
                if data.get("author")
                else None
            )
        except Exception:
            author = None

        return cls(
            id=data.get("id", ""),
            channel_id=data.get("channel_id", ""),
            content=data.get("content", ""),
            timestamp=data.get("timestamp", ""),
            mentions=data.get("mentions", []),
            mention_roles=data.get("mention_roles", []),
            embeds=data.get("embeds", []),
            components=data.get("components", []),
            attachments=data.get("attachments", []),
            type=data.get("type", 0),
            tts=data.get("tts", False),
            referenced_message=data.get("referenced_message"),
            pinned=data.get("pinned", False),
            mention_everyone=data.get("mention_everyone", False),
            nonce=data.get("nonce"),
            member=member,
            flags=data.get("flags"),
            edited_timestamp=data.get("edited_timestamp"),
            author=author,
            guild_id=data.get("guild_id"),
            thread=data.get("thread"),
        )
