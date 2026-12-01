"""田间气象站空桩（501）。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from auth import AuthHeader, require_user

router = APIRouter(prefix="/api/stubs/weather_station", tags=["stubs"])


@router.get("/")
def stub_info():
    return {
        "module": "field_weather_station",
        "status": "not_implemented",
        "hint": "田间气象同步留作后续扩展",
    }


@router.get("/daily")
def daily(authorization: AuthHeader, station_id: str = "WS-01"):
    require_user(authorization)
    raise HTTPException(501, f"气象站 {station_id} 未接入")


@router.post("/sync")
def sync(authorization: AuthHeader):
    from auth import require_dispatcher

    require_dispatcher(authorization)
    raise HTTPException(501, "气象同步任务未实现")
