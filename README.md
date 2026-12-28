# JarAI

JarAI builds source-linked English, Hindi, Marathi and Hinglish newspaper drafts for a private student demo. The current implementation runs from the command line. FastAPI serves saved editions and a local admin console. The React admin dashboard is available locally. The standalone reader UI is planned.

[Hinglish folder guide](docs/notes/58-folder-guide.txt)

## Setup

Use Python 3.10+ on Linux with Chromium at `/usr/bin/chromium` and Devanagari fonts for print rendering. Run from the repository root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
PYTHONPATH=app:scripts python -m unittest discover -s tests
```

For optional local E5 retrieval with FAISS, install the additional packages and download the model once.

```sh
python -m pip install -r requirements-semantic.txt
python app/semantic.py --setup
```

## Run the pipeline

`scripts/daily_edition.sh` collects today's feeds using India time, prepares evidence and ranks candidates without Claude calls. It enables semantic retrieval when the local model files exist. Feed availability varies. The script requires an external scheduler for unattended daily use.

For paid generation, set `ANTHROPIC_API_KEY` in the environment and run `scripts/daily_edition.sh --spend`. The defaults are 48 candidates, up to 12 replacements and 900 requests including retries. This limit counts requests, not dollars. The optional `--unlimited-calls` removes the request limit.

The orchestrator checks the English draft against source passages before translation. Editions share the same story IDs and page order. Review failures or insufficient material can leave a run incomplete. The target is 8–10 pages.

## Inspect results

Open `data/runs/RUN_ID/manifest.json` and `orchestrator-note.txt` for status, coverage, errors and request counts. Paid runs can also produce HTML, PDFs and layout files. Keep generated data and credentials outside Git.

- List manual reviews with `python app/review_queue.py data/runs/RUN_ID list`.
- Inspect evidence with `python app/review_queue.py data/runs/RUN_ID show STORY_ID en`.
- Retry missing translations from a trusted local run with `python app/recover_translations.py data/runs/RUN_ID/manifest.json --spend`. This uses credits and writes a separate recovery folder.

Source support alone cannot establish independent truth. Review facts, translations and reuse rights for articles and photos before publication.

## Private reader API

After installing requirements, run from the repository root in the activated environment.

```sh
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for interactive examples. The default folder is `data/runs`. Set `JARAI_RUNS_DIR` to the parent of saved run folders to test another collection. A fresh checkout has no saved editions. For the historical six-page sample in the development workspace, use `JARAI_RUNS_DIR=data/unlimited-test python -m uvicorn api.main:app`.

- GET `/api/v1/editions` lists completed four-language demo runs.
- GET `/api/v1/editions/{run}/{lang}` returns pages in print order. Use en, hi, mr or hinglish and preserve the story ID when switching.
- GET `/api/v1/editions/{run}/images/{story_id}` serves the saved JPEG.
- GET `/api/v1/editions/{run}/{lang}/pdf` downloads the saved PDF.

The API uses the manifest and all four layout files. Missing PDFs or photos can have null links. Invalid languages return 422. Unknown or unavailable resources return 404. This local preview exposes machine-reviewed drafts without login. Keep it on loopback until access controls and editorial publication approval are implemented.

## Local admin dashboard

Build the React interface with Node 22.12+ before starting FastAPI.

```sh
npm ci --prefix frontend
npm run build --prefix frontend
```

FastAPI serves the build at the existing admin URL. Without a build, the basic console remains available. Rebuild after changing frontend files. To review the saved demo on the development machine, set `JARAI_RUNS_DIR=data/unlimited-test` in both terminals. A fresh clone starts with an empty report list.

Overview shows all selected candidates, including replacements. Edition counts refer to the stories actually included in the PDFs. Review desk shows drafts, evidence and issues. Coverage shows source counts and recorded agent starts. Editions provides admin access to partial and completed files. Run history separates job records from saved reports. Missing translations on incomplete runs can be retried as a new paid job. The original folder is preserved.


With the virtual environment active, run `python -m api.auth` to create an admin or reset its password. A reset revokes existing sessions. Use at least 12 characters. There are no default credentials.

Start `python -m uvicorn api.main:app --host 127.0.0.1 --port 8000` and run `python -m api.jobs` in another terminal on the same Linux host. Open http://127.0.0.1:8000/api/v1/admin. Both processes must share the SQLite file (`JARAI_JOBS_DB`, default `data/jobs.sqlite3`) and the same `JARAI_RUNS_DIR`. Only the worker needs the Anthropic key. Keep the local demo private. Reader routes still serve machine-reviewed drafts without login.

The console polls active jobs every two seconds. Collection is free. Paid generation requires explicit confirmation and uses the daily script with at most 900 requests. This is a request count, not a billing estimate. The active job shows the latest agent event and review counts. Request counts update at pipeline checkpoints. The worker records partial results in the run folder. A restarted worker marks interrupted jobs and does not replay them automatically.

Under `/api/v1/admin`, POST JSON to `/login` with username and password. Send `X-JarAI-Admin: 1` on login and cookie-authenticated POSTs. POST `/logout` revokes the eight-hour session. Scripts can instead use a bearer token set via `JARAI_ADMIN_TOKEN` (at least 32 random characters). Never ship this token to the browser.

POST `/runs` with a unique request_key for free collection. Paid requests also require mode "generate" and confirm_spend true. Optional max_calls accepts 1–900. GET `/runs` lists recent jobs and GET `/runs/{id}` includes progress. Reusing a key returns the same job for matching options. Conflicts return 409. A collection_complete result has no newspaper. A complete generation is available under the same ID in the private reader API.

## Newspaper reader

[Open the four-language GitHub Pages demo](https://amannxs.github.io/JarAI/). The gh-pages branch contains a static snapshot of reader/ with fictional stories. Changes on main require a separate update to that branch.

For saved private drafts, start FastAPI and open http://127.0.0.1:8000/reader/ to use the edition archive, sources and PDF downloads.
