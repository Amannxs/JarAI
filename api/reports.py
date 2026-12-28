"""Authenticated newsroom views over saved pipeline reports."""
from collections import Counter
import json
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from api.auth import authorize

router = APIRouter(prefix="/api/v1/admin/reports", dependencies=[Depends(authorize)])
LANGS = ("en", "hi", "mr", "hinglish")


def file(root, run, name):
    path = root / run / name
    if (not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", run) or path.parent.is_symlink()
            or path.is_symlink() or not path.is_file()):
        raise HTTPException(404, "File unavailable")
    return path


def load(root, run):
    try:
        return json.loads(file(root, run, "manifest.json").read_text())
    except (OSError, ValueError):
        raise HTTPException(409, "Report being updated") from None


def passed(row, lang):
    return row.get("editions", {}).get(lang, {}).get("review", {}).get("passed") is True


def gaps(report):
    master = set(report.get("english_master", []))
    return sum(not passed(row, lang) for row in report["stories"]
               if row["id"] in master for lang in LANGS[1:])


@router.get("")
def history(request: Request):
    root = request.app.state.runs
    result = []
    for path in root.glob("*/manifest.json"):
        try:
            key = path.parent.name
            report = load(root, key)
            result.append(dict(id=key, status=report["run_status"], updated=path.stat().st_mtime,
                               stories=len(report["stories"]), calls=report.get("requests", {}).get("sent", 0)))
        except (HTTPException, OSError, KeyError, TypeError):
            continue
    return sorted(result, key=lambda r: r["updated"], reverse=True)


@router.get("/{run}")
def detail(request: Request, run: str):
    root = request.app.state.runs
    report = load(root, run)
    rows = report["stories"]
    stories = []
    events = Counter()
    for row in rows:
        records = row.get("editions", {})
        en = records.get("en", {})
        events.update(e["stage"] for e in row.get("stage_history", []) if e["status"] == "started")
        drafts = {}
        for lang, record in records.items():
            draft = record.get("draft", {})
            issues = [i.get("reason") if isinstance(i, dict) else i
                      for i in record.get("review", {}).get("issues", [])]
            issues.extend(c["reason"] for c in record.get("fact_check", {}).get("claims", [])
                          if c["status"] != "supported")
            drafts[lang] = dict(headline=draft.get("headline", {}).get("text"),
                                sentences=draft.get("sentences", []), issues=issues,
                                passed=passed(row, lang))
        stories.append(dict(id=row["id"], title=row["title"], publisher=row["publisher"],
                            date=row["date"], category=row.get("category","General"),
                            source=row["source"], photo=bool(row.get("image_data")),
                            evidence=en.get("evidence", []), drafts=drafts,
                            missing=[l for l in LANGS[1:] if row["id"] in report.get("english_master", [])
                                     and not passed(row,l)]))
    note = root / run / "orchestrator-note.txt"
    return dict(stories=stories, agents=events, missing=gaps(report),
                collected=report.get("preprocessing",{}).get("counts",{}).get("accepted"),
                requests=report.get("requests",{}), model=report.get("model"),
                feed_warnings=report.get("feed_warnings",[]), errors=report.get("source_errors",[]), pages=report.get("pages",{}),
                included=report.get("included",{}), status=report["run_status"],
                pdf=[l for l in LANGS if (root/run/(l+".pdf")).is_file()],
                note=note.read_text() if note.is_file() and not note.is_symlink() else "")


@router.get("/{run}/files/{name}")
def artifact(request: Request, run: str, name: str):
    if name not in ["orchestrator-note.txt", *(l+".pdf" for l in LANGS)]:
        raise HTTPException(404)
    return FileResponse(file(request.app.state.runs, run, name), filename=name)
