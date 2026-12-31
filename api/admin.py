"""Local admin endpoints. Configure a random server-side bearer token."""
from typing import Literal
from pathlib import Path
from fastapi.responses import FileResponse
from api.auth import authorize
from api.schedule import schedule_status
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from api import jobs, reports
from fastapi import Request

router=APIRouter(prefix='/api/v1/admin')


@router.get("", include_in_schema=False)
def admin_page():
    page = Path(__file__).resolve().parents[1]/"frontend/dist/index.html"
    return FileResponse(page if page.is_file() else Path(__file__).with_name("admin.html"))


class RunRequest(BaseModel, extra="forbid"):
    mode: Literal["collect", "generate"] = "collect"
    confirm_spend: bool = Field(default=False, strict=True)
    max_calls: int = Field(default=900, ge=1, le=900, strict=True)
    request_key: str = Field(min_length=8,max_length=100,pattern=r'^[A-Za-z0-9_-]+$')


@router.post('/runs',status_code=202,dependencies=[Depends(authorize)])
def create_run(body: RunRequest):
    paid = body.mode == "generate"
    if paid != body.confirm_spend:
        raise HTTPException(422, "Confirm spending only for generation")
    try:
        return jobs.submit(body.request_key, body.mode, body.max_calls if paid else 0)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from None


@router.get('/runs',dependencies=[Depends(authorize)])
def list_runs():return jobs.rows()


@router.get('/runs/{identifier}',dependencies=[Depends(authorize)])
def get_run(identifier: str):
    if not re.fullmatch(r'[0-9a-f]{32}',identifier):raise HTTPException(404,'Run not found')
    job=jobs.rows(identifier)
    if not job:raise HTTPException(404,'Run not found')
    return job

@router.post('/runs/{run}/retry-translations', status_code=202, dependencies=[Depends(authorize)])
def retry(run: str, body: RunRequest, request: Request):
    if not body.confirm_spend or body.mode != "generate":
        raise HTTPException(422, "Confirm paid translation recovery")
    report = reports.load(request.app.state.runs, run)
    if report.get("run_status") != "incomplete" or not reports.gaps(report):
        raise HTTPException(409, "No missing translations to retry")
    if any(j["id"] == run and j["status"] == "running" for j in jobs.rows()):
        raise HTTPException(409, "Run still active")
    try:
        return jobs.submit(body.request_key, "retry", body.max_calls, run)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from None


@router.get("/schedule", dependencies=[Depends(authorize)])
def daily_schedule():
    return schedule_status()


@router.get("/sync", dependencies=[Depends(authorize)])
def sync_status(request: Request):
    return getattr(request.app.state, "sync", {"status": "Off · local sync key required"})
