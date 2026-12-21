Errors
======

.. currentmodule:: discord_limits.errors

Every error response from Discord raises a subclass of
:class:`ResponseError`, chosen by the HTTP status code, so you can catch
exactly the failures you expect:

.. code:: py

   from discord_limits.errors import Forbidden, NotFound

   try:
       await client.channel.delete_message(channel_id, message_id)
   except NotFound:
       pass  # Already deleted.
   except Forbidden:
       print("Missing the Manage Messages permission")

Rate limits (``429``) and server errors (``5xx``) are retried automatically.
:class:`TooManyRequests` and :class:`ServerError` only reach your code once
``max_attempts`` is used up, which raises :class:`MaxAttemptsReached`.

Response errors
---------------

.. autoexception:: ResponseError

.. autoexception:: BadRequest

.. autoexception:: Unauthorized

.. autoexception:: Forbidden

.. autoexception:: NotFound

.. autoexception:: TooManyRequests

.. autoexception:: ServerError

.. autoexception:: InternalServerError

.. autoexception:: GatewayUnavailable

.. autoexception:: UnknownError

.. autoclass:: ErrorContext

Other errors
------------

.. autoexception:: InvalidParams

.. autoexception:: MaxAttemptsReached

.. autoexception:: NoResponse

.. autoexception:: OldMessageID
