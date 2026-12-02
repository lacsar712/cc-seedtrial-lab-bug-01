"""埋雷·甲：DUS 已封存齐套仍被拒写正式审定证。

盯的是主链路写口：封存齐套核验与正式证插入应在同一数据库事务内，
齐套则放行，正式证表恰好增一行；未封存则整笔拒写、正式证零增。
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
            "specificity": 0.9,
            "uniformity": 0.88,
            "stability": 0.82,
        },
    )
    assert up.status_code == 200
    dus_id = up.json()["id"]
    seal = client.post(f"/api/dus/{dus_id}/seal", headers=headers)
    assert seal.status_code == 200
    return season, variety


def test_sealed_complete_dus_must_allow_formal_cert(client, auth):
    """封存齐套仍拒写 formal 审定证——误闸（甲）。"""
    season, variety = _seal_dus(client, auth)
    before = client.get("/api/certificates", headers=auth, params={"season_id": season["id"]})
    formal_before = sum(
        1 for c in before.json()["items"]
        if c["variety_id"] == variety["id"] and c["cert_kind"] == "formal"
    )

    r = client.post(
        "/api/certificates/post_formal",
        headers=auth,
        json={"season_id": season["id"], "variety_id": variety["id"], "conclusion": "审定通过"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["formal_after"] == body["formal_before"] + 1

    after = client.get("/api/certificates", headers=auth, params={"season_id": season["id"]})
    formals = [
        c for c in after.json()["items"]
        if c["variety_id"] == variety["id"] and c["cert_kind"] == "formal"
    ]
    assert len(formals) == formal_before + 1
    # 甲路径：正式证必须挂接已封存的 DUS 行，不允许 dus_id 落空
    assert all(c["dus_id"] for c in formals)


def test_unsealed_dus_still_rejected_formal_cert(client, auth):
    """对照侧（消缺札甲）：未封存禁发证仍须维持 409，正式证零增。"""
    seasons = client.get("/api/trials/seasons", headers=auth).json()["items"]
    varieties = client.get("/api/trials/varieties", headers=auth).json()["items"]
    rice = next(v for v in varieties if v["crop"] == "水稻" and "CK" not in v["code"])
    season = next(s for s in seasons if s["code"] == "SQ-2025A")

    r = client.post(
        "/api/certificates/post_formal",
        headers=auth,
        json={"season_id": season["id"], "variety_id": rice["id"], "conclusion": "试图通过"},
    )
    assert r.status_code == 409
    rows = client.get("/api/certificates", headers=auth, params={"season_id": season["id"]}).json()["items"]
    assert not [c for c in rows if c["variety_id"] == rice["id"] and c["cert_kind"] == "formal"]


def test_failed_write_leaves_no_formal_row(client, auth):
    """事务性：拒写路径在正式证表不留任何残行（甲：同事务捆绑）。"""
    seasons = client.get("/api/trials/seasons", headers=auth).json()["items"]
    varieties = client.get("/api/trials/varieties", headers=auth).json()["items"]
    rice = next(v for v in varieties if v["code"] == "VN-RY-02")
    season = next(s for s in seasons if s["code"] == "SQ-2025A")

    r = client.post(
        "/api/certificates/post_formal",
        headers=auth,
        json={"season_id": season["id"], "variety_id": rice["id"], "conclusion": "无封存强发"},
    )
    assert r.status_code == 409
    certs = client.get("/api/certificates", headers=auth, params={"season_id": season["id"]}).json()["items"]
    assert not [c for c in certs if c["variety_id"] == rice["id"]]
