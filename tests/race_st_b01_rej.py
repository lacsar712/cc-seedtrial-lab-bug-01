#!/usr/bin/env python3
"""并发双请求脚本：race_st_b01_rej

两路会话同时对同一「审定发证互斥」占位键发起正式发证，
验证仅一路成功、败方只留争用痕且正式证册只增一行。

两种运行方式：
  1) 对现网服务打真实 HTTP（默认 http://127.0.0.1:12720）：
       python3 tests/race_st_b01_rej.py --base-url http://127.0.0.1:12720
  2) 不起服务，进程内 TestClient 自举（CI/离线，默认回退）：
       python3 tests/race_st_b01_rej.py
脚本只读/只写自己临时建的库（自举模式），不碰现网 data/seedtrial.db。
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

LOCK_PLACEHOLDER = "审定发证互斥"
PASS_MARK, FAIL_MARK = "PASS", "FAIL"


def _bootstrap_client():
    """自举临时库与 TestClient，返回 (client, 主调度头, 次调度头)。"""
    import os

    tmp_db = Path(tempfile.mkdtemp(prefix="race_st_b01_")) / "race.db"
    os.environ["SEEDTRIAL_DB"] = str(tmp_db)
    import db as dbmod

    dbmod.DB_PATH = tmp_db
    dbmod.init_db(force=True)
    from fastapi.testclient import TestClient
    import app as appmod

    client = TestClient(appmod.app)
    client.__enter__()
    main = _login(client, "dispatcher", "seedtrial")
    with dbmod.connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO users(username,password_hash,display_name,role) VALUES (?,?,?,?)",
            ("dispatcher2", dbmod.sha_password("seedtrial"), "第二调度员", "dispatcher"),
        )
        conn.commit()
    other = _login(client, "dispatcher2", "seedtrial")
    return client, main, other


def _login(client, username: str, password: str) -> dict:
    r = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _seal_dus(client, headers: dict) -> tuple[int, int]:
    seasons = client.get("/api/trials/seasons", headers=headers).json()["items"]
    season = next(s for s in seasons if s["code"] == "SQ-2025A")
    varieties = client.get("/api/trials/varieties", headers=headers).json()["items"]
    variety = next(v for v in varieties if v["code"] == "VN-RY-01")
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
    up.raise_for_status()
    seal = client.post(f"/api/dus/{up.json()['id']}/seal", headers=headers)
    seal.raise_for_status()
    return season["id"], variety["id"]


def run_inprocess() -> int:
    client, main_headers, other_headers = _bootstrap_client()
    season_id, variety_id = _seal_dus(client, main_headers)
    outcomes: list[dict] = []
    barrier = threading.Barrier(2)
    lock = threading.Lock()

    def racer(name: str, headers: dict):
        barrier.wait()
        r = client.post(
            "/api/certificates/post_formal",
            headers=headers,
            json={
                "season_id": season_id,
                "variety_id": variety_id,
                "conclusion": f"race_st_b01_rej/{name}",
            },
        )
        with lock:
            outcomes.append({"racer": name, "status": r.status_code, "body": r.text[:200]})

    t1 = threading.Thread(target=racer, args=("A", main_headers))
    t2 = threading.Thread(target=racer, args=("B", other_headers))
    t1.start()
    t2.start()
    t1.join(timeout=30)
    t2.join(timeout=30)

    certs = client.get(
        "/api/certificates", headers=main_headers, params={"season_id": season_id}
    ).json()["items"]
    formals = [c for c in certs if c["variety_id"] == variety_id and c["cert_kind"] == "formal"]
    logs = client.get("/api/audit/logs", headers=main_headers).json()["items"]
    contention = [a for a in logs if a["action"] == "争用失败"]
    return _verdict(outcomes, len(formals), len(contention))


def run_http(base_url: str) -> int:
    import urllib.error
    import urllib.request

    def call(method: str, path: str, token: str | None = None, payload: dict | None = None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(base_url.rstrip("/") + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status, json.loads(resp.read().decode() or "{}")
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode() or "{}")

    def login(username: str) -> str:
        status, body = call("POST", "/api/auth/login", payload={"username": username, "password": "seedtrial"})
        if status != 200:
            raise RuntimeError(f"登录失败 {status}: {body}")
        return body["token"]

    token_a = login("dispatcher")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    # 现网默认仅 dispatcher 账号；双请求用同一调度身份两路并发，行级非重入锁仍须互斥
    token_b = login("dispatcher")
    headers_b = {"Authorization": f"Bearer {token_b}"}

    seasons_status, seasons_body = call("GET", "/api/trials/seasons", token_a)
    season = next(s for s in seasons_body["items"] if s["code"] == "SQ-2025A")
    varieties_status, varieties_body = call("GET", "/api/trials/varieties", token_a)
    variety = next(v for v in varieties_body["items"] if v["code"] == "VN-RY-01")
    call(
        "POST",
        "/api/dus/reviews",
        token_a,
        {
            "season_id": season["id"],
            "variety_id": variety["id"],
            "specificity": 0.9,
            "uniformity": 0.88,
            "stability": 0.82,
        },
    )
    dus_list = call("GET", "/api/dus", token_a)[1]["items"]
    dus_id = next(d["id"] for d in dus_list if d["season_id"] == season["id"] and d["variety_id"] == variety["id"])
    seal_status, _ = call("POST", f"/api/dus/{dus_id}/seal", token_a, {})
    if seal_status != 200:
        raise RuntimeError("前置封存失败，请选用干净试验季运行")

    outcomes: list[dict] = []
    barrier = threading.Barrier(2)
    out_lock = threading.Lock()

    def racer(name: str, headers: dict):
        token = headers["Authorization"].split(" ", 1)[1]
        barrier.wait()
        status, body = call(
            "POST",
            "/api/certificates/post_formal",
            token,
            {"season_id": season["id"], "variety_id": variety["id"], "conclusion": f"race_http/{name}"},
        )
        with out_lock:
            outcomes.append({"racer": name, "status": status, "body": body})

    t1 = threading.Thread(target=racer, args=("A", headers_a))
    t2 = threading.Thread(target=racer, args=("B", headers_b))
    t1.start()
    t2.start()
    t1.join(timeout=30)
    t2.join(timeout=30)

    certs = call("GET", f"/api/certificates?season_id={season['id']}", token_a)[1]["items"]
    formals = [c for c in certs if c["variety_id"] == variety["id"] and c["cert_kind"] == "formal"]
    logs = call("GET", "/api/audit/logs", token_a)[1]["items"]
    contention = [a for a in logs if a["action"] == "争用失败"]
    return _verdict(outcomes, len(formals), len(contention))


def _verdict(outcomes: list[dict], formal_rows: int, contention_rows: int) -> int:
    statuses = sorted(o["status"] for o in outcomes)
    print("== race_st_b01_rej 落点 ==")
    for o in outcomes:
        print(f"  racer={o['racer']} status={o['status']}")
    print(f"正式证行数={formal_rows} 争用痕数={contention_rows} 占位键={LOCK_PLACEHOLDER}")
    ok = statuses == [200, 409] and formal_rows == 1 and contention_rows >= 1
    print(f"{PASS_MARK if ok else FAIL_MARK}: 恰一成一败、正式证单行、败方留争用痕")
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="审定发证互斥并发双请求脚本")
    parser.add_argument("--base-url", default="", help="现网服务地址；缺省走进程内自举")
    args = parser.parse_args()
    if args.base_url:
        return run_http(args.base_url)
    return run_inprocess()


if __name__ == "__main__":
    raise SystemExit(main())
