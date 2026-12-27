# JarAI

A student project exploring sentence-level evidence in a Marathi, Hindi, English and Hinglish newspaper. This repository contains feasibility tests. The publishing app is still planned.

## Start here

- [Team notes in Hinglish](docs/notes/) and [proposed build plan](docs/notes/07-plan.txt)
- [Source snapshot](reports/sources.csv) and [repeat check](reports/live.csv). See [limits and reuse review](docs/notes/04-sources.txt) before interpreting counts.
- [Read and score the 20 Marathi drafts](reports/marathi-review.txt) against the [ten dated fact notes](reports/pilot.tsv).
- [Research and evaluation protocol](docs/stage-1.md)

Python 3.10+ with standard library only. Run from the repository root.

```sh
python3 -m unittest discover -s scripts
python3 scripts/review.py
python3 scripts/check_sources.py
```

The last command contacts public indexes and skips restricted endpoints. Source availability changes. Keep private data outside Git. The optional model pilot uses a saved ANTHROPIC_API_KEY and can incur charges. Read [pilot notes](docs/notes/05-models.txt) before running it.

## Automated daily edition prototype

Run `python3 app/pipeline.py --today --limit 8 --languages en hi mr hinglish --spend` to collect current India-date news and generate source-linked draft editions. This uses Anthropic Haiku and costs API credits. `ANTHROPIC_API_KEY` must be set. Install Pillow, Playwright, PyMuPDF and Chromium with Devanagari fonts for image and PDF generation. Output appears under ignored `data/runs/`. Without `--spend`, collection is free and no model requests or PDFs are made. `scripts/daily_edition.sh` runs up to 30 stories in four languages, subject to feed availability.

Source coverage currently includes Mahasamvad, UN News and DW World RSS feeds. UN and DW RSS summaries are short, so international drafts are correspondingly short. Only available feed items are collected. Category matching and ordering are basic heuristics, and retrieval uses local character trigrams. Each model claim includes a retrieved passage ID. This validates ID references, not factual accuracy. An English draft is built from retrieved evidence, then the other editions are translated from that draft. A Claude review checks each draft against evidence and the English version. Failed reviews are excluded from the PDF and recorded in the manifest. Automated review can miss mistakes and all drafts require human review. Images, drafts and original materials need rights and editorial review before publication. Review `manifest.json` for errors and partial editions. This script does not itself run at a scheduled time. A persistent scheduler with the key configured is required for daily runs.

The manifest records each review verdict and the measured PDF page counts against the 5–6 page target. The target depends on available source material and is not guaranteed. More sources, event deduplication and layout work remain necessary.
