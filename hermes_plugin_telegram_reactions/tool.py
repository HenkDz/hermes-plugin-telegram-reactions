"""Telegram Reactions -- lightweight emoji reactions without the ceremony.

Reads chat_id and message_id from the gateway's session env vars so the
agent never needs to figure them out manually. One tool call, one HTTP
request, done.
"""

import json
import os

import aiohttp

# ── Emoji alias map ──────────────────────────────────────────────────────
# Text aliases -> literal emoji, so the LLM can say "thumbsup" and it just
# works.  The core Hermes code is untouched — all normalization lives here.

_SET_REACTION_ALIASES: dict[str, str] = {
    "+1": "👍",
    "thumbsup": "👍",
    "thumbs up": "👍",
    "thumbs_up": "👍",
    "thumbs-up": "👍",
    "like": "👍",
    "heart": "❤️",
    ":heart:": "❤️",
    "love": "❤️",
    "fire": "🔥",
    "flame": "🔥",
    "thinking": "🤔",
    "thinking face": "🤔",
    "thinking_face": "🤔",
    "mindblown": "🤯",
    "mind blown": "🤯",
    "mind_blown": "🤯",
    "partying": "🥳",
    "party": "🥳",
    "party popper": "🎉",
    "celebrate": "🎉",
    "clap": "👏",
    "applause": "👏",
    "laugh": "😂",
    "joy": "😂",
    "rocket": "🚀",
    "check": "✅",
    "checkmark": "✅",
    "warning": "⚠️",
    "wow": "😮",
}


def _normalize_emoji(raw: str) -> str:
    """Resolve text aliases to literal emoji; pass through real emoji as-is."""
    stripped = raw.strip()
    return _SET_REACTION_ALIASES.get(stripped.casefold(), stripped)


SET_REACTION_SCHEMA = {
    "name": "set_reaction",
    "description": (
        "React to the user's CURRENT message with an emoji. "
        "Use naturally as a companion would -- thumbs up for agreement, "
        "fire for excitement, thinking for interesting questions, heart "
        "for appreciation. Prefer reacting alongside your response rather "
        "than as a standalone turn. Accepts literal emoji characters or "
        'common aliases like "thumbsup", "heart", "fire", and "thinking".'
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "emoji": {
                "type": "string",
                "description": (
                    "Single emoji to react with (e.g. 👍, ❤️, 🔥, 🤔). "
                    "Common aliases are also accepted."
                ),
            },
        },
        "required": ["emoji"],
    },
}


def _session_info() -> dict:
    """Pull current session info from env vars set by the gateway."""
    return {
        "platform": os.getenv("HERMES_SESSION_PLATFORM", ""),
        "chat_id": os.getenv("HERMES_SESSION_CHAT_ID", ""),
        "message_id": os.getenv("HERMES_SESSION_MESSAGE_ID", ""),
    }


def _check_telegram() -> bool:
    """Only available when Telegram gateway is active."""
    try:
        from gateway.config import load_gateway_config, Platform
        cfg = load_gateway_config()
        p = cfg.platforms.get(Platform.TELEGRAM)
        return bool(p and p.enabled and p.token)
    except Exception:
        return False


def set_reaction(args: dict, **kwargs) -> str:
    """Set an emoji reaction on the current Telegram message."""
    emoji = _normalize_emoji(args.get("emoji", ""))
    if not emoji:
        return json.dumps({"error": "No emoji provided"})

    info = _session_info()
    if info["platform"] != "telegram":
        return json.dumps({"error": "Reactions only work on Telegram right now"})

    chat_id = info["chat_id"]
    message_id = info["message_id"]
    if not chat_id:
        return json.dumps({"error": "No active Telegram chat (HERMES_SESSION_CHAT_ID not set)"})
    if not message_id:
        return json.dumps({"error": "No current message_id (HERMES_SESSION_MESSAGE_ID not set)"})

    try:
        int_chat_id = int(chat_id)
    except ValueError:
        return json.dumps({"error": f"Invalid chat_id: {chat_id}"})

    try:
        int_msg_id = int(message_id)
    except ValueError:
        return json.dumps({"error": f"Invalid message_id: {message_id}"})

    try:
        from gateway.config import load_gateway_config, Platform
        cfg = load_gateway_config()
        token = cfg.platforms[Platform.TELEGRAM].token
    except Exception as e:
        return json.dumps({"error": f"Telegram not configured: {e}"})

    try:
        from model_tools import _run_async
        result = _run_async(_do_react(token, int_chat_id, int_msg_id, emoji))
        return json.dumps(result)
    except Exception as e:
        return json.dumps({"error": f"Reaction failed: {e}"})


async def _do_react(token: str, chat_id: int, message_id: int, emoji: str) -> dict:
    """Single HTTP call -- no getUpdates, no message fetching, just react."""
    url = f"https://api.telegram.org/bot{token}/setMessageReaction"
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "reaction": json.dumps([{"type": "emoji", "emoji": emoji}]),
        "is_big": False,
    }
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload) as resp:
            data = await resp.json()
            if data.get("ok"):
                return {"success": True, "emoji": emoji, "message_id": message_id}
            return {"error": data.get("description", "Unknown Telegram API error")}
