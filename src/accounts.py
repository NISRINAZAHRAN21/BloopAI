"""Accounts for the local Streamlit edition. The hosted site uses platform sign-in."""
from contextlib import closing
from dataclasses import dataclass
import re
import sqlite3
import time
import uuid
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from .config import STORAGE

ACCOUNTS = STORAGE / "accounts.sqlite3"
hasher = PasswordHasher()
_DUMMY = hasher.hash(uuid.uuid4().hex)
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


@dataclass(frozen=True)
class Account:
    uid: str
    name: str
    email: str = ""

    @property
    def root(self):
        if not re.fullmatch(r"[a-f0-9]{32}", self.uid):
            raise ValueError("ID akun tidak valid.")
        return ACCOUNTS.parent / "users" / self.uid


def _connect():
    ACCOUNTS.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(ACCOUNTS, timeout=10)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS users(
           id TEXT PRIMARY KEY,
           username TEXT UNIQUE NOT NULL,
           email TEXT NOT NULL DEFAULT '',
           name TEXT NOT NULL,
           pwd TEXT NOT NULL,
           failures INTEGER NOT NULL DEFAULT 0,
           blocked_until INTEGER NOT NULL DEFAULT 0)"""
    )
    cols = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "email" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN email TEXT NOT NULL DEFAULT ''")
    return conn


def _normalize_email(email: str) -> str:
    cleaned = (email or "").strip().lower()
    if not (5 <= len(cleaned) <= 120) or not _EMAIL_RE.fullmatch(cleaned):
        raise ValueError("Masukkan alamat email yang valid (contoh: nama@email.com).")
    return cleaned


def register(username, name, password):
    email_key = _normalize_email(username)
    name = " ".join((name or "").split())
    if not 1 <= len(name) <= 40 or not name.isprintable():
        raise ValueError("Isi nama sapaan sampai 40 karakter.")
    if not 15 <= len(password) <= 128 or not password.strip():
        raise ValueError(
            "Gunakan kata sandi 15–128 karakter. Kamu bisa memakai rangkaian beberapa kata."
        )
    user = Account(uuid.uuid4().hex, name, email_key)
    encoded = hasher.hash(password)
    try:
        with closing(_connect()) as db, db:
            db.execute(
                "INSERT INTO users (id,username,email,name,pwd) VALUES (?,?,?,?,?)",
                (user.uid, email_key, email_key, name, encoded),
            )
    except sqlite3.IntegrityError as error:
        raise ValueError("Email ini sudah terdaftar. Gunakan email lain atau masuk.") from error
    return user


def login(username, password):
    email_key = _normalize_email(username)
    now = int(time.time())
    with closing(_connect()) as db:
        row = db.execute(
            "SELECT id,name,pwd,blocked_until,email FROM users WHERE username=? OR LOWER(email)=?",
            (email_key, email_key),
        ).fetchone()
        if row and row[3] > now:
            raise ValueError("Terlalu banyak percobaan. Coba lagi dalam beberapa menit.")
        try:
            verified = hasher.verify(row[2] if row else _DUMMY, password)
        except VerificationError:
            verified = False
        with db:
            if row and verified:
                stored_email = (row[4] or email_key).strip()
                if not row[4]:
                    db.execute("UPDATE users SET email=? WHERE id=?", (stored_email, row[0]))
                db.execute("UPDATE users SET failures=0,blocked_until=0 WHERE id=?", (row[0],))
                return Account(row[0], row[1], stored_email)
            if row:
                db.execute(
                    """UPDATE users SET blocked_until=CASE WHEN failures>=4 THEN ? ELSE 0 END,
                       failures=(failures+1)%5 WHERE id=?""",
                    (now + 180, row[0]),
                )
    raise ValueError("Email atau kata sandi tidak cocok.")
