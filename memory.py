"""Noor ki yaad: SQLite me facts + conversation history. Sab kuch apne PC par."""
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
    c.execute("CREATE TABLE IF NOT EXISTS facts (id INTEGER PRIMARY KEY, text TEXT, created TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS chat (id INTEGER PRIMARY KEY, role TEXT, text TEXT, created TEXT)")
    return c


def remember(text: str):
    with _lock, _conn() as c:
        c.execute("INSERT INTO facts (text, created) VALUES (?, ?)",
                  (text, datetime.now().isoformat(timespec="seconds")))


def memories(limit=40):
    with _lock, _conn() as c:
        rows = c.execute("SELECT text FROM facts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [r[0] for r in reversed(rows)]


def save_chat(role: str, text: str):
    with _lock, _conn() as c:
        c.execute("INSERT INTO chat (role, text, created) VALUES (?, ?, ?)",
                  (role, text, datetime.now().isoformat(timespec="seconds")))


def history(limit=12):
    with _lock, _conn() as c:
        rows = c.execute("SELECT role, text FROM chat ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [{"role": r[0], "text": r[1]} for r in reversed(rows)]


def seed():
    """Pehli dafa Zafar ke baare me bunyadi yaad."""
    if memories(1):
        return
    for fact in [
        "Mera naam Zafarullah Shah hai, dost Zafar kehte hain.",
        "Main Shaheed Benazir Bhutto University, Shaheed Benazirabad me BS IT 6th semester ka student hoon, roll 24BS(IT)128.",
        "Mujhe AI me bohat dilchaspi hai, AI internship chahiye.",
        "Maine SupervisorMatch aur 5 aur FastAPI apps banayi hain, GitHub: Zafarullah128AI.",
        "Mere YouTube channels hain: Your Body (Shorts) aur Timeless Unearthed.",
        "Mujhe Roman Urdu me baat karna pasand hai.",
    ]:
        remember(fact)
