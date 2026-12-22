"""Files to upload with a message, and images to send as data URIs.

Discord takes files in two different ways:

* **Attachments** (message files, sticker images) are uploaded as
  ``multipart/form-data``. Wrap each one in a :class:`File` and pass it to a
  method's ``files`` parameter.
* **Images set on a resource** (avatars, server icons, banners, emojis) are
  sent inside the JSON body as a base64 data URI. Build one with
  :func:`image_data`.
"""

from __future__ import annotations

import base64
import mimetypes
import os
from typing import Any, BinaryIO, Dict, List, Optional, Sequence, Union

from .objects.base import Model

__all__ = ["File", "image_data"]

# What a File can be made from: a path, raw bytes, or an open binary file.
FileSource = Union[str, "os.PathLike[str]", bytes, BinaryIO]


class File:
    """A file to upload, such as a message attachment.

    The file is read into memory straight away. That lets the client send it
    again if Discord rate limits the request, and means the original file
    can be closed as soon as the ``File`` is made.

    Parameters
    ----------
    fp : str, os.PathLike, bytes or binary file object
        A path to the file, its contents, or a file opened in binary mode
        (read from its current position).
    filename : str, optional
        The name Discord shows. Defaults to the path's file name, or the
        open file's ``name``. Required when ``fp`` is ``bytes``.
    description : str, optional
        Alt text for the attachment, up to 1024 characters.
    spoiler : bool, optional
        Hide the file behind a spoiler. Discord does this for any file whose
        name starts with ``SPOILER_``, so the prefix is added for you.
        Default ``False``.

    Attributes
    ----------
    data : bytes
        The file's contents.
    filename : str
        The name Discord shows, including the ``SPOILER_`` prefix if set.
    description : str or None
        The attachment's alt text.
    content_type : str
        The MIME type, guessed from the file name.

    Raises
    ------
    ValueError
        If ``fp`` is ``bytes`` and no ``filename`` was given.

    Examples
    --------
    >>> await client.channel.create_message(
    ...     channel_id, "Today's chart", files=[File("chart.png")]
    ... )
    """

    __slots__ = ("data", "filename", "description", "content_type")

    def __init__(
        self,
        fp: FileSource,
        filename: Optional[str] = None,
        *,
        description: Optional[str] = None,
        spoiler: bool = False,
    ) -> None:
        if isinstance(fp, bytes):
            if filename is None:
                raise ValueError("A filename is required when fp is bytes.")
            self.data = fp
        elif isinstance(fp, (str, os.PathLike)):
            with open(fp, "rb") as handle:
                self.data = handle.read()
            filename = filename or os.path.basename(os.fspath(fp))
        else:
            self.data = fp.read()
            # Open files usually know their own path; BytesIO doesn't.
            name = getattr(fp, "name", None)
            filename = filename or (
                os.path.basename(name) if isinstance(name, str) else None
            )
            if filename is None:
                raise ValueError("A filename is required for this file object.")

        if spoiler and not filename.startswith("SPOILER_"):
            filename = f"SPOILER_{filename}"

        self.filename: str = filename
        self.description = description
        self.content_type: str = (
            mimetypes.guess_type(filename)[0] or "application/octet-stream"
        )

    def __repr__(self) -> str:
        return f"<File filename={self.filename!r} size={len(self.data)}>"


def _attachments_for(
    files: Sequence[File], existing: Optional[Sequence[Any]] = None
) -> List[Dict[str, Any]]:
    """Build the ``attachments`` list that goes with uploaded files.

    Discord links each uploaded file to the JSON body through an attachment
    entry whose ``id`` is the file's index (it is sent as ``files[<id>]``).
    When editing a message, ``attachments`` must also list the existing
    attachments to keep; anything left out is deleted.

    Parameters
    ----------
    files : Sequence of File
        The files being uploaded, in order.
    existing : Sequence of dict or Attachment, optional
        Attachment entries the caller already has, such as attachments to
        keep on an edited message. Models (for example a message's
        :class:`~discord_limits.objects.Attachment` objects) are turned into
        dicts with ``to_dict()``. Entries for new files are added after
        them, unless the caller already described that index.

    Returns
    -------
    list of dict
        The complete ``attachments`` value for the request body.
    """
    # Accept models as well as dicts, so ``message.attachments`` can be
    # passed straight back when editing a message.
    attachments: List[Dict[str, Any]] = [
        a.to_dict() if isinstance(a, Model) else dict(a) for a in (existing or [])
    ]
    # Compare IDs as strings: Discord's own IDs arrive as strings, and a
    # caller may describe file 0 as either ``0`` or ``"0"``.
    described = {str(a.get("id")) for a in attachments}
    for index, file in enumerate(files):
        if str(index) in described:
            continue
        entry: Dict[str, Any] = {"id": index, "filename": file.filename}
        if file.description is not None:
            entry["description"] = file.description
        attachments.append(entry)
    return attachments


# The image types Discord accepts for avatars, icons, banners and emojis,
# recognised by the first bytes of the file.
_IMAGE_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
)


def image_data(fp: Union[FileSource, File]) -> str:
    """Turn an image into the data URI Discord expects for avatars and icons.

    Use it for fields such as a user's or webhook's ``avatar``, a server's
    ``icon`` or ``banner``, a role ``icon`` or an emoji's ``image``.

    Parameters
    ----------
    fp : str, os.PathLike, bytes, binary file object or File
        The image: a path, its contents, an open binary file or a
        :class:`File`. PNG, JPEG, GIF and WebP are supported.

    Returns
    -------
    str
        For example ``"data:image/png;base64,iVBORw0KGgo..."``.

    Raises
    ------
    ValueError
        If the data isn't a PNG, JPEG, GIF or WebP image.

    Examples
    --------
    >>> await client.user.edit_current_user(avatar=image_data("avatar.png"))
    """
    if isinstance(fp, File):
        data = fp.data
    elif isinstance(fp, bytes):
        data = fp
    elif isinstance(fp, (str, os.PathLike)):
        with open(fp, "rb") as handle:
            data = handle.read()
    else:
        data = fp.read()

    # Check the bytes rather than trusting a file extension.
    mime = next((m for sig, m in _IMAGE_SIGNATURES if data.startswith(sig)), None)
    if mime is None and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        mime = "image/webp"
    if mime is None:
        raise ValueError("Unsupported image type: use PNG, JPEG, GIF or WebP.")

    encoded = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{encoded}"
