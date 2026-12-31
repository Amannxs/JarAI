"""Read-only access to completed, locally generated four-language drafts."""
import base64
import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal, get_args

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel

Language = Literal["en", "hi", "mr", "hinglish"]
LANGS = get_args(Language)
PREFIX = "/api/v1/editions"
IDENTIFIER = re.compile(r"[a-zA-Z0-9_-]{1,100}")
JPEG = "data:image/jpeg;base64,"


class Summary(BaseModel):
    id: str
    label: str = "Private demo draft"
    dates: list[str]
    languages: list[Language]
    page_count: int
    story_count: int


class Story(BaseModel):
    id: str
    headline: str
    paragraphs: list[str]
    category: str
    publisher: str
    source: str
    date: str
    image_url: str | None


class Page(BaseModel):
    number: int
    stories: list[Story]


class Edition(Summary):
    language: Language
    pages: list[Page]
    pdf_url: str | None


@lru_cache(maxsize=4)
def read_run(folder, revision):
    # The manifest timestamp invalidates the cache when a run is updated.
    data = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    if data["run_status"] != "complete" or data["parity"]["unfilled"]:
        raise ValueError("Unfinished run")
    pages = data["parity"]["pages"]
    ids = [key for page in pages for key in page]
    if (not ids or not all(pages) or len(set(ids)) != len(ids)
            or sorted(ids) != sorted(data["parity"]["story_ids"])):
        raise ValueError("Invalid selection")
    rows = {r["id"]: r for r in data["stories"]}
    selected = {key: rows[key] for key in ids}
    for lang in LANGS:
        if data["pages"][lang] != len(pages) or data["included"][lang] != len(ids):
            raise ValueError("Inconsistent counts")
        layout = json.loads((folder / f"{lang}-layout.json").read_text(encoding="utf8"))
        if [[item["story_id"] for item in sheet["layout"]] for sheet in layout] != pages:
            raise ValueError("Inconsistent layout")
    for key, row in selected.items():
        records = row["editions"]
        if not IDENTIFIER.fullmatch(key) or records["en"]["fact_check"]["all_supported"] is not True:
            raise ValueError("Invalid story")
        for lang in LANGS:
            record = records[lang]
            if record["review"]["passed"] is not True or not record["draft"]["sentences"]:
                raise ValueError("Unapproved story")
            article(row, lang, folder.name)
    summary = Summary(id=folder.name, dates=sorted({r["date"] for r in selected.values()}),
                      languages=list(LANGS), page_count=len(pages), story_count=len(ids))
    return summary, pages, selected


def article(row, lang, run):
    draft = row["editions"][lang]["draft"]
    lines = [s["text"] for s in draft["sentences"]]
    image = None
    if row.get("image_data", "").startswith(JPEG):
        image = f"{PREFIX}/{run}/images/{row['id']}"
    return Story(id=row["id"], headline=draft["headline"]["text"],
                 paragraphs=[" ".join(lines[i:i+3]) for i in range(0, len(lines), 3)],
                 category=row["category"], publisher=row["publisher"],
                 source=row["source"], date=row["date"], image_url=image)


def create_app(root: Path):
    from api.report_sync import lifespan
    app = FastAPI(lifespan=lifespan, title="JarAI private reader", version="1.0")
    root = root.resolve()
    from api.admin import router
    from api.auth import authorize, router as auth_router
    app.include_router(auth_router)
    app.include_router(router)
    from api.reports import router as reports
    from fastapi.staticfiles import StaticFiles
    app.state.runs = root
    app.include_router(reports)
    dist = Path(__file__).resolve().parents[1]/"frontend/dist"
    app.mount("/reader", StaticFiles(directory=Path(__file__).resolve().parents[1]/"reader", html=True))
    app.mount("/admin-assets", StaticFiles(directory=dist, check_dir=False))

    @app.get("/admin", include_in_schema=False)
    def admin_entry():
        from fastapi.responses import RedirectResponse
        return RedirectResponse("/api/v1/admin")

    @app.get("/healthz")
    def health():
        return {"status":"ok"}

    @app.middleware("http")
    async def private_cache(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Cache-Control"] = "private, no-store"
        return response

    def load(run):
        folder = root / run
        try:
            if not IDENTIFIER.fullmatch(run) or folder.is_symlink():
                raise ValueError()
            files = [folder / "manifest.json", *(folder / f"{l}-layout.json" for l in LANGS)]
            if any(p.is_symlink() for p in files):
                raise ValueError()
            return read_run(folder, tuple(p.stat().st_mtime_ns for p in files))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(404, "Edition unavailable") from None

    @app.get(PREFIX, dependencies=[Depends(authorize)])
    def editions() -> list[Summary]:
        results = []
        for path in root.glob("*/manifest.json"):
            try:
                results.append(load(path.parent.name)[0])
            except HTTPException:
                continue
        return sorted(results, key=lambda item: (item.dates, item.id), reverse=True)

    @app.get(PREFIX + "/{run}/images/{story_id}", dependencies=[Depends(authorize)])
    def image(run: str, story_id: str):
        row = load(run)[2].get(story_id, {})
        raw = row.get("image_data", "")
        if raw.startswith(JPEG):
            try:
                content = base64.b64decode(raw[len(JPEG):], validate=True)
                if content.startswith(b"\xff\xd8\xff"):
                    return Response(content, media_type="image/jpeg")
            except ValueError:
                pass
        raise HTTPException(404, "Photo unavailable")

    @app.get(PREFIX + "/{run}/{lang}", dependencies=[Depends(authorize)])
    def edition(run: str, lang: Language) -> Edition:
        summary, pages, rows = load(run)
        pdf = root / run / f"{lang}.pdf"
        return Edition(**summary.model_dump(), language=lang,
                       pages=[Page(number=i, stories=[article(rows[k], lang, run) for k in keys])
                              for i, keys in enumerate(pages, 1)],
                       pdf_url=f"{PREFIX}/{run}/{lang}/pdf" if pdf.is_file() and not pdf.is_symlink() else None)

    @app.get(PREFIX + "/{run}/{lang}/pdf", response_class=FileResponse, dependencies=[Depends(authorize)])
    def download(run: str, lang: Language):
        load(run)
        pdf = root / run / f"{lang}.pdf"
        if pdf.is_symlink() or not pdf.is_file():
            raise HTTPException(404, "PDF unavailable")
        return FileResponse(pdf, media_type="application/pdf", filename=f"JarAI-{run}-{lang}.pdf")

    return app


app = create_app(Path(os.getenv("JARAI_RUNS_DIR", Path(__file__).resolve().parents[1] / "data/runs")))
