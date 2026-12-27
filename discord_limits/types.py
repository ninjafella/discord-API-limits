"""Type aliases used in ``discord_limits`` signatures.

They make signatures self-describing for type checkers and IDE
autocomplete. At runtime they are plain ``str``/``dict`` types.

Attributes
----------
TokenType : typing.Literal
    The accepted values for a client's ``token_type``: ``"bot"``,
    ``"bearer"``, ``"user"`` or ``None``.
JSONDict : type
    Alias of ``dict[str, Any]``: a decoded JSON object.
RequestHeaders : type
    Alias of ``dict[str, str]``: request headers.
RequestParams : type
    Alias of ``dict[str, Any]``: query string parameters.
"""

from typing import Any, Literal

__all__ = [
    "JSONDict",
    "RequestHeaders",
    "RequestParams",
    "TokenType",
]

TokenType = Literal["bot", "bearer", "user"] | None
JSONDict = dict[str, Any]
RequestHeaders = dict[str, str]
RequestParams = dict[str, Any]
