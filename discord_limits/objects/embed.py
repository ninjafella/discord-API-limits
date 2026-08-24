from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


@dataclass
class EmbedAuthor:
    name: str = ""
    icon_url: str = ""


@dataclass
class EmbedThumbnail:
    url: str = ""


@dataclass
class EmbedFooter:
    text: str = ""


@dataclass
class EmbedField:
    name: str
    value: str
    inline: bool = False


@dataclass
class Embed:
    title: str = ""
    description: str = ""
    colour: int = 0xFF0000
    fields: List[EmbedField] = field(default_factory=list)
    author: Optional[EmbedAuthor] = None
    thumbnail: Optional[EmbedThumbnail] = None
    footer: Optional[EmbedFooter] = None
    _data: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        self._data = {
            "title": self.title,
            "description": self.description,
            "color": (
                int(str(self.colour), 0)
                if isinstance(self.colour, str)
                else self.colour
            ),
        }

    def set_author(self, name: str = "", icon_url: str = "") -> None:
        self.author = EmbedAuthor(name=name, icon_url=icon_url)
        self._data["author"] = {"name": name, "icon_url": icon_url}

    def set_thumbnail(self, url: str = "") -> None:
        self.thumbnail = EmbedThumbnail(url=url)
        self._data["thumbnail"] = {"url": url}

    def set_footer(self, text: str = "") -> None:
        self.footer = EmbedFooter(text=text)
        self._data["footer"] = {"text": text}

    def add_field(self, name: str = "", value: str = "", inline: bool = False) -> None:
        field = EmbedField(name=name, value=value, inline=inline)
        self.fields.append(field)

        if "fields" not in self._data:
            self._data["fields"] = []
        self._data["fields"].append({"name": name, "value": value, "inline": inline})

    def get_dict(self) -> Dict[str, Any]:
        return self._data
