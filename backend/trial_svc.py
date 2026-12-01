"""试验季与品种入试。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from auth import AuthHeader, require_dispatcher, require_user
from db import connect, now_iso, write_audit
from models import season_label

router = APIRouter(tags=["trial"])


class SeasonIn(BaseModel):
    code: str = Field(min_length=4, max_length=32)
    crop: str
    region: str
    year: int = Field(ge=2000, le=2100)


class EntryIn(BaseModel):
    season_id: int
    variety_id: int
    entry_role: str = "candidate"


@router.get("/api/trials/seasons")
def list_seasons(authorization: AuthHeader):
    require_user(authorization)
    with connect() as conn:
        rows = conn.execute(
            """SELECT ts.*,
                      (SELECT COUNT(*) FROM trial_entries te WHERE te.season_id=ts.id) AS entry_count,
                      (SELECT COUNT(*) FROM field_plots fp WHERE fp.season_id=ts.id) AS plot_count
               FROM trial_seasons ts ORDER BY ts.year DESC, ts.id DESC"""
        ).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        d["label"] = season_label(d["year"], d["crop"], d["region"])
        items.append(d)
    return {"items": items}


@router.post("/api/trials/seasons")
def create_season(body: SeasonIn, authorization: AuthHeader):
    user = require_dispatcher(authorization)
    with connect() as conn:
        if conn.execute("SELECT id FROM trial_seasons WHERE code=?", (body.code,)).fetchone():
            raise HTTPException(409, "试验季编号已存在")
        cur = conn.execute(
            """INSERT INTO trial_seasons(code,crop,region,year,status,created_at)
               VALUES (?,?,?,?,?,?)""",
            (body.code, body.crop, body.region, body.year, "open", now_iso()),
        )
        write_audit(conn, user, "开试验季", body.code, {"crop": body.crop})
        conn.commit()
    return {"id": cur.lastrowid, "code": body.code}


@router.get("/api/trials/varieties")
def list_varieties(authorization: AuthHeader, crop: str | None = None):
    require_user(authorization)
    with connect() as conn:
        if crop:
            rows = conn.execute("SELECT * FROM varieties WHERE crop=? ORDER BY id", (crop,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM varieties ORDER BY crop, id").fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/api/trials/entries")
def add_entry(body: EntryIn, authorization: AuthHeader):
    user = require_dispatcher(authorization)
    with connect() as conn:
        season = conn.execute("SELECT * FROM trial_seasons WHERE id=?", (body.season_id,)).fetchone()
        if not season:
            raise HTTPException(404, "试验季不存在")
        if season["status"] != "open":
            raise HTTPException(409, "试验季已关闭，禁止入试")
        variety = conn.execute("SELECT * FROM varieties WHERE id=?", (body.variety_id,)).fetchone()
        if not variety:
            raise HTTPException(404, "品种不存在")
        if variety["crop"] != season["crop"]:
            raise HTTPException(400, "品种作物与试验季不一致")
        try:
            cur = conn.execute(
                """INSERT INTO trial_entries(season_id,variety_id,entry_role,created_at)
                   VALUES (?,?,?,?)""",
                (body.season_id, body.variety_id, body.entry_role, now_iso()),
            )
        except Exception as e:
            raise HTTPException(409, "该品种已在本季入试") from e
        write_audit(conn, user, "品种入试", f"season:{body.season_id}", {"variety_id": body.variety_id})
        conn.commit()
    return {"id": cur.lastrowid}


@router.get("/api/trials/seasons/{season_id}/entries")
def list_entries(season_id: int, authorization: AuthHeader):
    require_user(authorization)
    with connect() as conn:
        rows = conn.execute(
            """SELECT te.*, v.code AS variety_code, v.name AS variety_name, v.breeder
               FROM trial_entries te JOIN varieties v ON v.id=te.variety_id
               WHERE te.season_id=? ORDER BY te.id""",
            (season_id,),
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/api/trials/seasons/{season_id}/close")
def close_season(season_id: int, authorization: AuthHeader):
    user = require_dispatcher(authorization)
    with connect() as conn:
        row = conn.execute("SELECT * FROM trial_seasons WHERE id=?", (season_id,)).fetchone()
        if not row:
            raise HTTPException(404, "试验季不存在")
        if row["status"] == "closed":
            raise HTTPException(409, "试验季已关闭")
        conn.execute("UPDATE trial_seasons SET status='closed' WHERE id=?", (season_id,))
        write_audit(conn, user, "关闭试验季", row["code"], {})
        conn.commit()
    return {"id": season_id, "status": "closed"}
