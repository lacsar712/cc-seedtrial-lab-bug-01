"""种业审定业务门卫：集中可复用校验，避免写口各写一套。"""
from __future__ import annotations

from fastapi import HTTPException

from models import DUS_PILLARS, phenotype_plausible, score_ok


def require_open_season(season_row) -> None:
    if not season_row:
        raise HTTPException(404, "试验季不存在")
    if season_row["status"] != "open":
        raise HTTPException(409, "试验季已关闭")


def require_crop_match(season_crop: str, variety_crop: str) -> None:
    if season_crop != variety_crop:
        raise HTTPException(400, "品种作物与试验季作物不一致")


def require_dus_pass_scores(specificity: float, uniformity: float, stability: float) -> dict:
    flags = {
        "specificity": score_ok("specificity", specificity),
        "uniformity": score_ok("uniformity", uniformity),
        "stability": score_ok("stability", stability),
    }
    return flags


def require_all_dus_pass(flags: dict) -> None:
    bad = [k for k, ok in flags.items() if not ok]
    if bad:
        raise HTTPException(409, "DUS 未全柱达标: " + ",".join(bad))


def require_trait_value(trait_code: str, value: float) -> None:
    if not phenotype_plausible(trait_code, value):
        raise HTTPException(400, f"性状 {trait_code} 数值超出合理区间")


def dus_pillar_labels() -> list[dict]:
    return [
        {"code": "specificity", "name": "特异性", "threshold": 0.75},
        {"code": "uniformity", "name": "一致性", "threshold": 0.80},
        {"code": "stability", "name": "稳定性", "threshold": 0.70},
    ]


def cert_lock_key(season_id: int, variety_id: int) -> str:
    return f"cert:{season_id}:{variety_id}"


def summarize_replicate_spread(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "mean": None, "span": None, "cv": None}
    mean = sum(values) / len(values)
    span = max(values) - min(values)
    var = sum((x - mean) ** 2 for x in values) / len(values)
    cv = (var ** 0.5) / mean if mean else None
    return {"n": len(values), "mean": round(mean, 3), "span": round(span, 3), "cv": round(cv, 4) if cv is not None else None}


def check_enough_replicates(replicate_count: int, minimum: int = 2) -> None:
    if replicate_count < minimum:
        raise HTTPException(409, f"有效重复不足（需≥{minimum}）")


def check_phenotype_coverage(trait_codes: set[str], required: set[str] | None = None) -> list[str]:
    need = required or set(DUS_PILLARS)  # placeholder misuse guard
    # 实际性状覆盖用 trait 编码
    from models import TRAIT_CODES

    need = set(TRAIT_CODES)
    return sorted(need - trait_codes)
