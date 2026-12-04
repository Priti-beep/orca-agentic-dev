"""SQLite-backed local conversation and memory store."""
import os
import sqlite3
from pathlib import Path
from datetime import datetime, timezone


def _db_path() -> Path:
    configured = os.getenv("ORCA_DATA_DIR", "data")
    directory = Path(configured)
    directory.mkdir(parents=True, exist_ok=True)
    return directory / "orca.sqlite3"


def _connect():
    connection = sqlite3.connect(_db_path(), timeout=20)
    connection.row_factory = sqlite3.Row
    return connection


def initialize():
    with _connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL UNIQUE,
            source TEXT NOT NULL DEFAULT 'user',
            created_at TEXT NOT NULL
        )""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id, id)")
        db.commit()


def save_message(conversation_id: str, role: str, content: str):
    with _connect() as db:
        db.execute(
            "INSERT INTO messages(conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (conversation_id, role, content, datetime.now(timezone.utc).isoformat()),
        )
        db.commit()


def recent_messages(conversation_id: str, limit: int = 16) -> list[dict]:
    with _connect() as db:
        rows = db.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?",
            (conversation_id, limit),
        ).fetchall()
    return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]


def save_memory(content: str, source: str = "user") -> bool:
    cleaned = content.strip()
    if not cleaned:
        return False
    with _connect() as db:
        cursor = db.execute(
            "INSERT OR IGNORE INTO memories(content, source, created_at) VALUES (?, ?, ?)",
            (cleaned, source, datetime.now(timezone.utc).isoformat()),
        )
        db.commit()
        return cursor.rowcount > 0


def list_memories(limit: int = 100) -> list[dict]:
    with _connect() as db:
        rows = db.execute(
            "SELECT id, content, source, created_at FROM memories ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def search_memories(query: str, limit: int = 8) -> list[str]:
    terms = [part.strip() for part in query.split() if len(part.strip()) > 2][:6]
    if not terms:
        return []
    where = " OR ".join("content LIKE ?" for _ in terms)
    params = [f"%{term}%" for term in terms] + [limit]
    with _connect() as db:
        rows = db.execute(
            f"SELECT content FROM memories WHERE {where} ORDER BY id DESC LIMIT ?", params
        ).fetchall()
    return [row["content"] for row in rows]
