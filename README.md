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

The last command contacts public indexes and reports available results and access errors. Source availability changes. Keep private data outside Git. The optional model pilot uses a saved ANTHROPIC_API_KEY and can incur charges. Read [pilot notes](docs/notes/05-models.txt) before running it.

## Automated daily edition prototype

Run `python3 app/pipeline.py --today --limit 8 --languages en hi mr hinglish --spend` to collect current India-date news and generate source-linked draft editions. This uses Anthropic Haiku and costs API credits. `ANTHROPIC_API_KEY` must be set. Install Pillow, Playwright, PyMuPDF and Chromium with Devanagari fonts for image and PDF generation. Output appears under ignored `data/runs/`. Without `--spend`, collection is free and no model requests or PDFs are made. `scripts/daily_edition.sh` defaults to collection only. Paid processing requires an explicit `--spend`. The daily wrapper targets 48 reports per edition and allows up to 12 extra ranked candidates within a ceiling of 900 model requests including retries. This is a request limit, not a dollar cap. Identical valid responses from new runs are reused from the ignored local model cache.

Source coverage currently includes Mahasamvad, UN News and DW World RSS feeds. UN and DW RSS summaries are short, so international drafts are correspondingly short. Only available feed items are collected. Category matching and ordering are basic heuristics, and retrieval uses local character trigrams. Each model claim includes a retrieved passage ID. This validates ID references, not factual accuracy. The daily pipeline uses Claude Haiku 5.5. It finishes English processing across the selection and records the reviewed story IDs in `english_master` before starting Hindi, Marathi and Hinglish translations. The English reviewer checks source evidence. The translation reviewer checks the meaning of every translated line against the approved English master. Automated review can miss mistakes and all drafts require human review. Images, drafts and original materials need rights and editorial review before publication. Review `manifest.json` for errors and partial editions. This script does not itself run at a scheduled time. A persistent scheduler with the key configured is required for daily runs.

The manifest records each review verdict and the measured PDF page counts against an 8–10 page target. The target depends on available source material and is not guaranteed. More sources, event deduplication and layout work remain necessary.

The preprocessing audit in each new manifest records invalid records, duplicate URLs and same-publisher, same-date titles. Tracking parameters are removed for URL comparisons. Matching titles from different publishers are retained and flagged as potentially related, not independently verified. The time window uses India calendar dates, so `--hours` does not represent exact rolling hours. Image availability and reuse rights remain subject to review.

Each run writes an ignored `evidence-index.json` snapshot and its SHA-256 in the manifest. Source-scoped local trigram retrieval gives the editor passages with stable IDs, source URL, date and publisher. The snapshot holds only the text supplied by the source adapters. Passage references are not proof of factual support. Cross-language semantic retrieval and independent corroboration remain future work.

Ranking uses transparent local keyword, recency, source-detail and diversity heuristics. The manifest records scores, signals, tentative page positions and selected status. These rankings are uncalibrated and need editorial evaluation. Keywords and source text are not independently verified, and a candidate's final page can change after review.

The English editorial agent checks retrieved passage provenance, requests a sourced headline and claim-level evidence IDs, and groups claims into paragraphs for print. A short source may only support a short article. Automated checks do not establish truth or replace editorial review.

The English draft now goes through a claim-level Claude source-support check before English review and translation. Contradicted or insufficient claims block that story's translation. Exact headline matches from other publishers are only candidate evidence. Source independence and truth are not automatically established. The dedicated translation stage retains claim evidence IDs and still needs human review. These checks use additional model requests.

Daily runs also support a local review queue. `python app/review_queue.py data/runs/RUN_ID list` lists review status, `show STORY_ID en` displays the draft and evidence, and `decide STORY_ID en approved --reviewer "Team" --note "Checked source"` records a human decision. Run `export en` to render currently approved items that also passed AI review. Decisions become stale if relevant content changes. These exports remain drafts and require source and image rights review.

The daily prototype includes user-selected RSS feeds from the supplied ZIP for the private student demo. `--exclude-private-sources` omits them. It reads feed descriptions rather than article pages, retains attribution and marks reuse rights unverified. Source and image permissions and the applicability of publisher terms remain to be reviewed, especially before public deployment. Feed entries do not equal unique events and image URLs do not guarantee usable images.

Every run writes an `orchestrator-note.txt` summary beside `manifest.json`, including counts, request usage, page counts and incomplete status. The note is generated locally without a model call. If a run stops after its folder is created, the pipeline attempts to save a partial note and manifest.

The print renderer measures stories and photos on a six-column grid. It tries shorter stories in free space and moves overflow onto additional sheets. Smaller editions combine sections. A dedicated opinion section requires explicitly tagged material. The renderer never invents columns or scores to fill space. Each generated PDF has an adjacent language-specific layout JSON with page order, story IDs and measured positions. The HTML view reflows for screens and includes expandable source evidence.

### Local multilingual search and event candidates

From the project root with Python 3.12 and the existing application dependencies, run these commands once.

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements-semantic.txt
.venv/bin/python app/semantic.py --setup
```

Setup downloads the pinned tokenizer and quantized ONNX weights for intfloat/multilingual-e5-small from Hugging Face. Encoding and search run locally. To build from a saved run and search it without Claude, substitute the actual run folder below.

```sh
.venv/bin/python app/semantic.py --build data/runs/RUN_ID/evidence-index.json
.venv/bin/python app/semantic.py --query "drinking water shortage"
.venv/bin/python -m unittest discover -s app
```

The daily wrapper enables semantic processing when both model files exist. Direct pipeline calls use `--semantic`. The daily index lives in the run folder. Pass `--folder data/runs/RUN_ID` with `--query` to search that run. Use only trusted local FAISS files. Keep passages.json and passages.faiss together.

Drafting ranks up to six passages from the original article using headline similarity. Events.json (filename `events.json`) lists tentative same-day groups across publisher labels. The heuristic checks headline similarity, first body passage similarity, shared words, digits and a short place alias list. Thresholds are experimental. Similarity cannot establish independent reporting. Groups and exact-title matches provide comparison passages for fact checking. Before drafting, close same-day titles with matching numbers and negation flags are filtered, using a lower overlap threshold inside an event group. See `duplicate_reports` for skipped IDs. These matches cannot establish truth.

### Comparing publishers and institutional sources

The daily wrapper enables `--official`. RBI, NASA, WHO and PIB RSS adapters collect comparison material only. The local date window applies to both primary articles and comparison feeds. Missing timestamps, unexpected hosts and conflicting WHO URL dates are excluded. RBI timestamps without a zone are interpreted as Indian local time. A source can return no usable items. Check `preprocessing.official_feeds` in the manifest for item counts, exclusions and fetch errors.

Run `.venv/bin/python app/pipeline.py --official --semantic --hours 72 --limit 100` for a collection-only audit with local model files installed. The filter uses India calendar dates. The `comparison` summary and each story's `comparison_sources` show the available matches before any paid calls. Up to three other publishers contribute their headline and first distinct passage per selected article. Publisher and URL host must both match the institutional registry for an official label. Publisher labels can share ownership or syndication. The checker is instructed to compare event details and surface material conflicts. A supported verdict without any primary passage citation is downgraded to insufficient. Independent verification remains `not_established`.

### Corrections and replacement stories

The master holds contradicted drafts. For insufficient evidence it searches the same article again. For correctable evidence gaps or review issues it requests up to two revisions per draft. An unchanged revision ends that correction loop. A failed translation can get one fresh translation from the English master with its own review and correction loop. Each English revision needs another fact check and review. Translations must preserve English claim order and citations and pass language validation and review. The manifest records prior versions in `revisions` and the reasoning supplied by the checker in individual verdicts. The evidence score reports the percentage of supported headline and sentence claims, cited publishers and whether an institutional passage was cited. It does not estimate truth probability or override a failed check.

The daily wrapper sets `--max-replacements 12`. Direct pipeline calls default to zero additional candidates. Next-ranked candidates outside already attempted semantic groups fill missing English slots first. If capacity remains, up to two reviewed English reserves may be prepared before translations. When a story fails in any requested language, a reserve must pass in every requested language before replacing it across all editions. Even unused reserves can cost English processing calls.

### Matching multilingual editions

The translation reviewer reads the headline and full body, line by line. It produces an English back translation, a reason and a verdict for each line. The same model performs these steps in one request. Only equivalent lines pass. Missing or malformed checks cannot approve an article. Language and citation checks remain mandatory.

All requested editions share one list of story IDs and images. The renderer measures each language independently, then reconciles page breaks if needed. Check `manifest.json` under `parity` for final story IDs, pages, blocked languages and unfilled slots. Unfilled slots make the run incomplete, even when the shared draft PDFs reach eight pages.

To retry failed translations from a trusted local four-language run, use `.venv/bin/python app/recover_translations.py data/runs/RUN_ID/manifest.json --spend`. This costs credits and defaults to 240 requests. Append `--unlimited-calls` to remove the request ceiling. The command reuses existing approvals, including the original source checks. It writes a sibling recovery folder and leaves the source run intact. It does not collect new stories. Use the original run folder for retrieval indexes and source errors.
