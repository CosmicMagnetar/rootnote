"""Small SQLite evidence history with explicit retention, suitable for a single-instance deployment."""
import json, os, sqlite3, time
from pathlib import Path
from contextlib import closing

DB_PATH=Path(os.getenv("ROOTNOTE_DB_PATH", "rootnote.db"))

def connect():
    DB_PATH.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB_PATH, timeout=10)
    db.execute("CREATE TABLE IF NOT EXISTS captures (id INTEGER PRIMARY KEY AUTOINCREMENT, captured_at INTEGER NOT NULL, source TEXT NOT NULL, identity TEXT NOT NULL, snapshot TEXT NOT NULL)")
    db.execute("CREATE INDEX IF NOT EXISTS captures_time ON captures(captured_at DESC)")
    return db

def save(snapshot):
    with closing(connect()) as db, db:
        cursor=db.execute("INSERT INTO captures(captured_at,source,identity,snapshot) VALUES(?,?,?,?)", (int(time.time()),snapshot.get("source","unknown"),snapshot.get("identity","unknown"),json.dumps(snapshot)))
        keep=max(1,min(int(os.getenv("ROOTNOTE_HISTORY_LIMIT","100")),1000))
        db.execute("DELETE FROM captures WHERE id NOT IN (SELECT id FROM captures ORDER BY id DESC LIMIT ?)",(keep,))
        return cursor.lastrowid

def list_history(limit=25):
    limit=max(1,min(int(limit),100))
    with closing(connect()) as db:
        return [{"id":r[0],"captured_at":r[1],"source":r[2],"identity":r[3]} for r in db.execute("SELECT id,captured_at,source,identity FROM captures ORDER BY id DESC LIMIT ?",(limit,))]

def get_capture(record_id):
    with closing(connect()) as db:
        row=db.execute("SELECT snapshot FROM captures WHERE id=?",(int(record_id),)).fetchone()
    return json.loads(row[0]) if row else None
