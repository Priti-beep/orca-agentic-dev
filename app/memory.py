"""SQLite-backed ORCA knowledge base with hybrid retrieval and legacy API compatibility."""
import os
import re
import sqlite3
from pathlib import Path
from datetime import datetime, timezone


def _now():
    return datetime.now(timezone.utc).isoformat()


def _db_path() -> Path:
    directory = Path(os.getenv("ORCA_DATA_DIR", "data"))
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
        db.execute("""CREATE TABLE IF NOT EXISTS learning_state (
            key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS knowledge_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL DEFAULT 'general',
            subject TEXT NOT NULL DEFAULT '',
            confidence REAL NOT NULL DEFAULT 0.9,
            source TEXT NOT NULL DEFAULT 'reflection',
            evidence TEXT NOT NULL DEFAULT '',
            conversation_id TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_accessed_at TEXT,
            active INTEGER NOT NULL DEFAULT 1
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS conversation_summaries (
            conversation_id TEXT PRIMARY KEY,
            summary TEXT NOT NULL,
            through_message_id INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS knowledge_embeddings (
            knowledge_id INTEGER PRIMARY KEY,
            model TEXT NOT NULL,
            vector_json TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(knowledge_id) REFERENCES knowledge_items(id)
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS knowledge_relations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id INTEGER NOT NULL,
            relation TEXT NOT NULL,
            target_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(source_id, relation, target_id),
            FOREIGN KEY(source_id) REFERENCES knowledge_items(id),
            FOREIGN KEY(target_id) REFERENCES knowledge_items(id)
        )""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id, id)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_active ON knowledge_items(active, updated_at)")
        # Preserve memories created by earlier ORCA versions.
        legacy = db.execute("SELECT content, source, created_at FROM memories").fetchall()
        for item in legacy:
            db.execute("""INSERT OR IGNORE INTO knowledge_items
                (content, category, confidence, source, evidence, created_at, updated_at)
                VALUES (?, 'general', 1.0, ?, ?, ?, ?)""",
                (item["content"], item["source"], item["content"], item["created_at"], item["created_at"]))
        # FTS5 is optional; LIKE-based retrieval remains available on minimal SQLite builds.
        try:
            db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(content, category, subject)")
            for row in db.execute("SELECT id, content, category, subject FROM knowledge_items WHERE active=1"):
                db.execute("INSERT OR REPLACE INTO knowledge_fts(rowid, content, category, subject) VALUES (?, ?, ?, ?)",
                           (row["id"], row["content"], row["category"], row["subject"]))
        except sqlite3.OperationalError:
            pass
        db.commit()


def save_message(conversation_id: str, role: str, content: str):
    with _connect() as db:
        db.execute("INSERT INTO messages(conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                   (conversation_id, role, content, _now()))
        db.commit()


def recent_messages(conversation_id: str, limit: int = 16) -> list[dict]:
    with _connect() as db:
        rows = db.execute("SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?",
                          (conversation_id, limit)).fetchall()
    return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]


def save_memory(content: str, source: str = "user") -> bool:
    cleaned = content.strip()
    if not cleaned:
        return False
    with _connect() as db:
        cursor = db.execute("INSERT OR IGNORE INTO memories(content, source, created_at) VALUES (?, ?, ?)",
                            (cleaned, source, _now()))
        db.commit()
    if cursor.rowcount:
        upsert_knowledge(cleaned, category="general", confidence=1.0, source=source, evidence=cleaned)
    return cursor.rowcount > 0


def list_memories(limit: int = 100) -> list[dict]:
    with _connect() as db:
        rows = db.execute("SELECT id, content, source, created_at FROM memories ORDER BY id DESC LIMIT ?",
                          (limit,)).fetchall()
    return [dict(row) for row in rows]


def search_memories(query: str, limit: int = 8) -> list[str]:
    return [item["content"] for item in search_knowledge(query, limit)]


def upsert_knowledge(content: str, *, category: str = "general", subject: str = "",
                     confidence: float = 0.9, source: str = "reflection",
                     evidence: str = "", conversation_id: str = "") -> bool:
    cleaned = re.sub(r"\s+", " ", content).strip()
    if not cleaned or len(cleaned) > 500:
        return False
    category = (category or "general").strip().lower()[:40]
    subject = (subject or "").strip()[:120]
    confidence = max(0.0, min(1.0, float(confidence)))
    now = _now()
    with _connect() as db:
        existing = db.execute("SELECT id FROM knowledge_items WHERE lower(content)=lower(?)", (cleaned,)).fetchone()
        if existing:
            item_id = existing["id"]
            db.execute("DELETE FROM knowledge_embeddings WHERE knowledge_id=?", (item_id,))
            db.execute("""UPDATE knowledge_items SET category=?, subject=CASE WHEN ?='' THEN subject ELSE ? END,
                confidence=MAX(confidence, ?), source=?, evidence=CASE WHEN ?='' THEN evidence ELSE ? END,
                conversation_id=CASE WHEN ?='' THEN conversation_id ELSE ? END,
                updated_at=?, active=1 WHERE id=?""",
                (category, subject, subject, confidence, source, evidence, evidence,
                 conversation_id, conversation_id, now, item_id))
            created = False
        else:
            cursor = db.execute("""INSERT INTO knowledge_items
                (content, category, subject, confidence, source, evidence, conversation_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (cleaned, category, subject, confidence, source, evidence, conversation_id, now, now))
            item_id, created = cursor.lastrowid, True
        try:
            db.execute("INSERT OR REPLACE INTO knowledge_fts(rowid, content, category, subject) VALUES (?, ?, ?, ?)",
                       (item_id, cleaned, category, subject))
        except sqlite3.OperationalError:
            pass
        db.commit()
    return created


def search_knowledge(query: str, limit: int = 10) -> list[dict]:
    terms = [part for part in re.findall(r"[\w-]{3,}", query.lower())[:10]]
    if not terms:
        return []
    rows = []
    with _connect() as db:
        # FTS5 gives ranked full-text retrieval; fall back to substring matching.
        try:
            match = " OR ".join('"' + term.replace('"', '""') + '"' for term in terms)
            rows = db.execute("""SELECT k.* FROM knowledge_fts f
                JOIN knowledge_items k ON k.id=f.rowid
                WHERE knowledge_fts MATCH ? AND k.active=1
                ORDER BY bm25(knowledge_fts), k.updated_at DESC LIMIT ?""", (match, limit)).fetchall()
        except sqlite3.OperationalError:
            where = " OR ".join("content LIKE ? OR subject LIKE ?" for _ in terms)
            params = [value for term in terms for value in (f"%{term}%", f"%{term}%")] + [limit]
            rows = db.execute(f"SELECT * FROM knowledge_items WHERE active=1 AND ({where}) ORDER BY updated_at DESC LIMIT ?",
                              params).fetchall()
        if rows:
            ids = [row["id"] for row in rows]
            db.executemany("UPDATE knowledge_items SET last_accessed_at=? WHERE id=?",
                           [(_now(), item_id) for item_id in ids])
            db.commit()
    return [dict(row) for row in rows]


def get_knowledge(limit: int = 200, category: str | None = None) -> list[dict]:
    with _connect() as db:
        if category:
            rows = db.execute("SELECT * FROM knowledge_items WHERE active=1 AND category=? ORDER BY updated_at DESC LIMIT ?",
                              (category, limit)).fetchall()
        else:
            rows = db.execute("SELECT * FROM knowledge_items WHERE active=1 ORDER BY updated_at DESC LIMIT ?",
                              (limit,)).fetchall()
    return [dict(row) for row in rows]


def deactivate_knowledge(item_id: int) -> bool:
    with _connect() as db:
        cursor = db.execute("UPDATE knowledge_items SET active=0, updated_at=? WHERE id=?", (_now(), item_id))
        db.execute("DELETE FROM knowledge_embeddings WHERE knowledge_id=?", (item_id,))
        try:
            db.execute("DELETE FROM knowledge_fts WHERE rowid=?", (item_id,))
        except sqlite3.OperationalError:
            pass
        db.commit()
    return cursor.rowcount > 0


def save_summary(conversation_id: str, summary: str, through_message_id: int):
    cleaned = summary.strip()
    if not cleaned:
        return
    with _connect() as db:
        db.execute("""INSERT INTO conversation_summaries(conversation_id, summary, through_message_id, updated_at)
            VALUES (?, ?, ?, ?) ON CONFLICT(conversation_id) DO UPDATE SET
            summary=excluded.summary, through_message_id=MAX(through_message_id, excluded.through_message_id),
            updated_at=excluded.updated_at""", (conversation_id, cleaned, through_message_id, _now()))
        db.commit()


def get_summaries(conversation_id: str) -> list[str]:
    with _connect() as db:
        row = db.execute("SELECT summary FROM conversation_summaries WHERE conversation_id=?",
                         (conversation_id,)).fetchone()
    return [row["summary"]] if row else []


def get_summary_state(conversation_id: str) -> dict:
    with _connect() as db:
        row = db.execute("SELECT summary, through_message_id FROM conversation_summaries WHERE conversation_id=?",
                         (conversation_id,)).fetchone()
    return dict(row) if row else {"summary": "", "through_message_id": 0}


def conversation_messages_after(conversation_id: str, message_id: int = 0, limit: int = 500) -> list[dict]:
    with _connect() as db:
        rows = db.execute("""SELECT id, role, content, created_at FROM messages
            WHERE conversation_id=? AND id>? ORDER BY id LIMIT ?""",
            (conversation_id, message_id, limit)).fetchall()
    return [dict(row) for row in rows]


def messages_after(message_id: int = 0, limit: int = 200) -> list[dict]:
    with _connect() as db:
        rows = db.execute("SELECT id, conversation_id, role, content, created_at FROM messages WHERE id>? ORDER BY id LIMIT ?",
                          (message_id, limit)).fetchall()
    return [dict(row) for row in rows]


def get_learning_cursor() -> int:
    with _connect() as db:
        row = db.execute("SELECT value FROM learning_state WHERE key='last_reflected_message_id'").fetchone()
    return int(row["value"]) if row else 0


def set_learning_cursor(message_id: int):
    with _connect() as db:
        db.execute("""INSERT INTO learning_state(key, value, updated_at) VALUES ('last_reflected_message_id', ?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
            (str(message_id), _now()))
        db.commit()


def get_knowledge_by_content(content: str, *, active_only: bool = False) -> dict | None:
    """Resolve an exact fact so relation writes never rely on fuzzy text matches."""
    with _connect() as db:
        sql = "SELECT * FROM knowledge_items WHERE lower(content)=lower(?)"
        if active_only:
            sql += " AND active=1"
        row = db.execute(sql + " ORDER BY updated_at DESC LIMIT 1", (content.strip(),)).fetchone()
    return dict(row) if row else None


def add_knowledge_relation(source_content: str, relation: str, target_content: str) -> bool:
    """Connect two known facts using a small, explicit relation vocabulary."""
    allowed = {
        "works_on", "part_of", "uses", "prefers", "depends_on",
        "goal_of", "related_to", "supersedes",
    }
    relation = (relation or "").strip().lower()
    if relation not in allowed:
        return False
    with _connect() as db:
        source = db.execute(
            "SELECT id FROM knowledge_items WHERE lower(content)=lower(?) AND active=1",
            (source_content.strip(),),
        ).fetchone()
        target = db.execute(
            "SELECT id FROM knowledge_items WHERE lower(content)=lower(?) AND active=1",
            (target_content.strip(),),
        ).fetchone()
        if not source or not target or source["id"] == target["id"]:
            return False
        cursor = db.execute(
            """INSERT OR IGNORE INTO knowledge_relations
               (source_id, relation, target_id, created_at) VALUES (?, ?, ?, ?)""",
            (source["id"], relation, target["id"], _now()),
        )
        db.commit()
    return cursor.rowcount > 0


def supersede_knowledge(old_content: str, new_content: str) -> bool:
    """Mark an explicitly corrected fact inactive and retain an auditable edge."""
    old = get_knowledge_by_content(old_content, active_only=True)
    new = get_knowledge_by_content(new_content, active_only=True)
    if not old or not new or old["id"] == new["id"]:
        return False
    with _connect() as db:
        db.execute("UPDATE knowledge_items SET active=0, updated_at=? WHERE id=?",
                   (_now(), old["id"]))
        # Keep the legacy memory listing consistent with the active knowledge base.
        db.execute("DELETE FROM memories WHERE lower(content)=lower(?)", (old_content.strip(),))
        db.execute(
            """INSERT OR IGNORE INTO knowledge_relations
               (source_id, relation, target_id, created_at) VALUES (?, 'supersedes', ?, ?)""",
            (new["id"], old["id"], _now()),
        )
        try:
            db.execute("DELETE FROM knowledge_fts WHERE rowid=?", (old["id"],))
        except sqlite3.OperationalError:
            pass
        db.commit()
    return True


def get_related_knowledge(item_ids: list[int], limit: int = 12) -> list[dict]:
    """Return active neighboring facts for the supplied retrieved knowledge IDs."""
    ids = list(dict.fromkeys(int(value) for value in item_ids if int(value) > 0))[:30]
    if not ids:
        return []
    placeholders = ",".join("?" for _ in ids)
    sql = f"""SELECT DISTINCT r.relation, a.content AS source_content,
                     b.content AS target_content, a.id AS source_id, b.id AS target_id
              FROM knowledge_relations r
              JOIN knowledge_items a ON a.id=r.source_id
              JOIN knowledge_items b ON b.id=r.target_id
              WHERE (r.source_id IN ({placeholders}) OR r.target_id IN ({placeholders}))
                AND a.active=1 AND b.active=1
              ORDER BY r.created_at DESC LIMIT ?"""
    with _connect() as db:
        rows = db.execute(sql, (*ids, *ids, limit)).fetchall()
    return [dict(row) for row in rows]


def get_unembedded_knowledge(limit: int = 30) -> list[dict]:
    with _connect() as db:
        rows = db.execute(
            """SELECT k.id, k.content FROM knowledge_items k
               LEFT JOIN knowledge_embeddings e ON e.knowledge_id=k.id
               WHERE k.active=1 AND e.knowledge_id IS NULL
               ORDER BY k.updated_at DESC LIMIT ?""", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def save_knowledge_embedding(knowledge_id: int, model: str, vector: list[float]):
    import json
    if not vector or len(vector) > 10000:
        return
    with _connect() as db:
        db.execute(
            """INSERT INTO knowledge_embeddings(knowledge_id, model, vector_json, updated_at)
               VALUES (?, ?, ?, ?) ON CONFLICT(knowledge_id) DO UPDATE SET
               model=excluded.model, vector_json=excluded.vector_json, updated_at=excluded.updated_at""",
            (knowledge_id, model, json.dumps(vector), _now()),
        )
        db.commit()


def search_knowledge_by_embedding(vector: list[float], limit: int = 8, model: str | None = None) -> list[dict]:
    """Cosine-similarity retrieval over locally generated vectors; no external service."""
    import json
    import math
    if not vector:
        return []
    norm = math.sqrt(sum(float(value) ** 2 for value in vector))
    if not norm:
        return []
    with _connect() as db:
        if model:
            rows = db.execute(
                """SELECT k.*, e.vector_json FROM knowledge_embeddings e
                   JOIN knowledge_items k ON k.id=e.knowledge_id
                   WHERE k.active=1 AND e.model=?""", (model,)
            ).fetchall()
        else:
            rows = db.execute(
                """SELECT k.*, e.vector_json FROM knowledge_embeddings e
                   JOIN knowledge_items k ON k.id=e.knowledge_id WHERE k.active=1"""
            ).fetchall()
    scored = []
    for row in rows:
        try:
            candidate = json.loads(row["vector_json"])
            if len(candidate) != len(vector):
                continue
            candidate_norm = math.sqrt(sum(float(value) ** 2 for value in candidate))
            if not candidate_norm:
                continue
            similarity = sum(float(a) * float(b) for a, b in zip(vector, candidate)) / (norm * candidate_norm)
            item = dict(row)
            item.pop("vector_json", None)
            item["similarity"] = similarity
            scored.append(item)
        except (ValueError, TypeError, json.JSONDecodeError):
            continue
    scored.sort(key=lambda item: item["similarity"], reverse=True)
    return scored[:limit]
