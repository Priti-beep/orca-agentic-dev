import json, sqlite3
from pathlib import Path
from datetime import datetime, timezone

class Store:
    def __init__(self, root: Path):
        root.mkdir(parents=True,exist_ok=True); self.db=root/"eye_history.sqlite3"
        with sqlite3.connect(self.db) as c:
            c.execute("CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, query TEXT NOT NULL, report_json TEXT NOT NULL)")
    def save(self, report):
        with sqlite3.connect(self.db) as c:
            cur=c.execute("INSERT INTO reports(created_at,query,report_json) VALUES(?,?,?)",(datetime.now(timezone.utc).isoformat(),report["query"],json.dumps(report)))
            return cur.lastrowid
    def recent(self, limit=30):
        with sqlite3.connect(self.db) as c:
            c.row_factory=sqlite3.Row
            return [dict(r) for r in c.execute("SELECT id,created_at,query FROM reports ORDER BY id DESC LIMIT ?",(limit,))]
    def get(self, report_id):
        with sqlite3.connect(self.db) as c:
            row=c.execute("SELECT report_json FROM reports WHERE id=?",(report_id,)).fetchone()
            return json.loads(row[0]) if row else None
