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
