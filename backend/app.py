"""种业田间试验审定台入口。"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from audit_svc import router as audit_router
from auth import AuthHeader, issue_token, require_user
from certificate_svc import router as cert_router
from compare_svc import router as compare_router
from dashboard_svc import router as dash_router
from db import connect, init_db, sha_password
from dus_svc import router as dus_router
from fieldbook_svc import router as fieldbook_router
from locks_svc import router as locks_router
from phenotype_svc import router as pheno_router
from plot_svc import router as plot_router
from report_svc import router as report_router
from stubs_molab import router as molab_router
from stubs_weather import router as weather_router
from trial_svc import router as trial_router

STATIC = Path(os.environ.get("SEEDTRIAL_STATIC", Path(__file__).resolve().parents[1] / "frontend"))

app = FastAPI(title="种业田间试验审定台", version="1.0.0")
app.include_router(trial_router)
app.include_router(plot_router)
app.include_router(pheno_router)
app.include_router(dus_router)
app.include_router(cert_router)
app.include_router(locks_router)
app.include_router(audit_router)
app.include_router(dash_router)
app.include_router(compare_router)
app.include_router(report_router)
app.include_router(fieldbook_router)
app.include_router(molab_router)
app.include_router(weather_router)


class LoginIn(BaseModel):
    username: str
    password: str


@app.on_event("startup")
def _startup():
    init_db()


@app.get("/api/health")
def health():
    return {"ok": True, "service": "seedtrial", "domain": "其它垂类·种业审定田间试验"}


@app.post("/api/auth/login")
def login(body: LoginIn):
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE username=?", (body.username,)).fetchone()
    if not row or row["password_hash"] != sha_password(body.password):
        raise HTTPException(401, "用户名或密码错误")
    token = issue_token(row["username"], row["role"])
    return {
        "token": token,
        "username": row["username"],
        "display_name": row["display_name"],
        "role": row["role"],
    }


@app.get("/api/auth/me")
def me(authorization: AuthHeader):
    return require_user(authorization)


if STATIC.is_dir():
    app.mount("/assets", StaticFiles(directory=str(STATIC)), name="assets")

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/login")
    def login_page():
        return FileResponse(STATIC / "index.html")
