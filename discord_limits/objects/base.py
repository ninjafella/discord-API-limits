"""The base class and parsing machinery shared by every Discord model.

Every model is a slotted, keyword-only dataclass whose field names match the
keys Discord uses in its JSON. That one rule lets a single generic
:meth:`Model.from_dict` turn any Discord payload into typed objects, driven
entirely by the type hints on the class:

* ``Snowflake`` fields arrive as strings and become ``int``.
* ``datetime`` fields arrive as ISO 8601 strings and become timezone-aware
  datetimes.
* Nested models, ``list[...]`` and ``dict[...]`` are converted recursively.
* Keys the model doesn't know about are ignored, so a new field from Discord
  never breaks parsing. The untouched payload is always kept on ``.raw``.

Defining a new model therefore only needs the fields, for example::

    @model
    class Sticker(Model):
        id: Snowflake
        name: str
        description: str | None = None
"""

from __future__ import annotations

import dataclasses
import datetime
import enum
import types
import typing
from collections.abc import Callable, Mapping
from typing import (
    Annotated,
    Any,
    TypeVar,
    Union,
    dataclass_transform,
    get_args,
    get_origin,
)

from ..flags import Permissions

__all__ = ["Model", "ModelError", "Snowflake", "model"]


class _SnowflakeMarker:
    """Marks an ``int`` field as a Discord snowflake.

    It is only ever used inside ``Annotated[int, _SNOWFLAKE]``. Type checkers
    ignore it and see a plain ``int``, while the parser and serialiser look
    for it to know the value travels over the wire as a string.
    """

    __slots__ = ()

    def __repr__(self) -> str:
        """Return a readable name for the marker.

        Returns
        -------
        str
            Always ``"SNOWFLAKE"``.
        """
        return "SNOWFLAKE"


_SNOWFLAKE = _SnowflakeMarker()

Snowflake = Annotated[int, _SNOWFLAKE]
"""A Discord ID, such as a user, channel or message ID.

Type checkers see a plain ``int``. Discord sends snowflakes as strings
(JavaScript can't hold 64-bit integers exactly), so the parser converts them
to ``int`` and :meth:`Model.to_dict` turns them back into strings.
"""


class ModelError(ValueError):
    """Raised when a payload can't be turned into a model.

    This happens when the payload isn't a JSON object, when a required field
    is missing, or when a value can't be converted to the field's type. The
    message names the model and the field involved.
    """


# Bound to Model so ``from_dict`` returns the subclass it was called on.
M = TypeVar("M", bound="Model")
# A function that converts one raw JSON value into the type a field expects.
_Converter = Callable[[Any], Any]

# Every model class by name. Models refer to each other in their annotations
# (Message -> Member -> User, Channel -> Member, ...). Keeping them all here
# lets those names resolve across modules without circular imports.
_registry: dict[str, type] = {}

# Per-class caches, filled the first time a class is parsed. Working out the
# converters means resolving type hints, which is slow, so it's done once.
_converters: dict[type, dict[str, _Converter]] = {}
_required: dict[type, frozenset[str]] = {}
_snowflake_fields: dict[type, frozenset[str]] = {}


# ``dataclass_transform`` tells type checkers (Pylance/pyright, mypy) that this
# decorator produces a dataclass, so they offer the generated ``__init__`` and
# field autocompletion exactly as they would for ``@dataclass``.
@dataclass_transform(kw_only_default=True, field_specifiers=(dataclasses.field,))
def model(cls: type[M]) -> type[M]:
    """Turn a :class:`Model` subclass into a model.

    Applies ``@dataclass(slots=True, kw_only=True)`` and registers the class
    so other models can refer to it by name in their annotations.

    * ``slots=True`` makes each instance smaller and faster than a dict.
    * ``kw_only=True`` means fields are always passed by name, which lets
      required and optional fields appear in any order (matching Discord's
      documentation order).

    Parameters
    ----------
    cls : type
        The class to convert. It must subclass :class:`Model`.

    Returns
    -------
    type
        The new dataclass. With ``slots=True`` this is a different class
        object from the one passed in, so always use the returned value.

    Examples
    --------
    >>> @model
    ... class Ban(Model):
    ...     user: User
    ...     reason: str | None = None
    """
    new_cls = dataclasses.dataclass(slots=True, kw_only=True)(cls)
    _registry[new_cls.__name__] = new_cls
    return new_cls


@dataclasses.dataclass(slots=True, kw_only=True)
class Model:
    """Base class for all Discord models.

    Subclasses are declared with the :func:`model` decorator and list their
    fields using Discord's own key names.

    Attributes
    ----------
    raw : dict
        The payload this object was built from, exactly as Discord sent it.
        Useful for reaching fields the model doesn't define yet. It is left
        out of ``repr()``, equality checks and :meth:`to_dict`.
    """

    # init=False keeps ``raw`` out of the constructor (and the docs'
    # signatures): it's filled in by from_dict, never passed by hand.
    raw: dict[str, Any] = dataclasses.field(
        default_factory=dict, init=False, repr=False, compare=False
    )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> typing.Self:
        """Build the model from a Discord JSON payload.

        Parameters
        ----------
        data : Mapping[str, Any]
            The decoded JSON object.

        Returns
        -------
        Model
            An instance of the class this was called on.

        Raises
        ------
        ModelError
            If ``data`` isn't a mapping, a value can't be converted to its
            field's type, or a required field is missing.

        Examples
        --------
        >>> user = User.from_dict({"id": "80351110224678912", "username": "nelly"})
        >>> user.id
        80351110224678912
        """
        if not isinstance(data, Mapping):
            raise ModelError(
                f"{cls.__name__} expects a JSON object, got {type(data).__name__}"
            )

        converters = _get_converters(cls)
        kwargs: dict[str, Any] = {}

        # Walk the model's fields, not the payload's keys. Unknown keys are
        # skipped, which is what keeps parsing working when Discord adds fields.
        for name, convert in converters.items():
            if name not in data:
                continue  # Absent: the dataclass default applies.
            value = data[name]
            if value is None:
                # Discord uses null for "not set". Never pass None through a
                # converter (int(None) would fail).
                kwargs[name] = None
                continue
            try:
                kwargs[name] = convert(value)
            except ModelError:
                # A nested model failed; its message already says where.
                raise
            except (TypeError, ValueError) as exc:
                raise ModelError(
                    f"{cls.__name__}.{name}: could not convert {value!r} ({exc})"
                ) from exc

        # Check required fields ourselves so the error names them, rather than
        # leaving the dataclass to raise a vaguer TypeError.
        missing = _required[cls] - kwargs.keys()
        if missing:
            raise ModelError(
                f"{cls.__name__} is missing required field(s): "
                + ", ".join(sorted(missing))
            )

        instance = cls(**kwargs)
        instance.raw = dict(data)
        return instance

    @classmethod
    def from_list(cls, data: Any) -> list[typing.Self]:
        """Build a list of models from a JSON array.

        Parameters
        ----------
        data : list of Mapping[str, Any]
            The decoded JSON array, for example the body of
            ``GET /channels/{id}/messages``.

        Returns
        -------
        list of Model
            One instance per item, in the same order.

        Raises
        ------
        ModelError
            If ``data`` isn't a list, or any item fails :meth:`from_dict`.
        """
        if not isinstance(data, list):
            raise ModelError(
                f"Expected a JSON array of {cls.__name__}, got {type(data).__name__}"
            )
        return [cls.from_dict(item) for item in data]

    def to_dict(self) -> dict[str, Any]:
        """Convert the model back into a JSON-ready dict for sending to Discord.

        Fields that are ``None`` are left out, snowflakes become strings,
        datetimes become ISO 8601 strings and enums become plain ints.
        ``raw`` is never included.

        Returns
        -------
        dict
            A dict that can be passed straight to ``json.dumps``.

        Examples
        --------
        >>> Embed(title="Hi", colour=0xFF0000).to_dict()
        {'title': 'Hi', 'color': 16711680, 'fields': []}
        """
        cls = type(self)
        _get_converters(cls)  # Fills the snowflake cache if this is the first use.
        snowflakes = _snowflake_fields[cls]
        out: dict[str, Any] = {}
        for f in dataclasses.fields(self):
            if f.name == "raw":
                continue
            value = getattr(self, f.name)
            if value is None:
                continue
            out[f.name] = _dump(value, snowflake=f.name in snowflakes)
        return out


# --------------------------------------------------------------------------- #
#   Parsing
# --------------------------------------------------------------------------- #


def _get_converters(cls: type) -> dict[str, _Converter]:
    """Return the field converters for a model class, building them once.

    Also fills the ``_required`` and ``_snowflake_fields`` caches for the
    class as a side effect.

    Parameters
    ----------
    cls : type
        A class decorated with :func:`model`.

    Returns
    -------
    dict of str to callable
        Maps each field name (except ``raw``) to a function that converts a
        raw JSON value into that field's type.
    """
    cached = _converters.get(cls)
    if cached is not None:
        return cached

    # The models use ``from __future__ import annotations``, so their hints
    # are strings until resolved. With no globalns, each class in the MRO is
    # resolved against its own module. The registry fills in models defined
    # in other modules. include_extras keeps the Annotated snowflake marker.
    hints = typing.get_type_hints(cls, localns=_registry, include_extras=True)

    converters: dict[str, _Converter] = {}
    required: set[str] = set()
    snowflakes: set[str] = set()
    for f in dataclasses.fields(cls):
        if f.name == "raw":
            continue
        hint = hints[f.name]
        converters[f.name] = _make_converter(hint)
        if _mentions_snowflake(hint):
            snowflakes.add(f.name)
        # A field with neither a default nor a default_factory is required.
        if (
            f.default is dataclasses.MISSING
            and f.default_factory is dataclasses.MISSING
        ):
            required.add(f.name)

    _converters[cls] = converters
    _required[cls] = frozenset(required)
    _snowflake_fields[cls] = frozenset(snowflakes)
    return converters


def _mentions_snowflake(hint: Any) -> bool:
    """Check whether a type hint contains :data:`Snowflake` anywhere.

    Parameters
    ----------
    hint : Any
        A resolved type hint, such as ``list[Snowflake]`` or
        ``Snowflake | None``.

    Returns
    -------
    bool
        True if the snowflake marker appears at any depth.
    """
    if get_origin(hint) is Annotated:
        return any(m is _SNOWFLAKE for m in hint.__metadata__)
    return any(_mentions_snowflake(arg) for arg in get_args(hint))


def _make_converter(hint: Any) -> _Converter:
    """Build a function that converts raw JSON into the type ``hint`` describes.

    Parameters
    ----------
    hint : Any
        A resolved type hint from a model field.

    Returns
    -------
    callable
        Takes one raw JSON value (never ``None``) and returns the converted
        value. Raises ``TypeError``, ``ValueError`` or :class:`ModelError` if
        the value doesn't fit.
    """
    origin = get_origin(hint)

    # Annotated[int, _SNOWFLAKE]: convert as the underlying type (int).
    if origin is Annotated:
        return _make_converter(get_args(hint)[0])

    # X | None or X | Y. None is handled before converters run, so drop it.
    if origin is Union or origin is types.UnionType:
        options = [a for a in get_args(hint) if a is not type(None)]
        if len(options) == 1:
            return _make_converter(options[0])
        return _union_converter([_make_converter(a) for a in options])

    if origin is list:
        (item_hint,) = get_args(hint) or (Any,)
        item = _make_converter(item_hint)
        return lambda v: [item(x) for x in v]

    if origin is dict:
        # JSON object keys are always strings, so dict[Snowflake, User] needs
        # its keys converted to ints as well as its values to Users.
        key_hint, value_hint = get_args(hint) or (Any, Any)
        key, value = _make_converter(key_hint), _make_converter(value_hint)
        return lambda v: {key(k): value(x) for k, x in v.items()}

    if hint is Any or not isinstance(hint, type):
        return _identity

    # Order matters: bool is a subclass of int, and IntEnum is too.
    if issubclass(hint, Model):
        return hint.from_dict
    if issubclass(hint, datetime.datetime):
        return _to_datetime
    if issubclass(hint, bool):
        return _identity
    if issubclass(hint, enum.IntFlag):
        # Permissions arrive as strings of digits; bits the library doesn't
        # know yet are kept (IntFlag's default boundary is KEEP).
        return lambda v: hint(int(v))
    if issubclass(hint, enum.IntEnum):
        return lambda v: _to_enum(hint, v)
    if issubclass(hint, int):
        return _to_int
    if issubclass(hint, float):
        return float
    return _identity


def _identity(value: Any) -> Any:
    """Return the value unchanged.

    Parameters
    ----------
    value : Any
        Any JSON value.

    Returns
    -------
    Any
        ``value`` itself.
    """
    return value


def _to_int(value: Any) -> int:
    """Convert a JSON value to ``int``.

    Snowflakes and permission bitsets arrive as strings, so strings are
    accepted as well as numbers.

    Parameters
    ----------
    value : str or int
        The raw value.

    Returns
    -------
    int
        The converted integer.

    Raises
    ------
    TypeError
        If ``value`` is a bool. ``int(True)`` would quietly give 1.
    ValueError
        If ``value`` is a string that isn't a valid integer.
    """
    if isinstance(value, bool):
        raise TypeError("expected an integer, got a bool")
    return int(value)


def _to_enum(enum_cls: type[enum.IntEnum], value: Any) -> Any:
    """Convert a JSON value to a member of ``enum_cls`` when possible.

    Parameters
    ----------
    enum_cls : type of IntEnum
        The enum to look the value up in.
    value : int or str
        The raw value.

    Returns
    -------
    IntEnum or int
        The enum member, or the plain int if Discord sent a value the enum
        doesn't list yet. IntEnum members compare equal to ints, so code
        checking ``x.type == ChannelType.GUILD_TEXT`` works either way.
    """
    try:
        return enum_cls(int(value))
    except ValueError:
        return int(value)


def _to_datetime(value: Any) -> datetime.datetime:
    """Convert an ISO 8601 string to a timezone-aware datetime.

    Parameters
    ----------
    value : str or datetime.datetime
        The raw timestamp. A datetime is passed through unchanged.

    Returns
    -------
    datetime.datetime
        An aware datetime. A naive input is assumed to be UTC, which is what
        Discord uses.

    Raises
    ------
    ValueError
        If the string isn't valid ISO 8601.
    """
    if isinstance(value, datetime.datetime):
        return value
    parsed = datetime.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.UTC)
    return parsed


def _union_converter(converters: list[_Converter]) -> _Converter:
    """Combine converters for a union type, trying each in order.

    Parameters
    ----------
    converters : list of callable
        One converter per union member, in the order the hint lists them.

    Returns
    -------
    callable
        A converter that returns the first successful conversion, or the
        value unchanged if none succeed.
    """

    def convert(value: Any) -> Any:
        for c in converters:
            try:
                return c(value)
            except (TypeError, ValueError, ModelError):
                continue
        return value

    return convert


# --------------------------------------------------------------------------- #
#   Serialising
# --------------------------------------------------------------------------- #


def _dump(value: Any, *, snowflake: bool = False) -> Any:
    """Convert one field value into its JSON form.

    Parameters
    ----------
    value : Any
        The Python value: a model, list, tuple, dict, datetime, enum or
        plain value.
    snowflake : bool, optional
        Whether the field holds snowflakes. If True, ints (and int dict keys)
        are sent as strings. By default False.

    Returns
    -------
    Any
        A value that ``json.dumps`` can serialise.
    """
    if isinstance(value, Model):
        return value.to_dict()
    # Tuples are dumped like lists (JSON has no tuple), so a field set to a
    # tuple of models or snowflakes is still converted item by item.
    if isinstance(value, (list, tuple)):
        return [_dump(v, snowflake=snowflake) for v in value]
    if isinstance(value, dict):
        return {
            (str(k) if snowflake and isinstance(k, int) else k): _dump(
                v, snowflake=snowflake
            )
            for k, v in value.items()
        }
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    # bool is checked before int: True must stay True, not become "1".
    if isinstance(value, bool):
        return value
    if isinstance(value, Permissions):
        # Discord sends and expects permission bitsets as strings, because
        # they no longer fit in a 32-bit integer.
        return str(int(value))
    if isinstance(value, (enum.IntEnum, enum.IntFlag)):
        return int(value)
    if snowflake and isinstance(value, int):
        return str(value)
    return value
