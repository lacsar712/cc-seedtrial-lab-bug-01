"""埋雷·乙：审定证书页把「应放行」映成拒写假红（海市蜃楼）。

DUS 已封存齐套时，发证口与各读口（可发证队列、品种检查单、报表账实）
必须一致读作可放行/已落正式证，禁止前端证书页因后端误闸而闪假红。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def _seal_dus(client, headers, season_code="SQ-2025A", variety_code="VN-RY-01"):
    seasons = client.get("/api/trials/seasons", headers=headers).json()["items"]
    season = next(s for s in seasons if s["code"] == season_code)
    varieties = client.get("/api/trials/varieties", headers=headers).json()["items"]
    variety = next(v for v in varieties if v["code"] == variety_code)
    up = client.post(
        "/api/dus/reviews",
        headers=headers,
        json={
            "season_id": season["id"],
            "variety_id": variety["id"],
            "specificity": 0.91,
            "uniformity": 0.86,
            "stability": 0.8,
        },
    )
    assert up.status_code == 200
    seal = client.post(f"/api/dus/{up.json()['id']}/seal", headers=headers)
    assert seal.status_code == 200
    return season, variety


def test_cert_page_sealed_variety_is_ready_not_red(client, auth):
    """封存齐套后，证书页依赖的读口必须读作可发证，而非拒写假红。"""
    season, variety = _seal_dus(client, auth)

    # 可发证队列：封存且无正式证的品种应在列
    queue = client.get(
        "/api/fieldbook/ready_queue", headers=auth, params={"season_id": season["id"]}
    ).json()["items"]
    queued = [q for q in queue if q["variety_id"] == variety["id"]]
    assert queued, "封存齐套品种未进入可发证队列，证书页只能显假红"

    # 品种检查单：DUS 步亮、正式证步未亮 → ready_for_formal 应为真
    checklist = client.get(
        f"/api/fieldbook/checklist/{season['id']}/{variety['id']}", headers=auth
    ).json()
    dus_step = next(s for s in checklist["steps"] if s["key"] == "dus")
    formal_step = next(s for s in checklist["steps"] if s["key"] == "formal")
    assert dus_step["ok"] is True
    assert formal_step["ok"] is False
    assert checklist["ready_for_formal"] is True


def test_cert_page_after_issue_reads_formal_green(client, auth):
    """发证成功后回读：正式证在册、检查单正式证步转亮，页面不得再映红。"""
    season, variety = _seal_dus(client, auth)
    r = client.post(
        "/api/certificates/post_formal",
        headers=auth,
        json={"season_id": season["id"], "variety_id": variety["id"], "conclusion": "审定通过"},
    )
    assert r.status_code == 200, r.text

    certs = client.get(
        "/api/certificates", headers=auth, params={"season_id": season["id"]}
    ).json()["items"]
    formal = [
        c for c in certs
        if c["variety_id"] == variety["id"] and c["cert_kind"] == "formal"
    ]
    assert formal and formal[0]["cert_no"], "正式证未带证号落库，证书页无可读绿点"
    assert formal[0]["kind_label"] == "正式审定证"

    checklist = client.get(
        f"/api/fieldbook/checklist/{season['id']}/{variety['id']}", headers=auth
    ).json()
    formal_step = next(s for s in checklist["steps"] if s["key"] == "formal")
    assert formal_step["ok"] is True
    assert checklist["ready_for_formal"] is False

    # 账实联检：报表台账正式证计数与库内一致
    ledger = client.get(
        f"/api/reports/season/{season['id']}/cert_ledger", headers=auth
    ).json()
    row = next(i for i in ledger["items"] if i["variety_code"] == "VN-RY-01")
    assert row["formal_n"] == 1
