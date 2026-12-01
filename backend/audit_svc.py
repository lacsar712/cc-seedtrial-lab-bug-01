"""审计与变更历史。"""
from __future__ import annotations

from fastapi import APIRouter, Query

from auth import AuthHeader, require_user
from db import connect

router = APIRouter(tags=["audit"])


@router.get("/api/audit/logs")
def audit_logs(
    authorization: AuthHeader,
    limit: int = Query(80, ge=1, le=300),
    action: str | None = None,
):
    require_user(authorization)
    clauses = ["1=1"]
    params: list = []
    if action:
        clauses.append("action=?")
        params.append(action)
    sql = "SELECT * FROM audit_logs WHERE " + " AND ".join(clauses) + " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/api/audit/history")
def change_history(authorization: AuthHeader, table: str | None = None, limit: int = 80):
    require_user(authorization)
    with connect() as conn:
        if table:
            rows = conn.execute(
                "SELECT * FROM change_history WHERE table_name=? ORDER BY id DESC LIMIT ?",
                (table, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM change_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
    return {"items": [dict(r) for r in rows]}
