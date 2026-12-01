"""田间本册：入试—小区—性状—DUS—证书链路的可读汇总。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from auth import AuthHeader, require_user
from db import connect
from models import TRAIT_CODES, DUS_PILLARS
from season_rules import MIN_REPLICATES, missing_core_traits
from variety_math import mean, coefficient_of_variation, describe_yield

router = APIRouter(tags=["fieldbook"])


def _variety_rows(conn, season_id: int) -> list[dict]:
    entries = conn.execute(
        """SELECT te.id AS entry_id, te.entry_role, v.id AS variety_id, v.code, v.name, v.crop
           FROM trial_entries te JOIN varieties v ON v.id=te.variety_id
           WHERE te.season_id=? ORDER BY te.entry_role, v.code""",
        (season_id,),
    ).fetchall()
    out = []
    for e in entries:
        plots = conn.execute(
            """SELECT COUNT(*) c, COUNT(DISTINCT replicate_no) reps
               FROM field_plots WHERE season_id=? AND entry_id=?""",
            (season_id, e["entry_id"]),
        ).fetchone()
        pheno = conn.execute(
            """SELECT COUNT(*) c, COUNT(DISTINCT pr.trait_code) kinds
               FROM phenotype_records pr
               JOIN field_plots fp ON fp.id=pr.plot_id
               WHERE fp.season_id=? AND fp.entry_id=?""",
            (season_id, e["entry_id"]),
        ).fetchone()
        codes = {
            r["trait_code"]
            for r in conn.execute(
                """SELECT DISTINCT pr.trait_code FROM phenotype_records pr
                   JOIN field_plots fp ON fp.id=pr.plot_id
                   WHERE fp.season_id=? AND fp.entry_id=?""",
                (season_id, e["entry_id"]),
            ).fetchall()
        }
        dus = conn.execute(
            """SELECT id, status, specificity, uniformity, stability, sealed_at
               FROM dus_reviews WHERE season_id=? AND variety_id=?""",
            (season_id, e["variety_id"]),
        ).fetchone()
        certs = conn.execute(
            """SELECT cert_kind, COUNT(*) c FROM certificates
               WHERE season_id=? AND variety_id=? GROUP BY cert_kind""",
            (season_id, e["variety_id"]),
        ).fetchall()
        yield_vals = [
            float(r["value_num"])
            for r in conn.execute(
                """SELECT pr.value_num FROM phenotype_records pr
                   JOIN field_plots fp ON fp.id=pr.plot_id
                   WHERE fp.season_id=? AND fp.entry_id=? AND pr.trait_code='T-YL'""",
                (season_id, e["entry_id"]),
            ).fetchall()
        ]
        ym = mean(yield_vals)
        out.append(
            {
                "entry_id": e["entry_id"],
                "entry_role": e["entry_role"],
                "variety_id": e["variety_id"],
                "variety_code": e["code"],
                "variety_name": e["name"],
                "crop": e["crop"],
                "plot_count": plots["c"],
                "replicate_groups": plots["reps"],
                "replicate_ok": plots["reps"] >= MIN_REPLICATES,
                "phenotype_rows": pheno["c"],
                "trait_kinds": pheno["kinds"],
                "missing_traits": missing_core_traits(codes),
                "dus": dict(dus) if dus else None,
                "certs": {r["cert_kind"]: r["c"] for r in certs},
                "yield_mean": None if ym is None else round(ym, 2),
                "yield_cv": None
                if coefficient_of_variation(yield_vals) is None
                else round(coefficient_of_variation(yield_vals), 4),
                "yield_band": describe_yield(ym) if ym is not None else "无产量",
            }
        )
    return out


@router.get("/api/fieldbook/season/{season_id}")
def season_fieldbook(season_id: int, authorization: AuthHeader):
    require_user(authorization)
    with connect() as conn:
        season = conn.execute("SELECT * FROM trial_seasons WHERE id=?", (season_id,)).fetchone()
        if not season:
            raise HTTPException(404, "试验季不存在")
        rows = _variety_rows(conn, season_id)
        sealed = sum(1 for r in rows if r["dus"] and r["dus"]["status"] == "sealed")
        formal = sum(1 for r in rows if r["certs"].get("formal"))
        draft = sum(1 for r in rows if r["certs"].get("draft"))
        weak_reps = [r["variety_code"] for r in rows if not r["replicate_ok"] and r["entry_role"] == "candidate"]
        missing = [r["variety_code"] for r in rows if r["missing_traits"] and r["entry_role"] == "candidate"]
    return {
        "season": dict(season),
        "rows": rows,
        "summary": {
            "varieties": len(rows),
            "dus_sealed": sealed,
            "formal_certs": formal,
            "draft_certs": draft,
            "weak_replicate_codes": weak_reps,
            "missing_trait_codes": missing,
            "required_traits": list(TRAIT_CODES),
            "dus_pillars": list(DUS_PILLARS),
        },
        "hints": _hints(weak_reps, missing, sealed, formal),
    }


def _hints(weak_reps: list[str], missing: list[str], sealed: int, formal: int) -> list[str]:
    out = []
    if weak_reps:
        out.append("以下品种重复小区不足：" + "、".join(weak_reps[:8]))
    if missing:
        out.append("以下品种核心性状未齐：" + "、".join(missing[:8]))
    if sealed == 0:
        out.append("本季尚无封存 DUS，正式证应保持零增")
    if sealed and formal == 0:
        out.append("已有封存 DUS，可推进正式审定证或影子升正")
    if sealed and formal:
        out.append("封存与正式证均有读点，注意草案双影是否已消")
    return out or ["田间本册齐套，维持观察"]


@router.get("/api/fieldbook/ready_queue")
def ready_queue(authorization: AuthHeader, season_id: int | None = None):
    """可发证候选：已封存 DUS 且尚无正式证。"""
    require_user(authorization)
    with connect() as conn:
        seasons = []
        if season_id:
            seasons = [conn.execute("SELECT * FROM trial_seasons WHERE id=?", (season_id,)).fetchone()]
            if not seasons[0]:
                raise HTTPException(404, "试验季不存在")
        else:
            seasons = conn.execute(
                "SELECT * FROM trial_seasons WHERE status='open' ORDER BY id DESC"
            ).fetchall()
        queue = []
        for s in seasons:
            if not s:
                continue
            for row in _variety_rows(conn, s["id"]):
                if row["entry_role"] != "candidate":
                    continue
                dus = row["dus"]
                if not dus or dus["status"] != "sealed":
                    continue
                if row["certs"].get("formal"):
                    continue
                queue.append(
                    {
                        "season_id": s["id"],
                        "season_code": s["code"],
                        "variety_id": row["variety_id"],
                        "variety_code": row["variety_code"],
                        "variety_name": row["variety_name"],
                        "dus_id": dus["id"],
                        "has_draft": bool(row["certs"].get("draft")),
                        "replicate_ok": row["replicate_ok"],
                        "missing_traits": row["missing_traits"],
                    }
                )
    return {"items": queue, "count": len(queue)}


@router.get("/api/fieldbook/checklist/{season_id}/{variety_id}")
def variety_checklist(season_id: int, variety_id: int, authorization: AuthHeader):
    require_user(authorization)
    with connect() as conn:
        season = conn.execute("SELECT * FROM trial_seasons WHERE id=?", (season_id,)).fetchone()
        if not season:
            raise HTTPException(404, "试验季不存在")
        rows = [r for r in _variety_rows(conn, season_id) if r["variety_id"] == variety_id]
        if not rows:
            raise HTTPException(404, "品种未入试")
        row = rows[0]
        steps = [
            {"key": "entry", "label": "品种已入试", "ok": True},
            {
                "key": "plots",
                "label": f"小区重复≥{MIN_REPLICATES}",
                "ok": row["replicate_ok"],
                "detail": f"重复组 {row['replicate_groups']}",
            },
            {
                "key": "pheno",
                "label": "核心性状齐套",
                "ok": not row["missing_traits"],
                "detail": "缺 " + "、".join(row["missing_traits"]) if row["missing_traits"] else "齐全",
            },
            {
                "key": "dus",
                "label": "DUS 已封存",
                "ok": bool(row["dus"] and row["dus"]["status"] == "sealed"),
                "detail": (row["dus"] or {}).get("status") or "无审查",
            },
            {
                "key": "formal",
                "label": "正式证已落库",
                "ok": bool(row["certs"].get("formal")),
                "detail": f"正式 {row['certs'].get('formal', 0)} / 草案 {row['certs'].get('draft', 0)}",
            },
        ]
    return {
        "season": dict(season),
        "variety": row,
        "steps": steps,
        "ready_for_formal": all(s["ok"] for s in steps[:4]) and not steps[4]["ok"],
    }
