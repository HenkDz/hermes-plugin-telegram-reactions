"""Telegram Reactions plugin for Hermes Agent.

Adds a `set_reaction` tool that reacts to the user's current message
with an emoji. Reads chat_id and message_id from the gateway's session
environment variables, so the agent never needs to figure them out.

Usage (pip):
    pip install hermes-plugin-telegram-reactions
    # Restart Hermes -- the tool appears automatically

Usage (directory):
    cp -r hermes_plugin_telegram_reactions ~/.hermes/plugins/telegram-reactions
    # Add a plugin.yaml in that dir if you want, or just rename this to __init__.py
"""

from .tool import SET_REACTION_SCHEMA, set_reaction, _check_telegram


def register(ctx):
    """Called by Hermes plugin system at startup."""
    ctx.register_tool(
        name="set_reaction",
        toolset="messaging",
        schema=SET_REACTION_SCHEMA,
        handler=set_reaction,
        check_fn=_check_telegram,
        emoji="\U0001f44d",
    )
