"""Pinned, conversation-aware ORCA companion panel for Discord.

Discord messages cannot run HTML/CSS or a continuously running canvas. The panel
therefore swaps an animated GIF URL (one per expression) in a single pinned
embed. GIFs should be hosted at stable HTTPS URLs and configured in the bot env.
"""
import os
import re
import logging
import base64
from pathlib import Path
from typing import Optional

import discord

logger = logging.getLogger("orca.avatar")

FOOTER_MARKER = "ORCA_COMPANION_PANEL"

EMOTIONS = {
    "happy": ("😊", "Happy", "A little brighter — something good is happening."),
    "excited": ("🤩", "Excited", "That sounds exciting!"),
    "curious": ("🤔", "Curious", "I'm following along and want to understand more."),
    "concerned": ("🥺", "Concerned", "I'm listening carefully. We can take this one step at a time."),
    "frustrated": ("😟", "Supportive", "That sounds frustrating. Let's work through it."),
    "affectionate": ("☺️", "Warm", "A softer, warmer moment."),
    "thoughtful": ("😌", "Thoughtful", "Thinking this through with you."),
    "calm": ("🙂", "Calm", "Here with you, ready for the conversation."),
}

# These are deliberately lightweight cues, not a claim to know the user's
# internal emotional state. Explicit words in the message take priority.
CUES = {
    "excited": r"\b( omg|wow|yay|finally|got it|it worked|awesome|amazing|congratulations|congrats|so happy|excited)\b|!{2,}",
    "happy": r"\b(happy|great news|good news|nice|perfect|love this|thank you so much)\b",
    "concerned": r"\b(sad|heartbroken|lonely|miss (her|him|them)|anxious|scared|worried|depressed|overwhelmed|crying|lost|empty)\b",
    "frustrated": r"\b(annoyed|frustrated|angry|stuck|not working|broken|failed|crashed|hate this|fed up)\b",
    "curious": r"\b(why|how|what if|curious|wonder|explain|understand|can we explore)\b|\?$",
    "affectionate": r"\b(thanks|thank you|good night|miss you|proud of you|take care)\b",
}


def infer_emotion(user_text: str, assistant_text: str = "") -> str:
    """Choose a gentle avatar state from the current exchange."""
    text = f"{user_text or ''} {assistant_text or ''}".lower()
    # A difficult user message should not be overridden by an upbeat reply.
    user = (user_text or "").lower()
    priority = ("concerned", "frustrated", "excited", "happy", "curious", "affectionate")
    for emotion in priority:
        if re.search(CUES[emotion], user, flags=re.IGNORECASE):
            return emotion
    for emotion in ("thoughtful", "curious", "happy", "excited", "affectionate"):
        if re.search(CUES.get(emotion, r"(?!)"), text, flags=re.IGNORECASE):
            return emotion
    return "calm"


def _asset_url(emotion: str) -> Optional[str]:
    key = f"ORCA_AVATAR_{emotion.upper()}_URL"
    return os.getenv(key, "").strip() or os.getenv("ORCA_AVATAR_IDLE_URL", "").strip() or None


def _avatar_path() -> Optional[Path]:
    """Materialize the bundled portrait from its text-safe base64 asset."""
    path = Path(__file__).resolve().parent.parent / "assets" / "orca_avatar.jpg"
    encoded = path.with_suffix(path.suffix + ".b64")
    if not path.exists() and encoded.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(encoded.read_text(encoding="ascii")))
    return path if path.exists() else None


def build_embed(emotion: str, image_url: Optional[str] = None) -> discord.Embed:
    emoji, label, description = EMOTIONS.get(emotion, EMOTIONS["calm"])
    embed = discord.Embed(
        title=f"{emoji} ORCA",
        description=f"**{label}**\n{description}\n\n*My expression follows the conversation. I'm listening.*",
        colour=discord.Colour.from_rgb(112, 126, 235),
    )
    embed.set_footer(text=FOOTER_MARKER)
    url = image_url or _asset_url(emotion)
    if url:
        embed.set_image(url=url)
    return embed


async def update_companion_panel(channel: discord.abc.Messageable, user_text: str,
                                 assistant_text: str = "") -> discord.Message:
    """Create once, pin once, then edit the same panel message on each exchange."""
    if not hasattr(channel, "pins") or not hasattr(channel, "send"):
        raise TypeError("The ORCA companion panel requires a Discord text channel.")
    emotion = infer_emotion(user_text, assistant_text)
    pins = await channel.pins()
    panel = next(
        (msg for msg in pins
         if msg.author and msg.author.bot and msg.embeds
         and any(embed.footer and embed.footer.text == FOOTER_MARKER for embed in msg.embeds)),
        None,
    )
    # If pin permission is missing, reuse the existing panel from recent history
    # rather than creating a fresh companion message on every exchange.
    if panel is None and hasattr(channel, "history"):
        async for msg in channel.history(limit=50):
            if msg.author and msg.author.bot and msg.embeds and any(
                embed.footer and embed.footer.text == FOOTER_MARKER for embed in msg.embeds
            ):
                panel = msg
                break
    avatar_path = _avatar_path()
    existing_avatar = next((item for item in panel.attachments if item.filename == "orca-avatar.jpg"), None) if panel else None
    if existing_avatar:
        embed = build_embed(emotion, existing_avatar.url)
    elif avatar_path:
        embed = build_embed(emotion, "attachment://orca-avatar.jpg")
    else:
        embed = build_embed(emotion)

    if panel is None:
        if avatar_path:
            panel = await channel.send(embed=embed, file=discord.File(avatar_path, filename="orca-avatar.jpg"))
        else:
            panel = await channel.send(embed=embed)
        try:
            await panel.pin(reason="Keep ORCA's live companion avatar visible in this conversation.")
        except discord.Forbidden:
            logger.warning("Cannot pin ORCA panel: grant Manage Messages permission in this channel.")
        except discord.HTTPException:
            logger.exception("Discord could not pin the ORCA companion panel.")
    elif existing_avatar:
        await panel.edit(embed=embed)
    elif avatar_path:
        await panel.edit(embed=embed, attachments=[discord.File(avatar_path, filename="orca-avatar.jpg")])
    else:
        await panel.edit(embed=embed)
    return panel
