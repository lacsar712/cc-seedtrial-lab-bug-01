"""审定证书：正式须已封存 DUS；支持影子草案与升正。

修册取舍钉甲路径：封存齐套核验与正式证插入捆在同一数据库事务，
中途任一步失败则整笔回滚，正式证表无新行；不引入影子放行草案（乙路禁混修）。
"""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from auth import AuthHeader, require_dispatcher, require_user
from db import connect, now_iso, sealed_dus_for_variety, write_audit
from i18n_labels import decorate_cert_item
from policies import cert_lock_key

router = APIRouter(tags=["certificate"])

# 并发修段占位键：审定发证互斥（见 st_b01_race_rej）
MUTEX_PLACEHOLDER = "审定发证互斥"


class FormalCertIn(BaseModel):
    season_id: int
    variety_id: int
    conclusion: str = Field(min_length=2, max_length=200)


class DraftCertIn(BaseModel):
    season_id: int
    variety_id: int
    conclusion: str = Field(min_length=2, max_length=200)


class PromoteIn(BaseModel):
    season_id: int
    variety_id: int


def _next_cert_no(conn, season_id: int) -> str:
    n = conn.execute(
        "SELECT COUNT(*) c FROM certificates WHERE season_id=? AND cert_kind='formal'",
        (season_id,),
    ).fetchone()["c"]
    return f"CERT-{season_id}-{n + 1:04d}"


@router.get("/api/certificates")
def list_certs(authorization: AuthHeader, season_id: int | None = None):
    require_user(authorization)
    with connect() as conn:
        if season_id:
            rows = conn.execute(
                """SELECT c.*, v.code AS variety_code, v.name AS variety_name, ts.code AS season_code
                   FROM certificates c
                   JOIN varieties v ON v.id=c.variety_id
                   JOIN trial_seasons ts ON ts.id=c.season_id
                   WHERE c.season_id=? ORDER BY c.id DESC""",
                (season_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT c.*, v.code AS variety_code, v.name AS variety_name, ts.code AS season_code
                   FROM certificates c
                   JOIN varieties v ON v.id=c.variety_id
                   JOIN trial_seasons ts ON ts.id=c.season_id
                   ORDER BY c.id DESC LIMIT 200"""
            ).fetchall()
    return {"items": [decorate_cert_item(dict(r)) for r in rows]}


@router.post("/api/certificates/draft")
def draft_cert(body: DraftCertIn, authorization: AuthHeader):
    user = require_dispatcher(authorization)
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO certificates(season_id,variety_id,dus_id,cert_no,cert_kind,conclusion,created_at,created_by)
               VALUES (?,?,?,?,?,?,?,?)""",
            (body.season_id, body.variety_id, None, None, "draft", body.conclusion, now_iso(), user),
        )
        write_audit(conn, user, "审定草案", f"var:{body.variety_id}", {})
        conn.commit()
    return {"id": cur.lastrowid, "cert_kind": "draft"}


@router.post("/api/certificates/promote")
def promote_draft(body: PromoteIn, authorization: AuthHeader):
    user = require_dispatcher(authorization)
    with connect() as conn:
        sealed = sealed_dus_for_variety(conn, body.season_id, body.variety_id)
        if not sealed:
            raise HTTPException(409, "无已封存 DUS，不可升正审定证")
        drafts = conn.execute(
            """SELECT * FROM certificates WHERE season_id=? AND variety_id=? AND cert_kind='draft'""",
            (body.season_id, body.variety_id),
        ).fetchall()
        if not drafts:
            raise HTTPException(404, "无可升正草案")
        promoted = 0
        cert_no = _next_cert_no(conn, body.season_id)
        for d in drafts:
            conn.execute(
                """UPDATE certificates SET cert_kind='formal', dus_id=?, cert_no=?, created_by=?
                   WHERE id=?""",
                (sealed["id"], f"{cert_no}-P{d['id']}", user, d["id"]),
            )
            promoted += 1
        write_audit(conn, user, "草案升正", f"season:{body.season_id}", {"count": promoted})
        conn.commit()
    return {"promoted": promoted}


def _acquire_cert_mutex(conn, user: str, lock_key: str, reentrant: bool) -> bool:
    """原子抢占发证互斥键；落败只留争用痕，不写正式证册。

    reentrant=True（占位键「审定发证互斥」）：仅锁持有人本人可重入，
    外部会话已持锁则一律 409；
    reentrant=False（品种行级发证锁）：INSERT 即占位，同会话重复抢发也互斥。
    返回 True 表示本次新占（拒写时须由调用方释放），False 表示重入既有锁。
    争用痕独立提交，随后回滚未完成的发证事务，保证败方正式证零增。
    """
    holder_row = conn.execute(
        "SELECT holder FROM row_locks WHERE lock_key=?", (lock_key,)
    ).fetchone()
    if holder_row:
        if reentrant and holder_row["holder"] == user:
            return False
        write_audit(conn, user, "争用失败", lock_key, {"holder": holder_row["holder"]})
        conn.commit()
        raise HTTPException(409, "审定发证互斥锁被他人持有")
    try:
        conn.execute(
            "INSERT INTO row_locks(lock_key,holder,acquired_at,ttl_seconds) VALUES (?,?,?,?)",
            (lock_key, user, now_iso(), 300),
        )
    except sqlite3.IntegrityError as exc:
        write_audit(conn, user, "争用失败", lock_key, {"reason": "mutex_insert_lost"})
        conn.commit()
        raise HTTPException(409, "审定发证互斥，争用落败") from exc
    return True


@router.post("/api/certificates/post_formal")
def post_formal(body: FormalCertIn, authorization: AuthHeader):
    """甲路径：封存齐套核验、互斥占位与正式证插入捆同一事务。

    未封存 DUS 或互斥争用落败则整笔拒写，正式证零增；
    事务中途失败同样回滚，正式证表不留残行。
    """
    user = require_dispatcher(authorization)
    lock_key = cert_lock_key(body.season_id, body.variety_id)
    with connect() as conn:
        # 并发修段：先抢占位键「审定发证互斥」，再抢行级发证锁，败方仅留争用痕
        placeholder_new = _acquire_cert_mutex(conn, user, MUTEX_PLACEHOLDER, reentrant=True)
        rowlock_new = _acquire_cert_mutex(conn, user, lock_key, reentrant=False)
        sealed = sealed_dus_for_variety(conn, body.season_id, body.variety_id)
        if not sealed:
            # 拒写痕留库；只释放本次新占的锁，外部既有锁原样保留
            write_audit(
                conn,
                user,
                "正式发证拒写",
                lock_key,
                {"reason": "unsealed_dus", "placeholder": MUTEX_PLACEHOLDER},
            )
            if rowlock_new:
                conn.execute("DELETE FROM row_locks WHERE lock_key=?", (lock_key,))
            if placeholder_new:
                conn.execute(
                    "DELETE FROM row_locks WHERE lock_key=?", (MUTEX_PLACEHOLDER,)
                )
            conn.commit()
            raise HTTPException(409, "未封存 DUS，禁止正式审定证回写")
        try:
            before = conn.execute(
                """SELECT COUNT(*) c FROM certificates
                   WHERE season_id=? AND variety_id=? AND cert_kind='formal'""",
                (body.season_id, body.variety_id),
            ).fetchone()["c"]
            cert_no = _next_cert_no(conn, body.season_id)
            cur = conn.execute(
                """INSERT INTO certificates(season_id,variety_id,dus_id,cert_no,cert_kind,conclusion,created_at,created_by)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (
                    body.season_id,
                    body.variety_id,
                    sealed["id"],
                    cert_no,
                    "formal",
                    body.conclusion,
                    now_iso(),
                    user,
                ),
            )
            after = conn.execute(
                """SELECT COUNT(*) c FROM certificates
                   WHERE season_id=? AND variety_id=? AND cert_kind='formal'""",
                (body.season_id, body.variety_id),
            ).fetchone()["c"]
            if after != before + 1:
                # 账实联检失败：同事务回滚，正式证表无新行
                raise HTTPException(409, "正式证账实不符，整笔拒写")
            write_audit(
                conn,
                user,
                "正式审定发证",
                cert_no,
                {
                    "before": before,
                    "after": after,
                    "dus_id": sealed["id"],
                    "lock_key": lock_key,
                    "placeholder": MUTEX_PLACEHOLDER,
                },
            )
            # 发证完成：释放本次新占的全局占位键，避免跨品种/跨会话占住互斥口；
            # 品种行级锁保留，挡住同键重复发证
            if placeholder_new:
                conn.execute(
                    "DELETE FROM row_locks WHERE lock_key=?", (MUTEX_PLACEHOLDER,)
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    return {
        "id": cur.lastrowid,
        "cert_no": cert_no,
        "formal_before": before,
        "formal_after": after,
        "dus_id": sealed["id"],
    }
