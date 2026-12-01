"""田间统计小工具：重复区变异、对照差显著性粗判（审定台内嵌，非独立数仓）。"""
from __future__ import annotations

import math
from typing import Iterable


def mean(xs: Iterable[float]) -> float | None:
    data = list(xs)
    if not data:
        return None
    return sum(data) / len(data)


def variance(xs: Iterable[float], sample: bool = True) -> float | None:
    data = list(xs)
    if len(data) < (2 if sample else 1):
        return None
    m = mean(data)
    assert m is not None
    denom = len(data) - 1 if sample else len(data)
    return sum((x - m) ** 2 for x in data) / denom


def stddev(xs: Iterable[float], sample: bool = True) -> float | None:
    v = variance(xs, sample=sample)
    return None if v is None else math.sqrt(v)


def coefficient_of_variation(xs: Iterable[float]) -> float | None:
    m = mean(xs)
    s = stddev(xs)
    if m is None or s is None or m == 0:
        return None
    return s / abs(m)


def pooled_spread(a: list[float], b: list[float]) -> float | None:
    if len(a) < 2 or len(b) < 2:
        return None
    va = variance(a)
    vb = variance(b)
    if va is None or vb is None:
        return None
    return math.sqrt(((len(a) - 1) * va + (len(b) - 1) * vb) / (len(a) + len(b) - 2))


def simple_effect_size(candidate: list[float], check: list[float]) -> dict:
    """粗效应量：均值差 / 合并标准差。"""
    mc = mean(candidate)
    mk = mean(check)
    if mc is None or mk is None:
        return {"delta": None, "effect": None, "n_c": len(candidate), "n_k": len(check)}
    delta = mc - mk
    pooled = pooled_spread(candidate, check)
    effect = None if pooled in (None, 0) else delta / pooled
    return {
        "delta": round(delta, 4),
        "effect": round(effect, 4) if effect is not None else None,
        "n_c": len(candidate),
        "n_k": len(check),
        "cv_c": round(coefficient_of_variation(candidate) or 0, 4),
        "cv_k": round(coefficient_of_variation(check) or 0, 4),
    }


def uniformity_proxy(values: list[float], max_cv: float = 0.12) -> dict:
    cv = coefficient_of_variation(values)
    return {
        "cv": None if cv is None else round(cv, 4),
        "pass_proxy": cv is not None and cv <= max_cv,
        "max_cv": max_cv,
        "n": len(values),
    }


def stability_proxy(year_means: list[float], max_span_ratio: float = 0.15) -> dict:
    if len(year_means) < 2:
        return {"pass_proxy": False, "reason": "年份均值不足", "n": len(year_means)}
    m = mean(year_means)
    span = max(year_means) - min(year_means)
    ratio = None if not m else span / abs(m)
    return {
        "span": round(span, 4),
        "span_ratio": None if ratio is None else round(ratio, 4),
        "pass_proxy": ratio is not None and ratio <= max_span_ratio,
        "max_span_ratio": max_span_ratio,
        "n": len(year_means),
    }


def specificity_proxy(candidate: list[float], check: list[float], min_effect: float = 0.35) -> dict:
    es = simple_effect_size(candidate, check)
    ok = es["effect"] is not None and abs(es["effect"]) >= min_effect
    return {**es, "pass_proxy": ok, "min_effect": min_effect}


def score_band(value: float, bands: list[tuple[float, float, str]]) -> str:
    for lo, hi, label in bands:
        if lo <= value <= hi:
            return label
    return "out_of_band"


YIELD_BANDS = [
    (0, 350, "偏低"),
    (350, 500, "中等"),
    (500, 650, "优良"),
    (650, 900, "突出"),
]


def describe_yield(value: float) -> str:
    return score_band(value, YIELD_BANDS)


def blend_pillar_hints(spec: dict, uni: dict, sta: dict) -> dict:
    return {
        "specificity_hint": spec,
        "uniformity_hint": uni,
        "stability_hint": sta,
        "all_proxy_pass": bool(
            spec.get("pass_proxy") and uni.get("pass_proxy") and sta.get("pass_proxy")
        ),
    }
