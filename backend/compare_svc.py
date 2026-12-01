"""候选品种相对对照的田间差异汇总（供 DUS 参考，非发证写口）。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from auth import AuthHeader, require_user
from db import connect
from policies import summarize_replicate_spread
from variety_math import blend_pillar_hints, specificity_proxy, stability_proxy, uniformity_proxy

router = APIRouter(tags=["compare"])


class CompareQuery(BaseModel):
    season_id: int
    candidate_variety_id: int
    check_variety_id: int | None = None


def _variety_trait_means(conn, season_id: int, variety_id: int) -> dict[str, list[float]]:
    rows = conn.execute(
        """SELECT pr.trait_code, pr.value_num
           FROM phenotype_records pr
           JOIN field_plots fp ON fp.id=pr.plot_id
           JOIN trial_entries te ON te.id=fp.entry_id
           WHERE fp.season_id=? AND te.variety_id=?""",
        (season_id, variety_id),
    ).fetchall()
    bucket: dict[str, list[float]] = {}
    for r in rows:
        bucket.setdefault(r["trait_code"], []).append(float(r["value_num"]))
    return bucket


@router.get("/api/compare/season/{season_id}/variety/{variety_id}")
def compare_to_check(season_id: int, variety_id: int, authorization: AuthHeader):
    require_user(authorization)
    with connect() as conn:
        season = conn.execute("SELECT * FROM trial_seasons WHERE id=?", (season_id,)).fetchone()
        if not season:
            raise HTTPException(404, "试验季不存在")
        cand = conn.execute("SELECT * FROM varieties WHERE id=?", (variety_id,)).fetchone()
        if not cand:
            raise HTTPException(404, "品种不存在")
        check = conn.execute(
            """SELECT v.* FROM trial_entries te
               JOIN varieties v ON v.id=te.variety_id
               WHERE te.season_id=? AND te.entry_role='check' LIMIT 1""",
            (season_id,),
        ).fetchone()
        if not check:
            raise HTTPException(404, "本季无对照品种")
        c_map = _variety_trait_means(conn, season_id, variety_id)
        k_map = _variety_trait_means(conn, season_id, check["id"])
    traits = sorted(set(c_map) | set(k_map))
    items = []
    for tc in traits:
        c_stats = summarize_replicate_spread(c_map.get(tc, []))
        k_stats = summarize_replicate_spread(k_map.get(tc, []))
        delta = None
        if c_stats["mean"] is not None and k_stats["mean"] is not None:
            delta = round(c_stats["mean"] - k_stats["mean"], 3)
        items.append(
            {
                "trait_code": tc,
                "candidate": c_stats,
                "check": k_stats,
                "delta_mean": delta,
            }
        )
    # 用产量性状粗估三柱代理（供审查员参考，不替代正式 DUS 分）
    y_c = c_map.get("T-YL", [])
    y_k = k_map.get("T-YL", [])
    proxy = blend_pillar_hints(
        specificity_proxy(y_c, y_k),
        uniformity_proxy(y_c),
        stability_proxy(y_c if len(y_c) >= 2 else y_c + y_c),
    )
    return {
        "season_id": season_id,
        "candidate": dict(cand),
        "check": dict(check),
        "items": items,
        "dus_proxy": proxy,
    }


@router.get("/api/compare/matrix/{season_id}")
def season_matrix(season_id: int, authorization: AuthHeader):
    """各入试品种 × 性状均值矩阵。"""
    require_user(authorization)
    with connect() as conn:
        entries = conn.execute(
            """SELECT te.variety_id, v.code, v.name, te.entry_role
               FROM trial_entries te JOIN varieties v ON v.id=te.variety_id
               WHERE te.season_id=? ORDER BY te.entry_role, v.code""",
            (season_id,),
        ).fetchall()
        if not entries:
            raise HTTPException(404, "无入试行")
        matrix = []
        for e in entries:
            means = {
                tc: summarize_replicate_spread(vals)["mean"]
                for tc, vals in _variety_trait_means(conn, season_id, e["variety_id"]).items()
            }
            matrix.append(
                {
                    "variety_id": e["variety_id"],
                    "variety_code": e["code"],
                    "variety_name": e["name"],
                    "entry_role": e["entry_role"],
                    "means": means,
                }
            )
    return {"season_id": season_id, "rows": matrix}
