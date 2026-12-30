"""Local administrator provisioning and expiring browser sessions."""
import getpass
import hashlib
import hmac
import os
import secrets
import time

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr
from api import jobs

router = APIRouter(prefix="/api/v1/admin")
COOKIE = "jarai_session"
TTL = 8 * 3600


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64*1024**2)


def provision(username, password):
    if not 1 <= len(username) <= 64 or not 12 <= len(password) <= 256:
        raise ValueError("Use a username of 1–64 characters and password of 12–256 characters")
    salt = secrets.token_bytes(16)
    digest = password_hash(password, salt)
    with jobs.connect() as db:
        db.execute("INSERT OR REPLACE INTO admins VALUES (?,?,?)", (username, salt, digest))
        db.execute("DELETE FROM sessions WHERE username=?", (username,))


def token_hash(token):
    return hashlib.sha256(token.encode()).digest()


def authorize(request: Request):
    expected = os.getenv("JARAI_ADMIN_TOKEN", "")
    header = request.headers.get("authorization", "")
    if len(expected) >= 32 and hmac.compare_digest(header.encode(), ("Bearer "+expected).encode()):
        return "service"
    token = request.cookies.get(COOKIE)
    if token:
        with jobs.connect() as db:
            row = db.execute("SELECT username FROM sessions WHERE digest=? AND expires>?",
                             (token_hash(token), time.time())).fetchone()
        if row:
            if request.method != "GET" and request.headers.get("x-jarai-admin") != "1":
                raise HTTPException(403, "Missing admin request header")
            return row["username"]
    raise HTTPException(401, "Admin authorization required")


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: SecretStr = Field(max_length=256)


@router.post("/login")
def login(body: Credentials, request: Request, response: Response):
    if request.headers.get("x-jarai-admin") != "1":
        raise HTTPException(403, "Missing admin request header")
    with jobs.connect() as db:
        user = db.execute("SELECT * FROM admins WHERE username=?", (body.username,)).fetchone()
        password = body.password.get_secret_value()
        digest = password_hash(password, user["salt"] if user else bytes(16))
        if not user or not hmac.compare_digest(digest, user["digest"]):
            raise HTTPException(401, "Invalid credentials")
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
        db.execute("INSERT INTO sessions VALUES (?,?,?)", (token_hash(token), body.username, time.time()+TTL))
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https", max_age=TTL)
    return {"username": body.username}


@router.post("/logout")
def logout(request: Request, response: Response):
    authorize(request)
    with jobs.connect() as db:
        db.execute("DELETE FROM sessions WHERE digest=?", (token_hash(request.cookies.get(COOKIE, "")),))
    response.delete_cookie(COOKIE)
    return {"logged_out": True}


if __name__ == "__main__":
    username = input("Admin username: ").strip()
    password = getpass.getpass("New password: ")
    if password != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords differ")
    provision(username, password)
