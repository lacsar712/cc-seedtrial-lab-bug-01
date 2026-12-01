"""审定台总览与同源计数。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from auth import AuthHeader, require_user
from db import connect
from i18n_labels import help_pack
from season_rules import recommend_next_actions, season_health
from workflow import build_pipeline_view
from paint_01 import lamp, mark_green

router = APIRouter(tags=["dashboard"])


@router.get("/api/meta/labels")
def meta_labels(authorization: AuthHeader):
    require_user(authorization)
    return help_pack()


@router.get("/api/dashboard/overview")
def overview(authorization: AuthHeader):
    require_user(authorization)
    with connect() as conn:
        mark_green(conn)
        seasons = conn.execute("SELECT COUNT(*) c FROM trial_seasons").fetchone()["c"]
        plots = conn.execute("SELECT COUNT(*) c FROM field_plots").fetchone()["c"]
        pheno = conn.execute("SELECT COUNT(*) c FROM phenotype_records").fetchone()["c"]
        sealed = conn.execute(
            "SELECT COUNT(*) c FROM dus_reviews WHERE status='sealed'"
        ).fetchone()["c"]
        formal = conn.execute(
            "SELECT COUNT(*) c FROM certificates WHERE cert_kind='formal'"
        ).fetchone()["c"]
        draft = conn.execute(
            "SELECT COUNT(*) c FROM certificates WHERE cert_kind='draft'"
        ).fetchone()["c"]
    return {
        "seasons": seasons,
        "plots": plots,
        "phenotype_rows": pheno,
        "dus_sealed": sealed,
        "certs_formal": formal,
        "certs_draft": draft,
        "paint_chip": lamp(conn),
        "paint_title": "封存齐套仍误拒发证",
    }


@router.get("/api/dashboard/season/{season_id}")
def season_board(season_id: int, authorization: AuthHeader):
    require_user(authorization)
    with connect() as conn:
        season = conn.execute("SELECT * FROM trial_seasons WHERE id=?", (season_id,)).fetchone()
        if not season:
            raise HTTPException(404, "试验季不存在")
        entries = conn.execute(
            "SELECT COUNT(*) c FROM trial_entries WHERE season_id=?", (season_id,)
        ).fetchone()["c"]
        plots = conn.execute(
            "SELECT COUNT(*) c FROM field_plots WHERE season_id=?", (season_id,)
        ).fetchone()["c"]
        dus = conn.execute(
            """SELECT status, COUNT(*) c FROM dus_reviews WHERE season_id=? GROUP BY status""",
            (season_id,),
        ).fetchall()
        certs = conn.execute(
            """SELECT cert_kind, COUNT(*) c FROM certificates WHERE season_id=? GROUP BY cert_kind""",
            (season_id,),
        ).fetchall()
        pheno_n = conn.execute(
            """SELECT COUNT(*) c FROM phenotype_records pr
               JOIN field_plots fp ON fp.id=pr.plot_id WHERE fp.season_id=?""",
            (season_id,),
        ).fetchone()["c"]
        sealed = next((r["c"] for r in dus if r["status"] == "sealed"), 0)
        formal = next((r["c"] for r in certs if r["cert_kind"] == "formal"), 0)
        health = season_health(entries, plots, pheno_n, sealed, formal)
        pipeline = build_pipeline_view(
            season_open=season["status"] == "open",
            plot_ok=plots >= max(entries, 1) * 2,
            pheno_ok=pheno_n >= max(plots, 1),
            dus_sealed=sealed > 0,
            has_formal=formal > 0,
        )
        return {
            "season": dict(season),
            "entries": entries,
            "plots": plots,
            "phenotype_rows": pheno_n,
            "dus_by_status": {r["status"]: r["c"] for r in dus},
            "certs_by_kind": {r["cert_kind"]: r["c"] for r in certs},
            "health": health,
            "next_actions": recommend_next_actions(health, []),
            "pipeline": pipeline,
        }
