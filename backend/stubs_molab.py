"""分子标记实验室空桩（501）。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from auth import AuthHeader, require_dispatcher

router = APIRouter(prefix="/api/stubs/molecular_lab", tags=["stubs"])


class MarkerIn(BaseModel):
    variety_code: str
    marker_panel: str = "SSR-24"


@router.get("/")
def stub_info():
    return {
        "module": "molecular_lab_bridge",
        "status": "not_implemented",
        "hint": "分子标记实验室尚未接入审定台",
    }


@router.post("/run_panel")
def run_panel(body: MarkerIn, authorization: AuthHeader):
    require_dispatcher(authorization)
    raise HTTPException(501, "分子标记实验室未实现，无法出具指纹报告")


@router.get("/reports")
def list_reports(authorization: AuthHeader):
    require_dispatcher(authorization)
    raise HTTPException(501, "分子标记报告目录未接入")
