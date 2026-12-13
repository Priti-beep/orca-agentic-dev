# ORCA's pinned Discord companion

The Discord bot now maintains one companion embed in the same conversation channel. On the first owner message it creates the panel and attempts to pin it. On later messages it edits that same panel instead of posting a new one.

## Discord permissions

Grant the bot these channel permissions:
- View Channel
- Send Messages
- Read Message History
- Embed Links
- Manage Messages (needed to pin the panel)

If Manage Messages is unavailable, ORCA will still try to reuse the panel from recent channel history, but it cannot guarantee the panel stays pinned.

## Animated character assets

Discord embeds cannot execute HTML, CSS, JavaScript, or a live canvas. The companion therefore displays animated GIFs hosted at stable HTTPS URLs. Add these optional variables to the bot's private environment (do not commit real tokens or private configuration):

- ORCA_AVATAR_IDLE_URL
- ORCA_AVATAR_CALM_URL
- ORCA_AVATAR_HAPPY_URL
- ORCA_AVATAR_EXCITED_URL
- ORCA_AVATAR_CURIOUS_URL
- ORCA_AVATAR_CONCERNED_URL
- ORCA_AVATAR_FRUSTRATED_URL
- ORCA_AVATAR_AFFECTIONATE_URL
- ORCA_AVATAR_THOUGHTFUL_URL

Each value should point directly to a GIF. A missing emotion-specific URL falls back to ORCA_AVATAR_IDLE_URL. If no URL is configured, the panel still updates its expression label and mood text, but it will not show character artwork or animation yet.

## Mood selection

app/avatar.py uses lightweight text cues from the owner's message first, then the assistant's reply, to select a gentle expression. This is an initial deterministic implementation: it does not claim to diagnose the user's mood. The normal Discord reply is not blocked if the panel update fails.

## Current flow

Owner message -> existing Companion.reply() -> infer avatar expression -> edit the existing pinned panel -> send the normal ORCA reply.
