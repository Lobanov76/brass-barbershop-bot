"""Хранилище на SQLite: клиенты, записи, вопросы администратору."""
import sqlite3
from contextlib import closing

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT,
    username TEXT,
    phone TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    client_name TEXT,
    phone TEXT,
    service_id TEXT NOT NULL,
    master_id TEXT NOT NULL,
    start_at TEXT NOT NULL,   -- 'YYYY-MM-DD HH:MM', время Ташкента
    end_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',  -- active | cancelled | done
    created_at TEXT NOT NULL,
    reminded_24 INTEGER DEFAULT 0,
    reminded_2 INTEGER DEFAULT 0,
    feedback_asked INTEGER DEFAULT 0,
    rating INTEGER
);
CREATE INDEX IF NOT EXISTS idx_bookings_master ON bookings(master_id, start_at);
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    answered INTEGER DEFAULT 0
);
"""


def _conn() -> sqlite3.Connection:
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def _run(sql: str, params: tuple = ()) -> int:
    with closing(_conn()) as con, con:
        return con.execute(sql, params).lastrowid


def _all(sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    with closing(_conn()) as con:
        return con.execute(sql, params).fetchall()


def _one(sql: str, params: tuple = ()) -> sqlite3.Row | None:
    with closing(_conn()) as con:
        return con.execute(sql, params).fetchone()


def init() -> None:
    with closing(_conn()) as con, con:
        con.executescript(SCHEMA)


# ---------- клиенты ----------
def upsert_user(uid: int, name: str, username: str | None) -> None:
    _run(
        "INSERT INTO users(id, name, username) VALUES(?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET username=excluded.username",
        (uid, name, username),
    )


def get_user(uid: int) -> sqlite3.Row | None:
    return _one("SELECT * FROM users WHERE id=?", (uid,))


def set_user_contact(uid: int, name: str, phone: str) -> None:
    _run("UPDATE users SET name=?, phone=? WHERE id=?", (name, phone, uid))


# ---------- записи ----------
def busy_intervals(master_id: str, day: str) -> list[tuple[str, str]]:
    rows = _all(
        "SELECT start_at, end_at FROM bookings WHERE master_id=? AND status!='cancelled' AND start_at LIKE ?",
        (master_id, f"{day}%"),
    )
    return [(r["start_at"], r["end_at"]) for r in rows]


def is_free(master_id: str, start: str, end: str) -> bool:
    row = _one(
        "SELECT 1 FROM bookings WHERE master_id=? AND status!='cancelled' AND start_at < ? AND end_at > ?",
        (master_id, end, start),
    )
    return row is None


def add_booking(uid: int, name: str, phone: str, service_id: str, master_id: str, start: str, end: str, created: str) -> int:
    return _run(
        "INSERT INTO bookings(user_id, client_name, phone, service_id, master_id, start_at, end_at, created_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (uid, name, phone, service_id, master_id, start, end, created),
    )


def get_booking(bid: int) -> sqlite3.Row | None:
    return _one("SELECT * FROM bookings WHERE id=?", (bid,))


def user_upcoming(uid: int, now: str) -> list[sqlite3.Row]:
    return _all(
        "SELECT * FROM bookings WHERE user_id=? AND status='active' AND start_at >= ? ORDER BY start_at",
        (uid, now),
    )


def user_visits_count(phone: str) -> int:
    row = _one("SELECT COUNT(*) c FROM bookings WHERE phone=? AND status!='cancelled'", (phone,))
    return row["c"] if row else 0


def cancel_booking(bid: int) -> None:
    _run("UPDATE bookings SET status='cancelled' WHERE id=?", (bid,))


def bookings_on_day(day: str) -> list[sqlite3.Row]:
    return _all(
        "SELECT * FROM bookings WHERE status!='cancelled' AND start_at LIKE ? ORDER BY start_at",
        (f"{day}%",),
    )


def active_bookings() -> list[sqlite3.Row]:
    return _all("SELECT * FROM bookings WHERE status='active'")


_FLAGS = {"reminded_24", "reminded_2", "feedback_asked"}


def set_flag(bid: int, flag: str) -> None:
    assert flag in _FLAGS
    _run(f"UPDATE bookings SET {flag}=1 WHERE id=?", (bid,))


def mark_done(bid: int) -> None:
    _run("UPDATE bookings SET status='done' WHERE id=?", (bid,))


def set_rating(bid: int, rating: int) -> None:
    _run("UPDATE bookings SET rating=? WHERE id=?", (rating, bid))


# ---------- вопросы администратору ----------
def add_question(uid: int, text: str) -> int:
    return _run("INSERT INTO questions(user_id, text) VALUES(?,?)", (uid, text))


def mark_answered(qid: int) -> None:
    _run("UPDATE questions SET answered=1 WHERE id=?", (qid,))


# ---------- статистика ----------
def stats() -> dict:
    one = lambda sql: (_one(sql) or {"v": 0})["v"]  # noqa: E731
    return {
        "users": one("SELECT COUNT(*) v FROM users"),
        "active": one("SELECT COUNT(*) v FROM bookings WHERE status='active'"),
        "done": one("SELECT COUNT(*) v FROM bookings WHERE status='done'"),
        "cancelled": one("SELECT COUNT(*) v FROM bookings WHERE status='cancelled'"),
        "rating": one("SELECT ROUND(AVG(rating),1) v FROM bookings WHERE rating IS NOT NULL"),
        "questions": one("SELECT COUNT(*) v FROM questions"),
        "open_questions": one("SELECT COUNT(*) v FROM questions WHERE answered=0"),
    }
