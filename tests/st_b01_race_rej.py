"""埋雷·争用：两路抢「审定发证互斥」占位键，缺持锁仍双成则维持红灯。

落败会话只允许留下发证争用痕（审计），正式误拒栏/正式证册禁再落第二行。
"""
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

LOCK_PLACEHOLDER = "审定发证互斥"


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
    seal = client.post(f"/api/dus/{up.json()['id']}/seal", headers=headers)
    assert seal.status_code == 200
    return season, variety


def test_concurrent_formal_issue_is_mutex(client, auth):
    season, variety = _seal_dus(client, auth)
    barrier = threading.Barrier(2)
    results: list[dict] = []

    def worker(idx: int):
        barrier.wait()
        try:
            r = client.post(
                "/api/certificates/post_formal",
                headers=auth,
                json={
                    "season_id": season["id"],
                    "variety_id": variety["id"],
                    "conclusion": f"并发发证-{idx}",
                },
            )
            results.append({"idx": idx, "status": r.status_code, "body": r.json()})
        except Exception as exc:  # pragma: no cover - 记录争用异常
            results.append({"idx": idx, "status": -1, "error": str(exc)})

    t1 = threading.Thread(target=worker, args=(1,))
    t2 = threading.Thread(target=worker, args=(2,))
    t1.start()
    t2.start()
    t1.join(timeout=30)
    t2.join(timeout=30)

    assert len(results) == 2
    statuses = sorted(r["status"] for r in results)
    # 恰一成一败：缺互斥会双双 200
    assert statuses == [200, 409], f"争用未互斥，实际落点: {results}"

    certs = client.get(
        "/api/certificates", headers=auth, params={"season_id": season["id"]}
    ).json()["items"]
    formals = [
        c for c in certs
        if c["variety_id"] == variety["id"] and c["cert_kind"] == "formal"
    ]
    assert len(formals) == 1, "败方把第二张正式证写进了正式证册"

    # 败方仅留争用痕，不得在正式误拒栏外另落正式行
    logs = client.get("/api/audit/logs", headers=auth).json()["items"]
    contention = [a for a in logs if a["action"] == "争用失败"]
    assert contention, "落败会话未留发证争用痕"
    assert LOCK_PLACEHOLDER in str(logs) or any(LOCK_PLACEHOLDER in str(a) for a in logs)


def _second_dispatcher_headers(client):
    """库内直插第二名调度员，模拟另一发证会话（不碰签入与库卷现网数据）。"""
    import db as dbmod
    from db import connect, sha_password

    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO users(username,password_hash,display_name,role) VALUES (?,?,?,?)",
            ("dispatcher2", sha_password("seedtrial"), "第二调度员", "dispatcher"),
        )
        conn.commit()
    r = client.post(
        "/api/auth/login", json={"username": "dispatcher2", "password": "seedtrial"}
    )
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_holder_placeholder_lock_blocks_other_session(client, auth):
    """占位键「审定发证互斥」被另一会话持有时，后来路发证须被挡且正式证零增。"""
    season, variety = _seal_dus(client, auth)
    other = _second_dispatcher_headers(client)
    acq = client.post(
        "/api/locks/acquire",
        headers=other,
        json={"lock_key": LOCK_PLACEHOLDER, "ttl_seconds": 60},
    )
    assert acq.status_code == 200

    r = client.post(
        "/api/certificates/post_formal",
        headers=auth,
        json={"season_id": season["id"], "variety_id": variety["id"], "conclusion": "持锁期强发"},
    )
    assert r.status_code == 409
    certs = client.get(
        "/api/certificates", headers=auth, params={"season_id": season["id"]}
    ).json()["items"]
    assert not [
        c for c in certs
        if c["variety_id"] == variety["id"] and c["cert_kind"] == "formal"
    ]
    # 败方仅留争用痕
    logs = client.get("/api/audit/logs", headers=auth).json()["items"]
    assert [a for a in logs if a["action"] == "争用失败"]


@pytest.mark.parametrize("n_racers", [4])
def test_n_way_race_single_winner(client, auth, n_racers):
    season, variety = _seal_dus(client, auth)
    barrier = threading.Barrier(n_racers)
    results = []
    lock = threading.Lock()

    def worker(idx: int):
        barrier.wait()
        r = client.post(
            "/api/certificates/post_formal",
            headers=auth,
            json={
                "season_id": season["id"],
                "variety_id": variety["id"],
                "conclusion": f"多路抢发-{idx}",
            },
        )
        with lock:
            results.append(r.status_code)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n_racers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    assert sorted(results).count(200) == 1
    assert sorted(results).count(409) == n_racers - 1
    certs = client.get(
        "/api/certificates", headers=auth, params={"season_id": season["id"]}
    ).json()["items"]
    assert len([
        c for c in certs
        if c["variety_id"] == variety["id"] and c["cert_kind"] == "formal"
    ]) == 1
