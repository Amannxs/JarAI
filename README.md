# JarAI

JarAI builds source-linked English, Hindi, Marathi and Hinglish newspaper drafts for a private student demo. The current implementation runs from the command line. The REST API, dashboard and reader are planned.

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

## Local admin job prototype

Set a random server-side `JARAI_ADMIN_TOKEN` of at least 32 characters. Start the API and run `python -m api.jobs` in a separate terminal. Authorized requests use the bearer token. POST `/api/v1/admin/runs` with a unique `request_key` to queue free collection. GET the same path or append the job ID for status. Repeat the same key to retrieve the original job. Only one job may be queued or running. The worker uses a single-host lock and marks interrupted runs after a restart.

This prototype only collects sources without paid Claude calls. Completion means collection finished, not that an edition was generated. Per-stage progress, paid jobs and browser login remain to be implemented. Keep the API on localhost until authentication and deployment controls are completed.
