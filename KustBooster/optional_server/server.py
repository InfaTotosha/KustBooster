"""Сервер аккаунтов KustBooster (FastAPI + SQLite).

Запуск:  uvicorn server:app --host 127.0.0.1 --port 8000
В интернете держи его ЗА HTTPS (Caddy или nginx), см. README.
"""
import hashlib
import hmac
import os
import secrets
import smtplib
import sqlite3
import time
from contextlib import contextmanager
from email.message import EmailMessage
from typing import Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field

DB = os.environ.get("KB_DB", "kustbooster.db")
SESSION_DAYS, CODE_TTL = 90, 900
ph = PasswordHasher()
DUMMY = ph.hash("dummy-password")  # чтобы вход с неизвестной почтой занимал столько же времени
COMMON = {"password", "12345678", "123456789", "qwerty123", "password1", "11111111", "qwertyuiop"}

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(RequestValidationError)
async def bad_input(request, exc):
    return JSONResponse({"detail": "invalid_input"}, status_code=422)


# ---------- база ----------
@contextmanager
def tx():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c
        c.commit()
    finally:
        c.close()


with tx() as _c:
    _c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, nick TEXT NOT NULL,
        pw TEXT NOT NULL, verified INTEGER NOT NULL DEFAULT 0, created REAL);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created REAL);
    CREATE TABLE IF NOT EXISTS codes(id INTEGER PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        purpose TEXT, code TEXT, new_email TEXT, expires REAL, tries INTEGER NOT NULL DEFAULT 0);
    """)


# ---------- вспомогательное ----------
def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def check_pw(hashed, pw):
    try:
        return ph.verify(hashed, pw)
    except (VerificationError, InvalidHashError):
        return False


def strong(pw):
    classes = sum([any(c.islower() for c in pw), any(c.isupper() for c in pw),
                   any(c.isdigit() for c in pw), any(not c.isalnum() for c in pw)])
    return len(pw) >= 8 and (classes >= 2 or len(pw) >= 14) and pw.lower() not in COMMON


HITS = {}


def throttle(key, limit, window):
    now = time.time()
    h = [t for t in HITS.get(key, []) if now - t < window]
    if len(h) >= limit:
        HITS[key] = h
        raise HTTPException(429, "too_many")
    h.append(now)
    HITS[key] = h


def ip(req):
    if os.environ.get("KB_TRUST_PROXY") == "1":
        fwd = req.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if fwd:
            return fwd
    return req.client.host if req.client else "?"


def send_mail(to, subject, body):
    host = os.environ.get("KB_SMTP_HOST")
    if not host:  # режим разработки: код печатается в консоль сервера
        print(f"[DEV MAIL] to={to} | {subject} | {body}", flush=True)
        return
    user, pw = os.environ.get("KB_SMTP_USER", ""), os.environ.get("KB_SMTP_PASS", "")
    port = int(os.environ.get("KB_SMTP_PORT", "587"))
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = os.environ.get("KB_SMTP_FROM", user), to, subject
    m.set_content(body)
    try:
        if port == 465:
            s = smtplib.SMTP_SSL(host, port, timeout=15)
        else:
            s = smtplib.SMTP(host, port, timeout=15)
            s.starttls()
        with s:
            if user:
                s.login(user, pw)
            s.send_message(m)
    except Exception as e:
        print("mail error:", e, flush=True)


def issue(c, uid, purpose, new_email=None):
    code = "%06d" % secrets.randbelow(10**6)
    c.execute("DELETE FROM codes WHERE user_id=? AND purpose=?", (uid, purpose))
    c.execute("INSERT INTO codes(user_id,purpose,code,new_email,expires) VALUES(?,?,?,?,?)",
              (uid, purpose, sha(code), new_email, time.time() + CODE_TTL))
    return code


def consume(c, uid, purpose, code):
    r = c.execute("SELECT * FROM codes WHERE user_id=? AND purpose=?", (uid, purpose)).fetchone()
    if not r or r["expires"] < time.time() or r["tries"] >= 5:
        raise HTTPException(400, "bad_code")
    if not hmac.compare_digest(r["code"], sha(code)):
        c.execute("UPDATE codes SET tries=tries+1 WHERE id=?", (r["id"],))
        c.commit()
        raise HTTPException(400, "bad_code")
    c.execute("DELETE FROM codes WHERE id=?", (r["id"],))
    return r


def user_by_email(c, email):
    return c.execute("SELECT * FROM users WHERE email=?", (email.lower(),)).fetchone()


def new_session(c, uid):
    tok = secrets.token_urlsafe(32)
    c.execute("INSERT INTO sessions(token,user_id,created) VALUES(?,?,?)", (sha(tok), uid, time.time()))
    return tok


def current(c, authorization):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "unauthorized")
    row = c.execute("""SELECT u.*, s.token AS tok, s.created AS sc FROM sessions s
                       JOIN users u ON u.id=s.user_id WHERE s.token=?""",
                    (sha(authorization[7:].strip()),)).fetchone()
    if not row or time.time() - row["sc"] > SESSION_DAYS * 86400:
        raise HTTPException(401, "unauthorized")
    return row


def pub(u):
    return {"nick": u["nick"], "email": u["email"], "verified": bool(u["verified"])}


# ---------- модели ----------
PW = Field(max_length=128)
NEWPW = Field(min_length=8, max_length=128)
CODE = Field(min_length=6, max_length=6)


class Reg(BaseModel):
    email: EmailStr
    nick: str = Field(min_length=2, max_length=24)
    password: str = NEWPW


class Login(BaseModel):
    email: EmailStr
    password: str = PW


class OnlyEmail(BaseModel):
    email: EmailStr


class Verify(BaseModel):
    email: EmailStr
    code: str = CODE


class ChPw(BaseModel):
    current_password: str = PW
    new_password: str = NEWPW


class ChEmail(BaseModel):
    password: str = PW
    new_email: EmailStr


class OnlyCode(BaseModel):
    code: str = CODE


class Reset(BaseModel):
    email: EmailStr
    code: str = CODE
    new_password: str = NEWPW


class OnlyPw(BaseModel):
    password: str = PW


# ---------- эндпоинты ----------
@app.post("/register")
def register(b: Reg, req: Request):
    throttle("reg|" + ip(req), 10, 3600)
    if not strong(b.password):
        raise HTTPException(400, "weak_password")
    em = b.email.lower()
    with tx() as c:
        if user_by_email(c, em):
            raise HTTPException(409, "email_taken")
        cur = c.execute("INSERT INTO users(email,nick,pw,verified,created) VALUES(?,?,?,0,?)",
                        (em, b.nick.strip(), ph.hash(b.password), time.time()))
        code = issue(c, cur.lastrowid, "verify")
    send_mail(em, "KustBooster: код подтверждения", f"Ваш код: {code}\nОн действует 15 минут.")
    return {"ok": True}


@app.post("/resend")
def resend(b: OnlyEmail, req: Request):
    em = b.email.lower()
    throttle("send|" + em, 5, 3600)
    throttle("sendip|" + ip(req), 20, 3600)
    with tx() as c:
        u = user_by_email(c, em)
        code = issue(c, u["id"], "verify") if u and not u["verified"] else None
    if code:
        send_mail(em, "KustBooster: код подтверждения", f"Ваш код: {code}\nОн действует 15 минут.")
    return {"ok": True}


@app.post("/verify")
def verify(b: Verify, req: Request):
    throttle("ver|" + ip(req), 30, 3600)
    with tx() as c:
        u = user_by_email(c, b.email)
        if not u:
            raise HTTPException(400, "bad_code")
        consume(c, u["id"], "verify", b.code)
        c.execute("UPDATE users SET verified=1 WHERE id=?", (u["id"],))
    return {"ok": True}


@app.post("/login")
def login(b: Login, req: Request):
    em = b.email.lower()
    throttle(f"login|{ip(req)}|{em}", 8, 900)
    throttle(f"loginE|{em}", 30, 3600)
    with tx() as c:
        u = user_by_email(c, em)
        ok = check_pw(u["pw"] if u else DUMMY, b.password)
        if not u or not ok:
            raise HTTPException(401, "invalid_credentials")
        if not u["verified"]:
            raise HTTPException(403, "email_not_verified")
        if ph.check_needs_rehash(u["pw"]):
            c.execute("UPDATE users SET pw=? WHERE id=?", (ph.hash(b.password), u["id"]))
        tok = new_session(c, u["id"])
    return {"token": tok, "user": pub(u)}


@app.get("/me")
def me(authorization: Optional[str] = Header(None)):
    with tx() as c:
        return pub(current(c, authorization))


@app.post("/logout")
def logout(authorization: Optional[str] = Header(None)):
    with tx() as c:
        u = current(c, authorization)
        c.execute("DELETE FROM sessions WHERE token=?", (u["tok"],))
    return {"ok": True}


@app.post("/change-password")
def change_password(b: ChPw, authorization: Optional[str] = Header(None)):
    with tx() as c:
        u = current(c, authorization)
        throttle(f"chpw|{u['id']}", 10, 3600)
        if not check_pw(u["pw"], b.current_password):
            raise HTTPException(401, "invalid_credentials")
        if not strong(b.new_password):
            raise HTTPException(400, "weak_password")
        c.execute("UPDATE users SET pw=? WHERE id=?", (ph.hash(b.new_password), u["id"]))
        c.execute("DELETE FROM sessions WHERE user_id=? AND token<>?", (u["id"], u["tok"]))
    return {"ok": True}


@app.post("/change-email")
def change_email(b: ChEmail, authorization: Optional[str] = Header(None)):
    new = b.new_email.lower()
    with tx() as c:
        u = current(c, authorization)
        throttle(f"chem|{u['id']}", 10, 3600)
        if not check_pw(u["pw"], b.password):
            raise HTTPException(401, "invalid_credentials")
        if user_by_email(c, new):
            raise HTTPException(409, "email_taken")
        code = issue(c, u["id"], "email", new)
    send_mail(new, "KustBooster: подтверждение новой почты", f"Ваш код: {code}\nОн действует 15 минут.")
    return {"ok": True}


@app.post("/confirm-email")
def confirm_email(b: OnlyCode, authorization: Optional[str] = Header(None)):
    with tx() as c:
        u = current(c, authorization)
        r = consume(c, u["id"], "email", b.code)
        if user_by_email(c, r["new_email"]):
            raise HTTPException(409, "email_taken")
        c.execute("UPDATE users SET email=?, verified=1 WHERE id=?", (r["new_email"], u["id"]))
    return {"ok": True}


@app.post("/forgot")
def forgot(b: OnlyEmail, req: Request):
    em = b.email.lower()
    throttle("forgot|" + em, 5, 3600)
    throttle("forgotip|" + ip(req), 20, 3600)
    with tx() as c:
        u = user_by_email(c, em)
        code = issue(c, u["id"], "reset") if u else None
    if code:
        send_mail(em, "KustBooster: сброс пароля", f"Код для сброса пароля: {code}\nОн действует 15 минут.")
    return {"ok": True}  # всегда одинаковый ответ, чтобы нельзя было узнать, есть ли такая почта


@app.post("/reset")
def reset(b: Reset, req: Request):
    throttle("reset|" + ip(req), 30, 3600)
    if not strong(b.new_password):
        raise HTTPException(400, "weak_password")
    with tx() as c:
        u = user_by_email(c, b.email)
        if not u:
            raise HTTPException(400, "bad_code")
        consume(c, u["id"], "reset", b.code)
        c.execute("UPDATE users SET pw=?, verified=1 WHERE id=?", (ph.hash(b.new_password), u["id"]))
        c.execute("DELETE FROM sessions WHERE user_id=?", (u["id"],))
    return {"ok": True}


@app.post("/delete-account")
def delete_account(b: OnlyPw, authorization: Optional[str] = Header(None)):
    with tx() as c:
        u = current(c, authorization)
        throttle(f"del|{u['id']}", 5, 3600)
        if not check_pw(u["pw"], b.password):
            raise HTTPException(401, "invalid_credentials")
        c.execute("DELETE FROM users WHERE id=?", (u["id"],))
    return {"ok": True}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
