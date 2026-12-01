"""中文标签与页面文案（审定台 UI / 报表共用，避免前后端口径漂移）。"""
from __future__ import annotations

STATUS_SEASON = {
    "open": "开放入试",
    "closed": "已关季",
}

STATUS_DUS = {
    "draft": "草稿",
    "reviewing": "审查中",
    "sealed": "已封存",
    "rejected": "未通过",
}

CERT_KIND = {
    "draft": "影子草案",
    "formal": "正式审定证",
    "voided": "已作废",
}

TRAIT_LABELS = {
    "T-PH": "株高",
    "T-HD": "抽穗日",
    "T-YL": "产量",
    "T-RS": "抗稻瘟",
    "T-GL": "籽粒色泽",
}

ENTRY_ROLE = {
    "candidate": "候选",
    "check": "对照",
    "border": "保护行",
}

PLOT_ROLE = ENTRY_ROLE

NAV_TABS = [
    "审定总览",
    "试验季",
    "小区布设",
    "性状记载",
    "DUS审查",
    "审定证书",
    "争用锁",
    "操作审计",
    "空桩桥",
    "对照差异",
    "田间本册",
]

FIELD_HINTS = [
    "试验季开放后方可入试与布设小区",
    "候选品种须凑齐有效重复小区",
    "核心性状记载齐套后才允许封存 DUS",
    "DUS 已封存才能落正式审定证或升正草案",
    "分子标记与气象空桩返回未实现时不得当通过",
    "争用败方不得写入正式证册",
]

HELP_BLURBS = {
    "formal_gate": "正式审定证必须已封存 DUS；不齐套时正式证表不得增行。",
    "draft_path": "可先落影子审定草案，齐套后由服务端原子升正，升正前正式区零改。",
    "lock_hint": "双人同键发证须抢锁；败方只留争用痕。",
    "stub_molab": "分子标记实验室空桩返回未实现，禁止把空桩当通过。",
    "stub_weather": "田间气象站空桩未接入，不可用日值顶替性状记载。",
    "fieldbook": "田间本册汇总入试、重复、性状、封存与证书读点，便于对照账实。",
}


def label_season_status(code: str) -> str:
    return STATUS_SEASON.get(code, code)


def label_dus_status(code: str) -> str:
    return STATUS_DUS.get(code, code)


def label_cert_kind(code: str) -> str:
    return CERT_KIND.get(code, code)


def label_trait(code: str) -> str:
    return TRAIT_LABELS.get(code, code)


def decorate_dus_item(row: dict) -> dict:
    out = dict(row)
    out["status_label"] = label_dus_status(row.get("status", ""))
    return out


def decorate_cert_item(row: dict) -> dict:
    out = dict(row)
    out["kind_label"] = label_cert_kind(row.get("cert_kind", ""))
    return out


def help_pack() -> dict:
    return {
        "nav": NAV_TABS,
        "helps": HELP_BLURBS,
        "field_hints": FIELD_HINTS,
        "traits": TRAIT_LABELS,
        "dus_status": STATUS_DUS,
        "cert_kind": CERT_KIND,
        "entry_role": ENTRY_ROLE,
    }
