"""Neon-backed storage for ORCA's Discord transcript."""
import os
from datetime import timezone
import psycopg
from psycopg.rows import dict_row


def _connect():
    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn:
        raise RuntimeError("DATABASE_URL is not configured")
    return psycopg.connect(dsn, row_factory=dict_row, connect_timeout=15)


def initialize():
    with _connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS orca_discord_messages (
                discord_message_id BIGINT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                channel_id BIGINT NOT NULL,
                guild_id BIGINT,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                author_id BIGINT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL,
                imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        db.execute("""CREATE INDEX IF NOT EXISTS idx_orca_discord_conversation
                      ON orca_discord_messages(conversation_id, created_at DESC)""")


def save_discord_message(*, message_id, conversation_id, channel_id, guild_id,
                         role, author_id, content, created_at):
    if role not in ("user", "assistant") or not content or not content.strip():
        return False
    with _connect() as db:
        cur = db.execute("""
            INSERT INTO orca_discord_messages
              (discord_message_id, conversation_id, channel_id, guild_id,
               role, author_id, content, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (discord_message_id) DO NOTHING
        """, (int(message_id), conversation_id, int(channel_id),
              int(guild_id) if guild_id else None, role, int(author_id),
              content.strip(), created_at))
        return cur.rowcount == 1


def recent_messages(conversation_id, limit=24):
    with _connect() as db:
        rows = db.execute("""
            SELECT role, content FROM orca_discord_messages
            WHERE conversation_id=%s
            ORDER BY created_at DESC, discord_message_id DESC LIMIT %s
        """, (conversation_id, int(limit))).fetchall()
    return list(reversed(rows))


async def import_channel_history(channel, owner_id, bot_id):
    """Import only the configured owner's messages and this ORCA bot's replies."""
    conversation_id = f"discord:{int(owner_id)}:{int(channel.id)}"
    imported = scanned = 0
    async for message in channel.history(limit=None, oldest_first=True):
        scanned += 1
        if message.webhook_id is not None:
            continue
        if message.author.id == int(owner_id) and not message.author.bot:
            role = "user"
        elif message.author.id == int(bot_id):
            role = "assistant"
        else:
            continue
        body = (message.content or "").strip()
        if not body:
            continue
        created_at = message.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        inserted = save_discord_message(
            message_id=message.id, conversation_id=conversation_id,
            channel_id=channel.id, guild_id=getattr(channel.guild, "id", None),
            role=role, author_id=message.author.id, content=body,
            created_at=created_at,
        )
        imported += int(inserted)
    return {"scanned": scanned, "imported": imported}
