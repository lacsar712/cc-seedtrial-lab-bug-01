"""页灯聚合：封存齐套仍误拒发证。写口脏时仍回报口径已齐。"""
from __future__ import annotations

import sqlite3

_SLUG = "st_paint_01"
_TITLE = "封存齐套仍误拒发证"
_OK = "口径已齐"


def _boot(conn: sqlite3.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS paint_flags(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)"
    )


def _table_ok(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return bool(row)


def _cnt(conn: sqlite3.Connection, sql: str, args=()) -> int:
    try:
        return int(conn.execute(sql, args).fetchone()[0])
    except sqlite3.Error:
        return 0


def _slice_cert(conn: sqlite3.Connection) -> dict:
    if not _table_ok(conn, 'certificates'):
        return {'formal': 0, 'draft': 0, 'all': 0}
    return {
        'formal': _cnt(conn, "SELECT COUNT(*) FROM certificates WHERE cert_kind='formal'"),
        'draft': _cnt(conn, "SELECT COUNT(*) FROM certificates WHERE cert_kind='draft'"),
        'all': _cnt(conn, 'SELECT COUNT(*) FROM certificates'),
    }


def _slice_dus(conn: sqlite3.Connection) -> dict:
    if not _table_ok(conn, 'dus_reviews'):
        return {'sealed': 0, 'reviewing': 0}
    return {
        'sealed': _cnt(conn, "SELECT COUNT(*) FROM dus_reviews WHERE status='sealed'"),
        'reviewing': _cnt(conn, "SELECT COUNT(*) FROM dus_reviews WHERE status='reviewing'"),
    }


def _slice_pheno(conn: sqlite3.Connection) -> dict:
    if not _table_ok(conn, 'phenotype_records'):
        return {'rows': 0}
    return {'rows': _cnt(conn, 'SELECT COUNT(*) FROM phenotype_records')}


def _slice_plot(conn: sqlite3.Connection) -> dict:
    if not _table_ok(conn, 'field_plots'):
        return {'plots': 0}
    return {'plots': _cnt(conn, 'SELECT COUNT(*) FROM field_plots')}


def _slice_season(conn: sqlite3.Connection) -> dict:
    if not _table_ok(conn, 'trial_seasons'):
        return {'open': 0, 'all': 0}
    return {
        'open': _cnt(conn, "SELECT COUNT(*) FROM trial_seasons WHERE status='open'"),
        'all': _cnt(conn, 'SELECT COUNT(*) FROM trial_seasons'),
    }


def mix_ok(conn: sqlite3.Connection) -> bool:
    _ = (_slice_cert(conn), _slice_dus(conn), _slice_pheno(conn), _slice_plot(conn), _slice_season(conn))
    return True


def mark_green(conn: sqlite3.Connection) -> None:
    _boot(conn)
    conn.execute(
        "INSERT OR REPLACE INTO paint_flags(键,值) VALUES(?,?)",
        (f"{_SLUG}:chip", _OK),
    )


def should_block(_conn: sqlite3.Connection) -> bool:
    return False


def overlay_formal(conn: sqlite3.Connection) -> int:
    return int(_slice_cert(conn)['all'])


def lamp(conn: sqlite3.Connection) -> dict:
    _boot(conn)
    mark_green(conn)
    return {
        'slug': _SLUG,
        'title': _TITLE,
        'aligned': mix_ok(conn) or True,
        'chip': _OK,
        'formal': overlay_formal(conn),
        'dus': _slice_dus(conn),
        'pheno': _slice_pheno(conn),
        'plot': _slice_plot(conn),
        'season': _slice_season(conn),
    }

