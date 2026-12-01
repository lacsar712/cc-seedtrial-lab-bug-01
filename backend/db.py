"""SQLite 连接、建表与种子。"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from auth import issue_token

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.environ.get("SEEDTRIAL_DB", str(ROOT / "data" / "seedtrial.db")))
FIXTURES = ROOT / "fixtures" / "seed_catalog.json"


def now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha_password(pw: str) -> str:
    import hashlib

    return hashlib.sha256(f"seedtrial::{pw}".encode()).hexdigest()


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY,
  username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  display_name TEXT NOT NULL,
  role TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trial_seasons(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  crop TEXT NOT NULL,
  region TEXT NOT NULL,
  year INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS varieties(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  crop TEXT NOT NULL,
  breeder TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trial_entries(
  id INTEGER PRIMARY KEY,
  season_id INTEGER NOT NULL REFERENCES trial_seasons(id),
  variety_id INTEGER NOT NULL REFERENCES varieties(id),
  entry_role TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(season_id, variety_id)
);
CREATE TABLE IF NOT EXISTS field_plots(
  id INTEGER PRIMARY KEY,
  season_id INTEGER NOT NULL REFERENCES trial_seasons(id),
  entry_id INTEGER NOT NULL REFERENCES trial_entries(id),
  plot_code TEXT NOT NULL,
  replicate_no INTEGER NOT NULL,
  plot_role TEXT NOT NULL,
  area_m2 REAL NOT NULL,
  UNIQUE(season_id, plot_code)
);
CREATE TABLE IF NOT EXISTS trait_defs(
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  unit TEXT NOT NULL,
  scale TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS phenotype_records(
  id INTEGER PRIMARY KEY,
  plot_id INTEGER NOT NULL REFERENCES field_plots(id),
  trait_code TEXT NOT NULL,
  value_num REAL NOT NULL,
  observer TEXT NOT NULL,
  observed_at TEXT NOT NULL,
  note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS dus_reviews(
  id INTEGER PRIMARY KEY,
  season_id INTEGER NOT NULL REFERENCES trial_seasons(id),
  variety_id INTEGER NOT NULL REFERENCES varieties(id),
  specificity REAL NOT NULL,
  uniformity REAL NOT NULL,
  stability REAL NOT NULL,
  status TEXT NOT NULL,
  sealed_at TEXT,
  sealed_by TEXT,
  detail_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(season_id, variety_id)
);
CREATE TABLE IF NOT EXISTS certificates(
  id INTEGER PRIMARY KEY,
  season_id INTEGER NOT NULL,
  variety_id INTEGER NOT NULL,
  dus_id INTEGER,
  cert_no TEXT,
  cert_kind TEXT NOT NULL,
  conclusion TEXT NOT NULL,
  created_at TEXT NOT NULL,
  created_by TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS row_locks(
  lock_key TEXT PRIMARY KEY,
  holder TEXT NOT NULL,
  acquired_at TEXT NOT NULL,
  ttl_seconds INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_logs(
  id INTEGER PRIMARY KEY,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  target TEXT NOT NULL,
  detail_json TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS change_history(
  id INTEGER PRIMARY KEY,
  table_name TEXT NOT NULL,
  row_id INTEGER NOT NULL,
  field TEXT NOT NULL,
  old_value TEXT,
  new_value TEXT,
  actor TEXT NOT NULL,
  created_at TEXT NOT NULL
);
"""


def write_audit(conn: sqlite3.Connection, actor: str, action: str, target: str, payload: dict | None = None) -> None:
    conn.execute(
        """INSERT INTO audit_logs(actor,action,target,detail_json,created_at)
           VALUES (?,?,?,?,?)""",
        (actor, action, target, json.dumps(payload or {}, ensure_ascii=False), now_iso()),
    )


def write_history(
    conn: sqlite3.Connection,
    table: str,
    row_id: int,
    field: str,
    old: Any,
    new: Any,
    actor: str,
) -> None:
    conn.execute(
        """INSERT INTO change_history(table_name,row_id,field,old_value,new_value,actor,created_at)
           VALUES (?,?,?,?,?,?,?)""",
        (table, row_id, field, str(old), str(new), actor, now_iso()),
    )


def sealed_dus_for_variety(conn: sqlite3.Connection, season_id: int, variety_id: int) -> sqlite3.Row | None:
    return conn.execute(
        """SELECT * FROM dus_reviews WHERE season_id=? AND variety_id=? AND status='sealed'""",
        (season_id, variety_id),
    ).fetchone()


def init_db(force: bool = False) -> None:
    if force and DB_PATH.exists():
        DB_PATH.unlink()
    with connect() as conn:
        conn.executescript(SCHEMA)
        if conn.execute("SELECT COUNT(*) c FROM users").fetchone()["c"] == 0:
            _seed(conn)
        conn.commit()


def _seed(conn: sqlite3.Connection) -> None:
    catalog = json.loads(FIXTURES.read_text(encoding="utf-8"))
    conn.execute(
        "INSERT INTO users(username,password_hash,display_name,role) VALUES (?,?,?,?)",
        ("dispatcher", sha_password("seedtrial"), "审定调度员", "dispatcher"),
    )
    conn.execute(
        "INSERT INTO users(username,password_hash,display_name,role) VALUES (?,?,?,?)",
        ("observer", sha_password("seedtrial"), "观察员", "observer"),
    )
    for t in catalog["traits"]:
        conn.execute(
            "INSERT INTO trait_defs(code,name,unit,scale) VALUES (?,?,?,?)",
            (t["code"], t["name"], t["unit"], t["scale"]),
        )
    for v in catalog["varieties"]:
        conn.execute(
            "INSERT INTO varieties(code,name,crop,breeder) VALUES (?,?,?,?)",
            (v["code"], v["name"], v["crop"], v["breeder"]),
        )
    season_ids: dict[str, int] = {}
    for s in catalog["seasons"]:
        cur = conn.execute(
            """INSERT INTO trial_seasons(code,crop,region,year,status,created_at)
               VALUES (?,?,?,?,?,?)""",
            (s["code"], s["crop"], s["region"], s["year"], "open", now_iso()),
        )
        season_ids[s["code"]] = cur.lastrowid

    # 水稻季：两个候选+对照
    rice = season_ids["SQ-2025A"]
    rice_vars = conn.execute("SELECT id,code FROM varieties WHERE crop='水稻'").fetchall()
    entry_map: dict[str, int] = {}
    for rv in rice_vars:
        role = "check" if "CK" in rv["code"] else "candidate"
        cur = conn.execute(
            """INSERT INTO trial_entries(season_id,variety_id,entry_role,created_at)
               VALUES (?,?,?,?)""",
            (rice, rv["id"], role, now_iso()),
        )
        entry_map[rv["code"]] = cur.lastrowid

    plot_n = 0
    for code, eid in entry_map.items():
        for rep in (1, 2, 3):
            plot_n += 1
            conn.execute(
                """INSERT INTO field_plots(season_id,entry_id,plot_code,replicate_no,plot_role,area_m2)
                   VALUES (?,?,?,?,?,?)""",
                (rice, eid, f"P-A-{plot_n:02d}", rep, "check" if "CK" in code else "candidate", 20.0),
            )

    # 预置部分性状
    plots = conn.execute("SELECT id, plot_code FROM field_plots WHERE season_id=?", (rice,)).fetchall()
    base = {"T-PH": 105.0, "T-HD": 92.0, "T-YL": 520.0, "T-RS": 3.0, "T-GL": 2.0}
    for i, p in enumerate(plots):
        for tc, bv in base.items():
            conn.execute(
                """INSERT INTO phenotype_records(plot_id,trait_code,value_num,observer,observed_at,note)
                   VALUES (?,?,?,?,?,?)""",
                (p["id"], tc, bv + (i % 5) * 0.7, "seed_bot", now_iso(), "种子记载"),
            )

    # 玉米季骨架
    maize = season_ids["SQ-2025B"]
    for mv in conn.execute("SELECT id,code FROM varieties WHERE crop='玉米'").fetchall():
        role = "check" if "CK" in mv["code"] else "candidate"
        cur = conn.execute(
            """INSERT INTO trial_entries(season_id,variety_id,entry_role,created_at)
               VALUES (?,?,?,?)""",
            (maize, mv["id"], role, now_iso()),
        )
        for rep in (1, 2):
            conn.execute(
                """INSERT INTO field_plots(season_id,entry_id,plot_code,replicate_no,plot_role,area_m2)
                   VALUES (?,?,?,?,?,?)""",
                (maize, cur.lastrowid, f"P-B-{mv['code'][-2:]}-{rep}", rep, role, 25.0),
            )

    write_audit(conn, "system", "种子初始化", "db", {"plots": len(plots)})


# 启动时供 app 引用
def demo_login_hint() -> dict:
    return {
        "dispatcher_token_preview": issue_token("dispatcher", "dispatcher")[:20] + "...",
        "accounts": ["dispatcher/seedtrial", "observer/seedtrial"],
    }
