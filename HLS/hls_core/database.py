"""SQLite (WAL) — helpers de persistencia."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from .paths import DB_PATH


def _init_sqlite():
    with sqlite3.connect(DB_PATH, timeout=30.0) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS videos (
                media_id     TEXT PRIMARY KEY,
                data         TEXT NOT NULL,
                upload_time  TEXT,
                status       TEXT,
                updated_at   TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_status ON videos(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_upload_time ON videos(upload_time DESC)")
        conn.commit()


@contextmanager
def _db():
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=30000")
        yield conn
    finally:
        conn.close()


def read_db_one(media_id: str):
    try:
        with _db() as conn:
            row = conn.execute("SELECT data FROM videos WHERE media_id = ?", (media_id,)).fetchone()
        return json.loads(row[0]) if row else None
    except Exception as e:
        print(f"[DB] read_db_one({media_id}): {e}")
        return None


def insert_video(media_id: str, data: dict) -> bool:
    try:
        now = datetime.utcnow().isoformat()
        data.setdefault("media_id", media_id)
        with _db() as conn:
            conn.execute("""
                INSERT INTO videos (media_id, data, upload_time, status, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(media_id) DO NOTHING
            """, (
                media_id,
                json.dumps(data, default=str, ensure_ascii=False),
                data.get("upload_time"),
                data.get("status"),
                now,
            ))
            conn.commit()
        return True
    except Exception as e:
        print(f"[DB] insert_video({media_id}): {e}")
        return False


def update_video(media_id: str, **fields) -> bool:
    if not fields:
        return False
    try:
        now = datetime.utcnow().isoformat()
        with _db() as conn:
            row = conn.execute("SELECT data FROM videos WHERE media_id = ?", (media_id,)).fetchone()
            if not row:
                return False
            current = json.loads(row[0])
            current.update(fields)
            conn.execute(
                "UPDATE videos SET data = ?, status = ?, updated_at = ? WHERE media_id = ?",
                (
                    json.dumps(current, default=str, ensure_ascii=False),
                    current.get("status"),
                    now,
                    media_id,
                ),
            )
            conn.commit()
        return True
    except Exception as e:
        print(f"[DB] update_video({media_id}): {e}")
        return False


def _clear_field(media_id: str, field: str):
    try:
        with _db() as conn:
            row = conn.execute("SELECT data FROM videos WHERE media_id = ?", (media_id,)).fetchone()
            if not row:
                return
            data = json.loads(row[0])
            data.pop(field, None)
            conn.execute(
                "UPDATE videos SET data = ?, updated_at = ? WHERE media_id = ?",
                (json.dumps(data, default=str, ensure_ascii=False),
                 datetime.utcnow().isoformat(),
                 media_id),
            )
            conn.commit()
    except Exception:
        pass


def delete_video_db(media_id: str) -> bool:
    try:
        with _db() as conn:
            conn.execute("DELETE FROM videos WHERE media_id = ?", (media_id,))
            conn.commit()
        return True
    except Exception as e:
        print(f"[DB] delete_video_db({media_id}): {e}")
        return False


def list_videos(limit: int = 0, offset: int = 0):
    try:
        with _db() as conn:
            total = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
            q = "SELECT media_id, data FROM videos ORDER BY upload_time DESC"
            params = []
            if limit > 0:
                q += " LIMIT ? OFFSET ?"
                params = [limit, offset]
            rows = conn.execute(q, params).fetchall()
        return [(mid, json.loads(d)) for mid, d in rows], total
    except Exception as e:
        print(f"[DB] list_videos: {e}")
        return [], 0


def count_by_status() -> dict:
    try:
        with _db() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) FROM videos GROUP BY status"
            ).fetchall()
        return {s or "unknown": c for s, c in rows}
    except Exception as e:
        print(f"[DB] count_by_status: {e}")
        return {}


_init_sqlite()