"""Local admin endpoints. Configure a random server-side bearer token."""
import hmac
import os
import re
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from api import jobs

router=APIRouter(prefix='/api/v1/admin')


def authorize(authorization: str = Header(default='')):
    expected=os.getenv('JARAI_ADMIN_TOKEN','')
    supplied=authorization.removeprefix('Bearer ') if authorization.startswith('Bearer ') else ''
    if len(expected)<32 or not hmac.compare_digest(expected,supplied):
        raise HTTPException(401,'Admin authorization required')


class RunRequest(BaseModel):
    request_key: str = Field(min_length=8,max_length=100,pattern=r'^[A-Za-z0-9_-]+$')


@router.post('/runs',status_code=202,dependencies=[Depends(authorize)])
def create_run(body: RunRequest):
    try:return jobs.submit(body.request_key)
    except RuntimeError:raise HTTPException(409,'A run is already active') from None


@router.get('/runs',dependencies=[Depends(authorize)])
def list_runs():return jobs.rows()


@router.get('/runs/{identifier}',dependencies=[Depends(authorize)])
def get_run(identifier: str):
    if not re.fullmatch(r'[0-9a-f]{32}',identifier):raise HTTPException(404,'Run not found')
    job=jobs.rows(identifier)
    if not job:raise HTTPException(404,'Run not found')
    return job
