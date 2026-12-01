"""田间小区布设。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from auth import AuthHeader, require_dispatcher, require_user
from db import connect, now_iso, write_audit

router = APIRouter(tags=["plot"])


class PlotIn(BaseModel):
    season_id: int
    entry_id: int
    plot_code: str = Field(min_length=2, max_length=24)
    replicate_no: int = Field(ge=1, le=12)
    plot_role: str = "candidate"
    area_m2: float = Field(gt=0, le=500)


class PlotBatchIn(BaseModel):
    season_id: int
    entry_id: int
    prefix: str
    replicates: int = Field(ge=1, le=6)
    plot_role: str = "candidate"
    area_m2: float = 20.0


@router.get("/api/plots")
def list_plots(authorization: AuthHeader, season_id: int | None = None):
    require_user(authorization)
    with connect() as conn:
        if season_id:
            rows = conn.execute(
                """SELECT fp.*, v.code AS variety_code, v.name AS variety_name, te.entry_role
                   FROM field_plots fp
                   JOIN trial_entries te ON te.id=fp.entry_id
                   JOIN varieties v ON v.id=te.variety_id
                   WHERE fp.season_id=? ORDER BY fp.plot_code""",
                (season_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT fp.*, v.code AS variety_code, v.name AS variety_name, te.entry_role
                   FROM field_plots fp
                   JOIN trial_entries te ON te.id=fp.entry_id
                   JOIN varieties v ON v.id=te.variety_id
                   ORDER BY fp.season_id, fp.plot_code LIMIT 300"""
            ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/api/plots")
def create_plot(body: PlotIn, authorization: AuthHeader):
    user = require_dispatcher(authorization)
    with connect() as conn:
        entry = conn.execute("SELECT * FROM trial_entries WHERE id=?", (body.entry_id,)).fetchone()
        if not entry or entry["season_id"] != body.season_id:
            raise HTTPException(400, "入试行与试验季不匹配")
        season = conn.execute("SELECT status FROM trial_seasons WHERE id=?", (body.season_id,)).fetchone()
        if not season or season["status"] != "open":
            raise HTTPException(409, "试验季不可布设小区")
        try:
            cur = conn.execute(
                """INSERT INTO field_plots(season_id,entry_id,plot_code,replicate_no,plot_role,area_m2)
                   VALUES (?,?,?,?,?,?)""",
                (body.season_id, body.entry_id, body.plot_code, body.replicate_no, body.plot_role, body.area_m2),
            )
        except Exception as e:
            raise HTTPException(409, "小区编号冲突") from e
        write_audit(conn, user, "布设小区", body.plot_code, {"rep": body.replicate_no})
        conn.commit()
    return {"id": cur.lastrowid, "plot_code": body.plot_code}


@router.post("/api/plots/batch")
def batch_plots(body: PlotBatchIn, authorization: AuthHeader):
    user = require_dispatcher(authorization)
    created = []
    with connect() as conn:
        entry = conn.execute("SELECT * FROM trial_entries WHERE id=?", (body.entry_id,)).fetchone()
        if not entry or entry["season_id"] != body.season_id:
            raise HTTPException(400, "入试行与试验季不匹配")
        for i in range(1, body.replicates + 1):
            code = f"{body.prefix}-{i:02d}"
            cur = conn.execute(
                """INSERT INTO field_plots(season_id,entry_id,plot_code,replicate_no,plot_role,area_m2)
                   VALUES (?,?,?,?,?,?)""",
                (body.season_id, body.entry_id, code, i, body.plot_role, body.area_m2),
            )
            created.append({"id": cur.lastrowid, "plot_code": code})
        write_audit(conn, user, "批量布设小区", body.prefix, {"n": len(created)})
        conn.commit()
    return {"created": created}


@router.get("/api/plots/{plot_id}/summary")
def plot_summary(plot_id: int, authorization: AuthHeader):
    require_user(authorization)
    with connect() as conn:
        plot = conn.execute(
            """SELECT fp.*, v.code AS variety_code, v.name AS variety_name
               FROM field_plots fp
               JOIN trial_entries te ON te.id=fp.entry_id
               JOIN varieties v ON v.id=te.variety_id
               WHERE fp.id=?""",
            (plot_id,),
        ).fetchone()
        if not plot:
            raise HTTPException(404, "小区不存在")
        pheno = conn.execute(
            """SELECT trait_code, AVG(value_num) avg_v, COUNT(*) n
               FROM phenotype_records WHERE plot_id=? GROUP BY trait_code""",
            (plot_id,),
        ).fetchall()
    return {"plot": dict(plot), "traits": [dict(r) for r in pheno]}
