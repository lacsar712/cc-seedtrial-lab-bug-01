"""领域常量与轻量校验（种业审定）。"""
from __future__ import annotations

from typing import Literal

Crop = Literal["水稻", "玉米", "小麦", "大豆"]
DusStatus = Literal["draft", "reviewing", "sealed", "rejected"]
CertKind = Literal["draft", "formal", "voided"]
PlotRole = Literal["candidate", "check", "border"]

TRAIT_CODES = ("T-PH", "T-HD", "T-YL", "T-RS", "T-GL")
DUS_PILLARS = ("specificity", "uniformity", "stability")


def score_ok(pillar: str, value: float) -> bool:
    """DUS 三柱最低通过阈值。"""
    thresholds = {"specificity": 0.75, "uniformity": 0.80, "stability": 0.70}
    return value >= thresholds.get(pillar, 1.0)


def phenotype_plausible(trait_code: str, value: float) -> bool:
    ranges = {
        "T-PH": (40.0, 220.0),
        "T-HD": (50.0, 160.0),
        "T-YL": (200.0, 900.0),
        "T-RS": (1.0, 9.0),
        "T-GL": (1.0, 5.0),
    }
    lo, hi = ranges.get(trait_code, (0.0, 1e9))
    return lo <= value <= hi


def season_label(year: int, crop: str, region: str) -> str:
    return f"{year}-{crop}-{region}"


def is_check_variety_code(code: str) -> bool:
    """对照品种编码约定：含 CK 片段。"""
    return "CK" in (code or "")
