"""简易令牌鉴权。"""
from __future__ import annotations

import hashlib
import hmac
import time
from typing import Annotated

from fastapi import Header, HTTPException

SECRET = b"seedtrial-lab-auth-key"
AuthHeader = Annotated[str | None, Header()]


def _sign(username: str, role: str, exp: int) -> str:
    payload = f"{username}|{role}|{exp}"
    sig = hmac.new(SECRET, payload.encode(), hashlib.sha256).hexdigest()[:24]
    return f"{payload}|{sig}"


def issue_token(username: str, role: str, ttl: int = 86400) -> str:
    return _sign(username, role, int(time.time()) + ttl)


def parse_token(authorization: str | None) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "未登录")
    raw = authorization[7:].strip()
    parts = raw.split("|")
    if len(parts) != 4:
        raise HTTPException(401, "令牌损坏")
    username, role, exp_s, sig = parts
    try:
        exp = int(exp_s)
    except ValueError as e:
        raise HTTPException(401, "令牌损坏") from e
    expect = hmac.new(SECRET, f"{username}|{role}|{exp}".encode(), hashlib.sha256).hexdigest()[:24]
    if not hmac.compare_digest(expect, sig):
        raise HTTPException(401, "令牌无效")
    if exp < int(time.time()):
        raise HTTPException(401, "令牌过期")
    return {"username": username, "role": role}


def require_user(authorization: str | None) -> dict:
    return parse_token(authorization)


def require_dispatcher(authorization: str | None) -> str:
    u = require_user(authorization)
    if u["role"] not in ("dispatcher", "admin"):
        raise HTTPException(403, "需要审定调度权限")
    return u["username"]
