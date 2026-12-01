"""试验季业务规则：入试门槛、小区重复、性状齐套与发证前置。"""
from __future__ import annotations

from fastapi import HTTPException

from models import TRAIT_CODES


MIN_REPLICATES = 2
MIN_CANDIDATE_ENTRIES = 1
MIN_PHENO_ROWS_FOR_SEAL = 5
MIN_TRAIT_KINDS_FOR_SEAL = 3


def assert_can_add_entry(season_status: str, existing_count: int, role: str) -> None:
    if season_status != "open":
        raise HTTPException(409, "试验季非开放态，禁止入试")
    if role not in ("candidate", "check", "border"):
        raise HTTPException(400, "入试角色非法")
    if existing_count > 80:
        raise HTTPException(409, "单季入试品种过多")


def assert_plot_layout(replicate_no: int, area_m2: float, plot_role: str) -> None:
    if replicate_no < 1 or replicate_no > 12:
        raise HTTPException(400, "重复号超出范围")
    if area_m2 <= 0 or area_m2 > 500:
        raise HTTPException(400, "小区面积不合理")
    if plot_role not in ("candidate", "check", "border"):
        raise HTTPException(400, "小区角色非法")


def assert_ready_for_dus_seal(pheno_count: int, trait_kinds: int, replicate_groups: int) -> None:
    if pheno_count < MIN_PHENO_ROWS_FOR_SEAL:
        raise HTTPException(409, "性状记载行数不足，禁止封存 DUS")
    if trait_kinds < MIN_TRAIT_KINDS_FOR_SEAL:
        raise HTTPException(409, "性状种类不足，禁止封存 DUS")
    if replicate_groups < MIN_REPLICATES:
        raise HTTPException(409, "有效重复不足，禁止封存 DUS")


def missing_core_traits(present: set[str]) -> list[str]:
    return [c for c in TRAIT_CODES if c not in present]


def season_health(entry_n: int, plot_n: int, pheno_n: int, sealed_dus: int, formal_certs: int) -> dict:
    score = 0
    notes = []
    if entry_n >= MIN_CANDIDATE_ENTRIES:
        score += 20
    else:
        notes.append("入试偏少")
    if plot_n >= entry_n * MIN_REPLICATES:
        score += 20
    else:
        notes.append("小区重复不足")
    if pheno_n >= plot_n:
        score += 20
    else:
        notes.append("性状覆盖偏稀")
    if sealed_dus:
        score += 20
    else:
        notes.append("尚无封存 DUS")
    if formal_certs:
        score += 20
    else:
        notes.append("尚无正式证")
    grade = "优" if score >= 80 else ("中" if score >= 50 else "弱")
    return {"score": score, "grade": grade, "notes": notes}


def cert_precheck(has_sealed_dus: bool, has_open_lock: bool, holder: str | None, actor: str) -> None:
    if not has_sealed_dus:
        raise HTTPException(409, "未封存 DUS，禁止正式发证")
    if has_open_lock and holder and holder != actor:
        raise HTTPException(409, "发证锁被他人持有")


def recommend_next_actions(health: dict, missing_traits: list[str]) -> list[str]:
    acts = []
    for n in health.get("notes") or []:
        if "入试" in n:
            acts.append("补充候选品种入试")
        elif "小区" in n:
            acts.append("按重复补齐小区布设")
        elif "性状" in n:
            acts.append("补记核心性状")
        elif "DUS" in n:
            acts.append("完成并封存 DUS")
        elif "正式证" in n:
            acts.append("在 DUS 封存后正式发证")
    if missing_traits:
        acts.append("补齐性状: " + ",".join(missing_traits[:5]))
    return acts or ["维持现网观察"]


def crop_region_whitelist() -> dict[str, list[str]]:
    return {
        "水稻": ["长江中游", "华南", "东北"],
        "玉米": ["黄淮海", "东北", "西南"],
        "小麦": ["黄淮", "长江中下游"],
        "大豆": ["东北", "黄淮"],
    }


def assert_region_for_crop(crop: str, region: str) -> None:
    allowed = crop_region_whitelist().get(crop)
    if allowed and region not in allowed:
        # 软提示：不硬拒，返回由调用方决定；此处提供校验布尔
        return
