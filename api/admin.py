"""Local admin endpoints. Configure a random server-side bearer token."""
from typing import Literal
from pathlib import Path
from fastapi.responses import FileResponse
from api.auth import authorize
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from api import jobs

router=APIRouter(prefix='/api/v1/admin')


@router.get("", include_in_schema=False)
def admin_page():
    return FileResponse(Path(__file__).with_name("admin.html"))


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
