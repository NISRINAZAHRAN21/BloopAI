"""Accounts for the local Streamlit edition. The hosted site uses platform sign-in."""
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3
import time
import uuid
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from .config import STORAGE

ACCOUNTS=STORAGE/"accounts.sqlite3"
hasher=PasswordHasher()
_DUMMY=hasher.hash(uuid.uuid4().hex)

@dataclass(frozen=True)
class Account:
    uid: str
    name: str

    @property
    def root(self):
        if not re.fullmatch(r"[a-f0-9]{32}",self.uid):
            raise ValueError("ID akun tidak valid.")
        return ACCOUNTS.parent/"users"/self.uid

def _connect():
    ACCOUNTS.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(ACCOUNTS,timeout=10)
    conn.execute("""CREATE TABLE IF NOT EXISTS users(
       id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, name TEXT NOT NULL, pwd TEXT NOT NULL,
       failures INTEGER NOT NULL DEFAULT 0, blocked_until INTEGER NOT NULL DEFAULT 0)""")
    return conn

def register(username,name,password):
    key=username.strip().lower()
    name=" ".join(name.split())
    if not re.fullmatch(r"[a-z0-9_.-]{3,32}",key):
        raise ValueError("Pakai 3–32 huruf, angka, titik, garis bawah, atau tanda hubung untuk nama pengguna.")
    if not 1<=len(name)<=40 or not name.isprintable():
        raise ValueError("Isi nama sapaan sampai 40 karakter.")
    if not 15<=len(password)<=128 or not password.strip():
        raise ValueError("Gunakan kata sandi 15–128 karakter. Kamu bisa memakai rangkaian beberapa kata.")
    user=Account(uuid.uuid4().hex,name)
    encoded=hasher.hash(password)
    try:
        with closing(_connect()) as db, db:
            db.execute("INSERT INTO users (id,username,name,pwd) VALUES (?,?,?,?)",(user.uid,key,name,encoded))
    except sqlite3.IntegrityError as error:
        raise ValueError("Nama pengguna tidak tersedia. Pilih nama lain.") from error
    return user

def login(username,password):
    key=username.strip().lower()
    now=int(time.time())
    with closing(_connect()) as db:
        row=db.execute("SELECT id,name,pwd,blocked_until FROM users WHERE username=?",(key,)).fetchone()
        if row and row[3]>now:
            raise ValueError("Terlalu banyak percobaan. Coba lagi dalam beberapa menit.")
        try:
            verified=hasher.verify(row[2] if row else _DUMMY,password)
        except VerificationError:
            verified=False
        with db:
            if row and verified:
                db.execute("UPDATE users SET failures=0,blocked_until=0 WHERE id=?",(row[0],))
                return Account(row[0],row[1])
            if row:
                db.execute("""UPDATE users SET blocked_until=CASE WHEN failures>=4 THEN ? ELSE 0 END,
                              failures=(failures+1)%5 WHERE id=?""",(now+180,row[0]))
    raise ValueError("Nama pengguna atau kata sandi tidak cocok.")
