"""Owner login. Run `python -m app.auth` to create the .env values."""
import hashlib
import hmac
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from getpass import getpass

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm

router = APIRouter(prefix="/auth", tags=["auth"])
token_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")
USERNAME = "owner"
MAX_FAILURES, WINDOW_SECONDS = 5, 300
# Kept in memory: resets on restart, which is enough for one server and one owner.
failures: list[float] = []


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt = bytes.fromhex(stored.split(":")[0])
    except ValueError:
        return False
    return hmac.compare_digest(hash_password(password, salt), stored)


@router.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    now = time.monotonic()
    failures[:] = [t for t in failures if now - t < WINDOW_SECONDS]
    if len(failures) >= MAX_FAILURES:
        raise HTTPException(429, "Too many attempts. Wait 5 minutes.")
    stored = os.environ["OWNER_PASSWORD_HASH"]
    if not (verify_password(form.password, stored) and form.username == USERNAME):
        failures.append(now)
        raise HTTPException(401, "Wrong username or password")
    expires = datetime.now(timezone.utc) + timedelta(hours=8)
    token = jwt.encode({"sub": USERNAME, "exp": expires},
                       os.environ["JWT_SECRET"], algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}


def require_owner(token: str = Depends(token_scheme)) -> str:
    try:
        claims = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=["HS256"],
                            options={"require": ["exp", "sub"]})
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Please log in again",
                            headers={"WWW-Authenticate": "Bearer"})
    return claims["sub"]


if __name__ == "__main__":
    print(f"OWNER_PASSWORD_HASH={hash_password(getpass('Choose a password: '))}")
    print(f"JWT_SECRET={secrets.token_hex(32)}")
