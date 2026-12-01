import io
import json
import hashlib
import hmac
import secrets
import time
import re
import os
import sqlite3
import uuid
from contextvars import ContextVar
from contextlib import closing
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from threading import Lock
from urllib.parse import unquote

try:
    if os.getenv('VERCEL'):
        torch = None
    else:
        import torch
except OSError as exc:
    if getattr(exc, "winerror", None) != 4551:
        raise
    torch = None
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from PIL import Image, ImageOps
if torch is not None:
    from transformers import AutoImageProcessor, AutoModelForImageClassification, AutoModelForSequenceClassification, AutoTokenizer
else:
    from cpu_models import score as cpu_score

from article import fetch_article

ROOT = Path(__file__).resolve().parent
if torch is not None:
    torch.set_num_threads(min(4, os.cpu_count() or 1))
app = FastAPI(title="TruthLens")
hosted = bool(os.getenv("VERCEL"))
database_url = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")
hosts = ["localhost", "127.0.0.1"]
if hosted:
    hosts += ["*.vercel.app"] + [h.strip() for h in os.getenv("TRUTHLENS_HOSTS", "").split(",") if h.strip()]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
model_lock = Lock()
workspace_id = ContextVar("workspace_id")
parameter = "%s" if database_url else "?"


def connection():
    if database_url:
        import psycopg
        return psycopg.connect(database_url, connect_timeout=6)
    return sqlite3.connect(ROOT / "history.sqlite3")


schema_lock = Lock()
schema_ready = False


def ensure_schema():
    global schema_ready
    with schema_lock:
        if schema_ready:
            return
        with closing(connection()) as db:
            if database_url:
                db.execute("SELECT pg_advisory_xact_lock(1179565123)")
            db.execute("CREATE TABLE IF NOT EXISTS workspaces (id TEXT PRIMARY KEY)")
            db.execute("CREATE TABLE IF NOT EXISTS reports (id TEXT PRIMARY KEY, workspace TEXT NOT NULL REFERENCES workspaces(id), created TEXT NOT NULL, report TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS accounts (id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, salt TEXT NOT NULL, digest TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS sessions (digest TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id), expires BIGINT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS administrators (account_id TEXT PRIMARY KEY REFERENCES accounts(id))")
            db.commit()
        schema_ready = True


COOKIE = "truthlens_session"
LIFETIME = 7 * 86400


def query(db, sql, args):
    return db.execute(sql.replace("?", parameter), args)


def session_digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=1, max_length=128)


def issue_session(db, user_id, username):
    raw = secrets.token_urlsafe(32)
    now = int(time.time())
    query(db, "DELETE FROM sessions WHERE expires <= ?", (now,))
    query(db, "INSERT INTO sessions VALUES (?,?,?)", (session_digest(raw), user_id, now + LIFETIME))
    db.commit()
    response = JSONResponse({"username": username})
    response.set_cookie(COOKIE, raw, httponly=True, secure=hosted, samesite="strict", max_age=LIFETIME)
    return response


@app.post("/api/auth/register")
def register(creds: Credentials):
    username = creds.username.strip().lower()
    if not re.fullmatch(r"[a-z0-9_.-]{3,32}", username) or len(creds.password) < 10:
        raise HTTPException(422, "Choose a 3-32 character username using letters, digits, dots, dashes or underscores, and a password of at least 10 characters.")
    if hosted and username == "raj07s":
        raise HTTPException(409, "That username is reserved.")
    salt = secrets.token_hex(16)
    uid = str(uuid.uuid4())
    with closing(connection()) as db:
        inserted = query(db, "INSERT INTO accounts VALUES (?,?,?,?) ON CONFLICT (username) DO NOTHING", (uid, username, salt, password_hash(creds.password, salt)))
        if inserted.rowcount != 1:
            raise HTTPException(409, "That username is already taken.")
        return issue_session(db, uid, username)


@app.post("/api/auth/login")
def login(creds: Credentials):
    with closing(connection()) as db:
        row = query(db, "SELECT id,username,salt,digest FROM accounts WHERE username=?", (creds.username.strip().lower(),)).fetchone()
        candidate = password_hash(creds.password, row[2] if row else "00"*16)
        if not row or not hmac.compare_digest(candidate, row[3]):
            raise HTTPException(401, "Incorrect username or password.")
        return issue_session(db, row[0], row[1])


@app.post("/api/auth/logout")
def logout(request: Request):
    with closing(connection()) as db:
        query(db, "DELETE FROM sessions WHERE digest=?", (session_digest(request.cookies.get(COOKIE, "")),))
        db.commit()
    response = JSONResponse({"signedOut": True})
    response.delete_cookie(COOKIE, samesite="strict")
    return response


def lookup(raw):
    with closing(connection()) as db:
        return query(db, "SELECT accounts.id,username FROM accounts JOIN sessions ON accounts.id=sessions.account_id WHERE sessions.digest=? AND expires>?", (session_digest(raw), int(time.time()))).fetchone()


@app.middleware("http")
async def authenticate(request: Request, call_next):
    path = request.url.path
    if not path.startswith("/api/"):
        return await call_next(request)
    if hosted and not database_url:
        return JSONResponse({"detail": "Workspace setup is incomplete. Connect PostgreSQL, set DATABASE_URL in Vercel, and redeploy."}, 503, headers={"Cache-Control":"no-store"})
    if not schema_ready:
        try:
            await run_in_threadpool(ensure_schema)
        except Exception:
            return JSONResponse({"detail":"The workspace database is unavailable. Check its connection and permissions, then retry."}, 503, headers={"Cache-Control":"no-store"})
    origin = request.headers.get("origin")
    if request.method == "POST" and origin and origin != (("https://" + request.headers.get("host", "")) if hosted else str(request.base_url).rstrip("/")):
        return JSONResponse({"detail":"Invalid request origin."}, 403)
    if path in {"/api/auth/login", "/api/auth/register", "/api/auth/logout"}:
        response = await call_next(request)
    else:
        raw = request.cookies.get(COOKIE)
        user = await run_in_threadpool(lookup, raw) if raw else None
        if path == "/api/session":
            response = JSONResponse({"username": user[1] if user else None})
        elif not user:
            response = JSONResponse({"detail":"Sign in to access your workspace."}, 401)
        else:
            token = workspace_id.set(user[0])
            try:
                response = await call_next(request)
            finally:
                workspace_id.reset(token)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/storage")
def storage():
    with closing(connection()) as db:
        admin = bool(query(db, "SELECT 1 FROM administrators WHERE account_id=?", (workspace_id.get(),)).fetchone())
    return {"database": "PostgreSQL" if database_url else "SQLite", "admin":admin, "imageLimitMb":4 if hosted else 8}


@app.get("/api/admin/overview")
def admin_overview():
    with closing(connection()) as db:
        if not query(db, "SELECT 1 FROM administrators WHERE account_id=?", (workspace_id.get(),)).fetchone():
            raise HTTPException(403, "Administrator access required.")
        users = db.execute("""SELECT a.username, COUNT(r.id), MAX(r.created),
            CASE WHEN m.account_id IS NULL THEN 0 ELSE 1 END
            FROM accounts a LEFT JOIN reports r ON a.id=r.workspace
            LEFT JOIN administrators m ON a.id=m.account_id
            GROUP BY a.username, m.account_id ORDER BY a.username""").fetchall()
    return {"accounts": [{"username": u, "reports": n, "lastAnalysis": last, "admin": bool(role)}
                         for u, n, last, role in users]}


@lru_cache(maxsize=2)
def classifier(kind):
    folder = ROOT / "models" / kind
    if kind == "news":
        return AutoTokenizer.from_pretrained(folder), AutoModelForSequenceClassification.from_pretrained(folder).eval()
    return AutoImageProcessor.from_pretrained(folder, use_fast=False), AutoModelForImageClassification.from_pretrained(folder).eval()


def score(kind, content):
    if torch is None:
        with model_lock:
            return cpu_score(kind, content)
    with model_lock, torch.inference_mode():
        processor, model = classifier(kind)
        if kind == "news":
            batch = processor(content, truncation=True, max_length=512, return_tensors="pt")
            index = 0
        else:
            batch = processor(images=content, return_tensors="pt")
            index = 1
        return torch.softmax(model(**batch).logits, dim=-1)[0, index].item()


def save(kind, title, probability, details):
    confidence = max(probability, 1 - probability)
    verdict = "Uncertain" if confidence < 0.7 else (
        ("Likely fake" if kind == "news" else "Likely manipulated") if probability >= 0.5 else "Likely genuine")
    report = dict(id=str(uuid.uuid4()), created=datetime.now(timezone.utc).isoformat(), kind=kind,
                  title=title[:240], verdict=verdict, confidence=round(confidence * 100, 1),
                  risk=round(probability * 100, 1), details=details)
    marks = ",".join([parameter] * 4)
    with closing(connection()) as db:
        owner = workspace_id.get()
        db.execute(f"INSERT INTO workspaces VALUES ({parameter}) ON CONFLICT DO NOTHING", (owner,))
        db.execute(f"INSERT INTO reports VALUES ({marks})", (report["id"], owner, report["created"], json.dumps(report)))
        db.commit()
    return report


class News(BaseModel):
    text: str = Field(default="", max_length=50000)
    url: str = Field(default="", max_length=2048)


@app.post("/api/news")
def news(data: News):
    text = data.text.strip()
    title = text.splitlines()[0][:140] if text else ""
    if data.url:
        try:
            title, text = fetch_article(data.url.strip())
        except Exception as exc:
            raise HTTPException(422, "Could not read this public article. Paste its text to continue.") from exc
    if len(text.split()) < 12:
        raise HTTPException(422, "Add at least 12 words of English article text.")
    probability = score("news", f"<title>{title}<content>{text}<end>")
    return save("news", title, probability, [
        f"Submitted {len(text.split()):,} words. RoBERTa reads up to the first 512 tokens including the headline.",
        f"The model assigned {probability:.1%} to the fake-news class based on learned language patterns.",
        "Check the original source and independent reporting to verify the claim."])


def analyze_pixels(raw, filename):
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.format not in {"JPEG", "PNG", "WEBP"} or image.width * image.height > 20_000_000:
                raise ValueError()
            width, height = image.size
            view = ImageOps.exif_transpose(image).convert("RGB")
    except (ValueError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Choose a readable JPG, PNG or WebP under 20 megapixels.") from exc
    probability = score("image", view)
    return save("image", filename, probability, [
        f"The uploaded image measures {width} × {height} pixels. The vision model processes a 224 × 224 RGB view.",
        f"The model assigned {probability:.1%} to the deepfake class based on learned visual patterns.",
        "Compression, editing and unfamiliar subjects can affect this result. Check the original image and its provenance."])


@app.post("/api/image")
async def analyze_image(request: Request):
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > (4 if hosted else 8) * 1024 * 1024:
            raise HTTPException(413, f"Choose an image up to {4 if hosted else 8} MB.")
        raw.extend(chunk)
    return await run_in_threadpool(analyze_pixels, raw, unquote(request.headers.get("x-filename", "Uploaded image")))


@app.get("/api/history")
def history():
    with closing(connection()) as db:
        rows = db.execute(f"SELECT report FROM reports WHERE workspace={parameter} ORDER BY created DESC", (workspace_id.get(),))
        return [json.loads(row[0]) for row in rows.fetchall()]


app.mount("/", StaticFiles(directory=ROOT / "public", html=True, check_dir=False), name="workspace")
