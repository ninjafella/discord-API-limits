Client
======

.. currentmodule:: discord_limits

:class:`DiscordClient` is the entry point. Its endpoint methods are grouped
into namespaces by the part of Discord they belong to, for example
``client.channel.create_message(...)`` or ``client.guild.get_roles(...)``.
Each namespace has its own page below.

.. toctree::
    :maxdepth: 1
    :caption: Endpoints

    Application<application.rst>
    Audit logs<audit_logs.rst>
    Auto moderation<auto_moderation.rst>
    Channel<channel.rst>
    Emoji<emoji.rst>
    Guild<guild.rst>
    Interactions<interactions.rst>
    Invite<invite.rst>
    Stage<stage.rst>
    Sticker<sticker.rst>
    User<user.rst>
    Webhook<webhook.rst>

DiscordClient
-------------

.. autoclass:: DiscordClient
    :inherited-members:

RequestMetrics
--------------

.. autoclass:: discord_limits.client.RequestMetrics
