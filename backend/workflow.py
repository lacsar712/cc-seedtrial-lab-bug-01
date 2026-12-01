"""审定主链路状态机辅助：试验开放 → 性状齐套 → DUS 封存 → 正式发证。"""
from __future__ import annotations

from typing import Literal

Stage = Literal[
    "season_open",
    "plots_ready",
    "pheno_ready",
    "dus_sealed",
    "cert_formal",
    "blocked",
]


def infer_stage(
    season_open: bool,
    plot_ok: bool,
    pheno_ok: bool,
    dus_sealed: bool,
    has_formal: bool,
) -> Stage:
    if has_formal:
        return "cert_formal"
    if dus_sealed:
        return "dus_sealed"
    if not season_open:
        return "blocked"
    if pheno_ok:
        return "pheno_ready"
    if plot_ok:
        return "plots_ready"
    return "season_open"


STAGE_LABEL = {
    "season_open": "试验季已开，待布设/入试",
    "plots_ready": "小区就绪，待性状",
    "pheno_ready": "性状就绪，待 DUS 封存",
    "dus_sealed": "DUS 已封，可正式发证或升正",
    "cert_formal": "已有正式审定证",
    "blocked": "试验季关闭或链路中断",
}


def stage_label(stage: Stage) -> str:
    return STAGE_LABEL.get(stage, stage)


def allowed_writes(stage: Stage) -> dict[str, bool]:
    return {
        "add_entry": stage in ("season_open", "plots_ready", "pheno_ready"),
        "add_plot": stage in ("season_open", "plots_ready", "pheno_ready"),
        "add_pheno": stage in ("season_open", "plots_ready", "pheno_ready", "dus_sealed"),
        "seal_dus": stage == "pheno_ready",
        "post_formal": stage == "dus_sealed",
        "promote_draft": stage == "dus_sealed",
    }


def transition_hint(stage: Stage) -> str:
    hints = {
        "season_open": "先完成入试与小区重复布设",
        "plots_ready": "补齐核心性状记载",
        "pheno_ready": "提交 DUS 三柱并封存",
        "dus_sealed": "走正式发证或影子草案升正（二者择一贯彻）",
        "cert_formal": "保持账实同源，禁止再开未审第三路",
        "blocked": "检查试验季状态与锁争用",
    }
    return hints.get(stage, "")


def build_pipeline_view(
    season_open: bool,
    plot_ok: bool,
    pheno_ok: bool,
    dus_sealed: bool,
    has_formal: bool,
) -> dict:
    stage = infer_stage(season_open, plot_ok, pheno_ok, dus_sealed, has_formal)
    return {
        "stage": stage,
        "label": stage_label(stage),
        "writes": allowed_writes(stage),
        "hint": transition_hint(stage),
        "flags": {
            "season_open": season_open,
            "plot_ok": plot_ok,
            "pheno_ok": pheno_ok,
            "dus_sealed": dus_sealed,
            "has_formal": has_formal,
        },
        "h3_reminder": "正式发证整笔拒写 vs 影子草案升正须择一，两边不得混用",
    }
