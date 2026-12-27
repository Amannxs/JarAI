# JarAI
## Proposed synopsis revision for guide review

The registered title remains unchanged. This draft proposes clarifications to the scope and evaluation for approval.

### Abstract

JarAI is an AI-assisted digital newspaper that lets readers inspect the evidence behind each factual sentence. It produces Marathi, Hindi, English and Hinglish versions of the same edition from a shared set of source passages. Retrieval-augmented generation (RAG) means selecting relevant passages and supplying them to a language model when it drafts a story. JarAI checks the resulting claims against those passages and requires editorial approval before publication. The primary experiment will assess whether the checks reduce unsupported claims in Marathi while retaining useful information.

### Problem statement

A fluent summary can introduce a wrong date, number or attribution. A link to an entire article may leave readers unsure which passage supports a sentence. Translating a story can introduce further errors. The project investigates how to preserve traceable evidence through drafting, translation, editing and publication. Agreement with a source cannot establish that the source itself is true.

### Objectives

1. Gather permitted news material and present one edition in four languages in a traditional newspaper layout suitable for phones and laptops.
2. Link every published factual sentence to dated source passages and block unsupported claims and unresolved disputes.
3. Require a human editor to review each language version and repeat checks after edits.
4. Measure evidence support, information retention, reader clarity, processing time and cost. Evaluate Marathi claim checking against independently assigned human labels.

### Proposed methodology

The system will store permitted text with publisher, URL, publication date and passage identifiers. It will group related reports, filter duplicates and rank events. A writer agent will draft from retrieved passages. Code will compare names, dates and quantities after normalizing scripts and units. A reviewer agent will assess meaning and attribution. Each claim will receive a supported, conflicting or unsupported label. Editors will inspect flagged content and approve, revise or reject each version. Readers will be able to open evidence, identify AI assistance and report errors.

The team will compare a single prompt, a pipeline without verification and the full pipeline on approximately 30 fixed Marathi stories. Judges will not see which method produced each draft. A separate set of 150–200 labelled Marathi claim–passage pairs will test the checker. Events used for development will be excluded from the final checker test.

### Proposed tools and expected outcomes

Python, the Anthropic Claude API, SQLite, FastAPI and responsive HTML/CSS are candidates for feasibility testing. The expected deliverables are a multilingual newspaper, an editor interface, an offline saved edition and a reproducible evaluation for the research paper. Accuracy, coverage, reader ratings, latency and cost are to be measured. Improvements over the baseline are not assumed.
