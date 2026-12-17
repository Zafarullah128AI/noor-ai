"""Noor ki yaad: har user ki alag memory (SQLite). Sab kuch apne PC/server par."""
import os
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

# Vercel par sirf /tmp writable hai (memory cold start par reset hogi — PC version me permanent hai)
DB = Path("/tmp/noor_memory.db") if os.getenv("VERCEL") else Path(__file__).parent / "noor_memory.db"
_lock = threading.Lock()


def _conn():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS facts (id INTEGER PRIMARY KEY, user_id TEXT, text TEXT, created TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS chat (id INTEGER PRIMARY KEY, user_id TEXT, role TEXT, text TEXT, created TEXT)")
    # Purani tables (bina user_id) ko upgrade karo
    for table in ("facts", "chat"):
        cols = [r[1] for r in c.execute(f"PRAGMA table_info({table})")]
        if "user_id" not in cols:
            c.execute(f"ALTER TABLE {table} ADD COLUMN user_id TEXT DEFAULT 'zafar'")
    return c


def remember(user_id: str, text: str):
    with _lock, _conn() as c:
        c.execute("INSERT INTO facts (user_id, text, created) VALUES (?, ?, ?)",
                  (user_id, text, datetime.now().isoformat(timespec="seconds")))


def memories(user_id: str, limit=40):
    with _lock, _conn() as c:
        rows = c.execute("SELECT text FROM facts WHERE user_id=? ORDER BY id DESC LIMIT ?",
                         (user_id, limit)).fetchall()
    return [r[0] for r in reversed(rows)]


def save_chat(user_id: str, role: str, text: str):
    with _lock, _conn() as c:
        c.execute("INSERT INTO chat (user_id, role, text, created) VALUES (?, ?, ?, ?)",
                  (user_id, role, text, datetime.now().isoformat(timespec="seconds")))


def history(user_id: str, limit=12):
    with _lock, _conn() as c:
        rows = c.execute("SELECT role, text FROM chat WHERE user_id=? ORDER BY id DESC LIMIT ?",
                         (user_id, limit)).fetchall()
    return [{"role": r[0], "text": r[1]} for r in reversed(rows)]


def seed():
    """Zafar ke baare me bunyadi yaad — sirf Zafar ki apni memory me."""
    if memories("zafar", 1):
        return
    for fact in [
        "Mera naam Zafarullah Shah hai, dost Zafar kehte hain.",
        "Main Shaheed Benazir Bhutto University, Shaheed Benazirabad me BS IT 6th semester ka student hoon, roll 24BS(IT)128.",
        "Mujhe AI me bohat dilchaspi hai, AI internship chahiye.",
        "Maine SupervisorMatch aur 5 aur FastAPI apps banayi hain, GitHub: Zafarullah128AI.",
        "Mere YouTube channels hain: Your Body (Shorts) aur Timeless Unearthed.",
        "Mujhe Roman Urdu me baat karna pasand hai.",
    ]:
        remember("zafar", fact)


# --- JARVIS: reminders / tasks ---
def _rem_conn():
    c = _conn()
    c.execute("CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY, user_id TEXT, text TEXT, due TEXT, done INTEGER DEFAULT 0, created TEXT)")
    return c


def add_reminder(user_id: str, text: str, due: str = ""):
    with _lock, _rem_conn() as c:
        c.execute("INSERT INTO reminders (user_id, text, due, created) VALUES (?, ?, ?, ?)",
                  (user_id, text, due, datetime.now().isoformat(timespec="seconds")))


def list_reminders(user_id: str):
    with _lock, _rem_conn() as c:
        rows = c.execute("SELECT text, due FROM reminders WHERE user_id=? AND done=0 ORDER BY id",
                         (user_id,)).fetchall()
    return [{"text": r[0], "due": r[1]} for r in rows]


def complete_reminder(user_id: str, text_part: str) -> bool:
    with _lock, _rem_conn() as c:
        cur = c.execute("UPDATE reminders SET done=1 WHERE user_id=? AND done=0 AND text LIKE ?",
                        (user_id, f"%{text_part}%"))
        return cur.rowcount > 0
