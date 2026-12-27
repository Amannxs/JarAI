# JarAI | Stage 1 review and decisions

**For team and guide review.** The submitted synopsis is approved. The proposed wording in [the guide draft](synopsis.md) leaves the original unchanged. A research paper is required. Review and final dates are unknown. No implementation results are claimed.

## What is new in JarAI?

JarAI proposes one human-approved newspaper in Marathi, Hindi, English and Hinglish where readers can trace each factual sentence to the exact passages used across languages. The research contribution to test is whether combining explicit evidence links, deterministic checks and a separate language review reduces unsupported Marathi claims without discarding useful facts.

This is a proposed contribution. The references below do not establish a world-first claim.

## Research check

| Work | What it does | Implication for JarAI |
|---|---|---|
| [AI-Press, 2024](https://arxiv.org/abs/2410.07561) | Retrieves material, drafts releases, uses reviewers and rewriters and simulates feedback. | Figure 1 captures retrieval and rewriting. Credit the prior work and omit simulated readers from the evidence evaluation. |
| [Agent Newsroom, 2026](https://aclanthology.org/2026.acl-long.1149/) | MAS-TLS coordinates reporters, balances coverage and reconciles duplicates in a chronological event timeline under resource limits. | Figure 1 lists real mechanisms but omits the task. Label it “timeline summarization” and distinguish event consolidation from filtering duplicate feeds. |
| [ALCE, 2023](https://arxiv.org/abs/2305.14627) | Evaluates generation with citations, including citation quality. | Citations are established work. Measure both whether evidence is present and whether it supports the claim. |
| [MahaNews](https://arxiv.org/abs/2404.18216) | Classifies Marathi headlines and longer news documents. | The supplied Text/Label files can test categories. They lack dated evidence annotations. |
| [MahaSum](https://arxiv.org/abs/2410.09184) | Provides Marathi summarization data and BART baselines. | Fluent summaries can still contain unsupported claims. |
| [IndicClaimBuster](https://aclanthology.org/2025.ijcnlp-long.133/) | Pairs claims and evidence in English, Hindi, Bengali and mixed Hindi-English. | No Marathi in this dataset. Build a hand-labelled Marathi test set. |
| [FactDRIL](https://arxiv.org/abs/2102.11276) | Collects fact-checks in several languages including Marathi. | Marathi fact-check data exists. Its labels answer a different question from support by a specified passage. |

## Synopsis audit and panel decisions

The problem statement assumes single prompts perform worse. Treat that as a hypothesis. A false source can support a sentence. The reader should see “supported by this source” and the source date. Remove promises of reliable truth detection. The objectives mention Marathi alone, the outcomes name four languages, and automatic publication conflicts with human approval. Align all three sections. Flag the printed “AI-Pawered” spelling for guide approval before changing any official title.

| Decision and competing views | Recommendation for Stage 2 |
|---|---|
| Independent editions can sound natural but may report different numbers. Literal translation saves work but can distort names or attribution. | Build one set of short claims and evidence IDs. Draft Marathi first and render the same facts in the other three languages. Review each language separately. Assume Roman-script Hinglish. Hold a version if any assertion changes. |
| The AI designer wants flexible agent planning. The tester needs reproducible runs within USD 5. | Start with Python calling the Anthropic SDK directly for writer and reviewer roles. Log model, prompt version, input passages and token use. Code handles feeds, ranking, duplicate links and layout. A second Claude call can repeat the same error. Compare against human labels. |
| Keyword matching is cheap and transparent but misses paraphrases. Vector search can match across languages but adds setup and false matches. | Start with SQLite and simple word matching on same-language passages within a dated event group. Compare against multilingual embeddings on labelled examples before adding a vector index. Never retrieve unrelated training articles as evidence. |
| A full web stack supports concurrent editors but adds deployment work. One local app is easier to demonstrate. | Try FastAPI, SQLite, HTML templates and CSS with local Devanagari fonts. Test on the 16 GB Ryzen 5 laptop without assuming GPU acceleration. |
| Public generation is convenient but lets visitors consume credits. Saved editions cannot refresh themselves. | Keep generation and approvals private. Publish only an approved static copy after rights review and team approval. Bundle permitted evidence and fonts for offline use. A new Claude run needs network access. |
| Editors want both sides of a dispute. Readers can mistake false balance for verification. | Keep both passages internally, check dates and scope, and block unresolved conflicts. Allow a human to publish two specifically attributed statements only if each attribution is supported and publication is safe. |

[AutoGen](https://github.com/microsoft/autogen) now carries an archive notice and recommends Microsoft Agent Framework. Omit AutoGen. [NewsAPI](https://newsapi.org/pricing) lists a 24-hour delay and development-only use on the free plan. Exclude that plan from public deployment. Replace Ollama in Figure 1 with direct Anthropic access. Show the two papers as influences beside the pipeline.

**Suggested Figure 1 flow**

Permitted feeds → clean and group → classify and rank → retrieve passages → draft linked claims → check names, numbers, dates and meaning → render and recheck four languages → human approval → saved newspaper. Failed checks return to editing. A changed sentence invalidates its approval.

## Feature decisions

| Priority | Decision and reason |
|---|---|
| Must have | A. Every factual sentence including factual headlines opens its original passage, publisher, date and URL. Split compound claims and require support for every part. Block missing evidence. |
| Must have | B. Repeatable comparison and checker evaluation. C. Classic columns on laptops and one readable column on phones in all four languages. D. Approve, edit or reject before publication. |
| Must have | F. Detect and display opposing passages to editors. Only show both versions to readers under the attributed reporting rule above. |
| If time remains | E. Nandurbar edition if multiple independent permitted sources repeatedly cover the same local events. G. A dedicated PDF if basic browser printing proves inadequate. |
| Skip | Native apps, extra languages, social features, training a large model, simulated reactions and unattended publishing add work outside the research question. |

Use short original summaries and only permitted excerpts. Check publisher terms, robots rules and reuse rights separately. Treat fetched content as untrusted data. Flag crime, communal, election, court and health coverage. Exclude victim and child identities from headlines, text and visible evidence. Withhold unsafe passages. Use licensed images or none. Include an AI disclosure and a working correction channel before public release.

## Measurement plan

All figures below are proposed targets or sample sizes. **Every outcome is to be measured.**

| Question | Test and proposed criterion |
|---|---|
| Are links complete? | Open every published factual sentence in each language. Require 100% to resolve to permitted dated evidence, including offline. Independently count actually supported claims. |
| Does checking help? | Freeze about 30 Marathi story bundles. Compare a single prompt, pipeline without checker and full pipeline before human edits. Hold model, source bundle and output length instructions fixed. Randomize anonymous outputs for two judges. Report unsupported claims divided by all factual claims, wrong names/dates/numbers, and retained reference facts divided by eligible reference facts. Aim for lower unsupported rate than both alternatives with at most 5 percentage points loss in retention. Report actual differences even if worse. |
| Can the checker detect errors? | Create 150–200 Marathi pairs with valid claims and changed names, dates, numbers and places. Include natural errors and conflicts. Split by event before tuning. Two independent labels per pair. Report raw agreement and Cohen’s kappa, a chance-adjusted agreement measure, before resolving disputes. On untouched events count caught errors, missed errors and false alarms, plus precision and recall. |
| Do versions agree? | For 10 stories compare all four versions against the same evidence. Count changed entities, amounts, dates and attribution per language. Require zero unresolved changes for publication. Report Marathi research separately from this smaller audit. |
| Can readers use it? | Test phone and laptop layouts, keyboard navigation and offline reload. Ask readers to locate proof and rate clarity from 1–5. Target at least 4/5 mean and report sample size by language. |
| Is it affordable and safe? | Log elapsed time, retries and actual token charges per edition. Include pilot and experiments in USD 5 total. Require zero unapproved publications, including after edits or failed calls. |

**Budget gate.** Stage 2 compares two available Claude models on the same ten permitted Marathi items. Verify current prices and estimate a maximum per call before spending. Reserve funds for the demo, cache repeated inputs where appropriate and stop before exceeding the cap. If the full study cannot fit, report the shortfall before changing budget or sample size. Never count cached outputs as fresh runs.

**Two suggested improvements** (rough engineering estimates). Add a changed-number demonstration that visibly blocks a draft, about 2 hours, by cutting decorative animations. Add a saved edition record with source IDs, model versions, prompt versions and approvals, about 3 hours, by deferring custom PDF styling. This makes a viva failure reproducible without live API access.

## Viva checkpoints

- Can two publishers prove a claim? They may repeat one wire report. Trace the origin and state the limits of the evidence.
- Can a sentence have a link and still be wrong? Yes. A passage can name the right event and give a different amount. Test each assertion.
- Why evaluate before approval? Human corrections could conceal checker failures. Report the approved edition separately.

## Project summary so far

- Approved synopsis reviewed. Codex for development, direct Claude API, four language versions, USD 5 demo budget and required paper. No exact review or submission dates supplied.
- Inputs are the uploaded PDF and ZIP. The ZIP lists 15 feed entries, six marked Marathi, including a Google News listing. Feed access, licensing and overlap remain untested. No source data or credentials copied into Git.
- Outputs are this review and the guide draft. No model runs, publication or performance results yet.
- After team approval, Stage 2 tests 8–10 sources and two models before design. Require four usable sources and some independently overlapping coverage. Confirm the dates before scheduling the final two weeks.
