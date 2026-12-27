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
