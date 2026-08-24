from dataclasses import dataclass
from typing import Optional


@dataclass
class ThreadMetadata:
    archived: bool
    archive_timestamp: str
    auto_archive_duration: int
    locked: bool = False
    create_timestamp: Optional[str] = None

    @classmethod
    async def from_response(cls, data: dict) -> "ThreadMetadata":
        return cls(
            archived=data.get("archived", False),
            archive_timestamp=data.get("archive_timestamp", ""),
            auto_archive_duration=data.get("auto_archive_duration", 0),
            locked=data.get("locked", False),
            create_timestamp=data.get("create_timestamp"),
        )


@dataclass
class Thread:
    id: str
    guild_id: str
    parent_id: str
    owner_id: str
    name: str
    thread_metadata: ThreadMetadata
    type: int = 0
    last_message_id: Optional[str] = None
    message_count: int = 0
    member_count: int = 0
    rate_limit_per_user: int = 0
    flags: Optional[int] = None

    @classmethod
    async def from_response(cls, data: dict) -> "Thread":
        return cls(
            id=data.get("id", ""),
            guild_id=data.get("guild_id", ""),
            parent_id=data.get("parent_id", ""),
            owner_id=data.get("owner_id", ""),
            name=data.get("name", ""),
            thread_metadata=await ThreadMetadata.from_response(
                data.get("thread_metadata", {})
            ),
            type=data.get("type", 0),
            last_message_id=data.get("last_message_id"),
            message_count=data.get("message_count", 0),
            member_count=data.get("member_count", 0),
            rate_limit_per_user=data.get("rate_limit_per_user", 0),
            flags=data.get("flags"),
        )
