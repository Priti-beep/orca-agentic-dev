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
        db.execute("""
            CREATE TABLE IF NOT EXISTS orca_companion_sessions (
                channel_id BIGINT PRIMARY KEY,
                owner_id BIGINT NOT NULL,
                active BOOLEAN NOT NULL DEFAULT FALSE,
                started_at TIMESTAMPTZ,
                last_user_message_at TIMESTAMPTZ,
                last_proactive_at TIMESTAMPTZ,
                last_proactive_message_id BIGINT,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)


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


_SEARCH_STOPWORDS = {
    "about", "after", "again", "and", "are", "because", "been", "being",
    "but", "can", "could", "did", "does", "doing", "for", "from", "had",
    "has", "have", "her", "here", "him", "his", "how", "into", "just",
    "let", "like", "made", "me", "more", "much", "not", "our", "she",
    "should", "someone", "something", "that", "the", "their", "them",
    "there", "these", "they", "this", "those", "through", "too", "was",
    "were", "what", "when", "where", "which", "who", "why", "will",
    "with", "would", "you", "your", "ever", "very", "really",
}


def extract_search_terms(query):
    """Extract meaningful words for transcript recall; avoid common-word noise."""
    import re
    tokens = list(dict.fromkeys(re.findall(r"[\w-]{3,}", (query or "").lower())))
    terms = [token for token in tokens if token not in _SEARCH_STOPWORDS]
    # Promise wording often changes between turns; search both common forms.
    if any(term in {"promised", "promising"} for term in terms) and "promise" not in terms:
        terms.append("promise")
    if "promise" in terms and "promised" not in terms:
        terms.append("promised")
    return terms[:10]


def search_messages(conversation_id, query, limit=12):
    """Find older relevant turns across the imported Discord transcript."""
    terms = extract_search_terms(query)
    if not terms:
        return []
    clauses = " OR ".join("LOWER(content) LIKE %s" for _ in terms)
    score = " + ".join("CASE WHEN LOWER(content) LIKE %s THEN 1 ELSE 0 END" for _ in terms)
    like_terms = [f"%{term}%" for term in terms]
    params = like_terms + [conversation_id] + like_terms + [int(limit)]
    with _connect() as db:
        rows = db.execute(f"""
            SELECT role, content, created_at, ({score}) AS relevance
            FROM orca_discord_messages
            WHERE conversation_id=%s AND ({clauses})
            ORDER BY relevance DESC, created_at DESC
            LIMIT %s
        """, params).fetchall()
    # Put selected evidence back into chronological order for the model.
    return sorted(rows, key=lambda row: row["created_at"])

def save_discord_messages(records):
    """Persist a batch of imported Discord messages in one database round-trip."""
    if not records:
        return 0
    rows = [
        (
            int(item["message_id"]), item["conversation_id"], int(item["channel_id"]),
            int(item["guild_id"]) if item.get("guild_id") else None,
            item["role"], int(item["author_id"]), item["content"], item["created_at"],
        )
        for item in records
    ]
    with _connect() as db:
        cur = db.cursor()
        cur.executemany("""
            INSERT INTO orca_discord_messages
              (discord_message_id, conversation_id, channel_id, guild_id,
               role, author_id, content, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (discord_message_id) DO NOTHING
        """, rows)
        return cur.rowcount


async def import_channel_history(channel, owner_id, bot_id):
    """Fetch a bounded Discord history asynchronously, then persist it off-loop."""
    import asyncio

    conversation_id = f"discord:{int(owner_id)}:{int(channel.id)}"
    limit = max(1, int(os.getenv("ORCA_HISTORY_IMPORT_LIMIT", "2000")))
    records = []
    scanned = 0

    # Discord history iteration is async and must stay on the bot event loop.
    # Database writes are synchronous, so collect records first and batch them
    # in a worker thread to keep Discord heartbeats and message handling responsive.
    async for message in channel.history(limit=limit, oldest_first=False):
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
        records.append({
            "message_id": message.id,
            "conversation_id": conversation_id,
            "channel_id": channel.id,
            "guild_id": getattr(channel.guild, "id", None),
            "role": role,
            "author_id": message.author.id,
            "content": body,
            "created_at": created_at,
        })

    imported = await asyncio.to_thread(save_discord_messages, records)
    return {"scanned": scanned, "imported": imported, "limit": limit}


def start_companion_session(channel_id, owner_id, now=None):
    with _connect() as db:
        db.execute("""
            INSERT INTO orca_companion_sessions
                (channel_id, owner_id, active, started_at, last_user_message_at,
                 last_proactive_at, last_proactive_message_id, updated_at)
            VALUES (%s, %s, TRUE, COALESCE(%s, NOW()), COALESCE(%s, NOW()), NULL, NULL, NOW())
            ON CONFLICT (channel_id) DO UPDATE SET
                owner_id=EXCLUDED.owner_id, active=TRUE, started_at=NOW(),
                last_user_message_at=NOW(), last_proactive_at=NULL,
                last_proactive_message_id=NULL, updated_at=NOW()
        """, (int(channel_id), int(owner_id), now, now))


def end_companion_session(channel_id):
    with _connect() as db:
        cur = db.execute("""
            UPDATE orca_companion_sessions SET active=FALSE, updated_at=NOW()
            WHERE channel_id=%s AND active=TRUE
        """, (int(channel_id),))
        return cur.rowcount > 0


def get_companion_session(channel_id):
    with _connect() as db:
        row = db.execute("""
            SELECT * FROM orca_companion_sessions WHERE channel_id=%s
        """, (int(channel_id),)).fetchone()
    return dict(row) if row else None


def note_user_activity(channel_id, owner_id, created_at):
    with _connect() as db:
        db.execute("""
            INSERT INTO orca_companion_sessions
                (channel_id, owner_id, active, last_user_message_at, updated_at)
            VALUES (%s, %s, FALSE, %s, NOW())
            ON CONFLICT (channel_id) DO UPDATE SET
                owner_id=EXCLUDED.owner_id,
                last_user_message_at=EXCLUDED.last_user_message_at,
                updated_at=NOW()
        """, (int(channel_id), int(owner_id), created_at))


def claim_proactive_message(channel_id, expected_last_user_message_at):
    """Atomically claim a single proactive nudge for the current idle period."""
    with _connect() as db:
        cur = db.execute("""
            UPDATE orca_companion_sessions SET last_proactive_at=NOW(), updated_at=NOW()
            WHERE channel_id=%s AND active=TRUE
              AND last_user_message_at=%s
              AND (last_proactive_at IS NULL OR last_proactive_at < NOW() - INTERVAL '45 minutes')
            RETURNING *
        """, (int(channel_id), expected_last_user_message_at))
        row = cur.fetchone()
    return dict(row) if row else None


def mark_proactive_sent(channel_id, message_id=None):
    with _connect() as db:
        db.execute("""
            UPDATE orca_companion_sessions
            SET last_proactive_at=NOW(), last_proactive_message_id=%s, updated_at=NOW()
            WHERE channel_id=%s AND active=TRUE
        """, (int(message_id) if message_id else None, int(channel_id)))


def clear_proactive_claim(channel_id):
    with _connect() as db:
        db.execute("""
            UPDATE orca_companion_sessions SET last_proactive_at=NULL, updated_at=NOW()
            WHERE channel_id=%s
        """, (int(channel_id),))


def active_companion_sessions():
    with _connect() as db:
        rows = db.execute("""
            SELECT * FROM orca_companion_sessions
            WHERE active=TRUE AND last_user_message_at IS NOT NULL
        """).fetchall()
    return [dict(row) for row in rows]
