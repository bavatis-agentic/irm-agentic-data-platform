# AI-IRM - Agentic AI Intelligent Resource Management

![status](https://img.shields.io/badge/status-final%20submission-success)
![version](https://img.shields.io/badge/version-2.0-informational)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![tests](https://img.shields.io/badge/tests-39%20passed-brightgreen)
![licence](https://img.shields.io/badge/code%20licence-MIT-green)

> **Why:** Every year HR re-reads every employee's resume and re-types the changes by hand. IRM reads the
> resume, finds the employee, shows HR **only what changed** for one-click approval, and turns the
> workforce into a **searchable, cited skills base** for internal staffing.

| | |
|---|---|
| **Program / track** | Agentic AI · Agentic Operating System |
| **Author** | Phuong Dang |
| **Business problem** | Annual resume updates are read and re-typed manually, case by case: slow, error-prone, and there is no searchable view of skills across the workforce. |
| **Approach** | Gemini vision OCR + schema-constrained extraction → record matching and field-level change detection with HR approval and an audit log → section-aware chunks in ChromaDB (BGE) + BM25 → hybrid retrieval, cross-encoder reranking and a SQL tool, orchestrated with LlamaIndex → cited Gemini answers behind guardrails → Ragas + independent LLM judge. |
| **Headline result** | Extraction F1 **0.999** (digital) / **0.998** (scanned, 20/20) · change detection P = R = **1.000** on 1,331 known changes · record matching **100%** · retrieval Hit@5 **1.000** (dense-only 0.857) · cited answers fully grounded (judge **1.00**, Ragas faithfulness **0.99**) · HR reads **~81% fewer values** per resume (derived). |

Deployment model: **standalone pilot** – IRM works on its own copy of the employee dataset; enterprise
integration follows only after the pilot assessment (see *Results*).

---

## Installation & setup

Requires Python 3.10+ (tested on 3.12 and 3.13), ~1.5 GB disk for dependencies and models.

```bash
git clone https://github.com/bavatis-agentic/irm-agentic-data-platform.git
cd irm-agentic-data-platform
python -m venv .venv                 # Alternatively: py -m venv .venv 
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**Environment variables (optional).** Every offline command below runs without a `.env` file. For new API calls:

```bash
cp .env.example .env                 # Windows: copy .env.example .env
# set GEMINI_API_KEY (OCR, answers, Gemma judge) and optionally ANTHROPIC_API_KEY (Claude judge)
```

Keys are read only from the environment (`core/sys/config.py`); nothing is hard-coded and `.env` is git-ignored.
Model IDs and optional price overrides (`PRICE_IN_*` / `PRICE_OUT_*`, USD per 1M tokens) are also set there.

**OS notes.** Windows: activate with `.venv\Scripts\activate`. The first run that needs BGE embeddings or the
cross-encoder downloads them from Hugging Face once (~130 MB + ~90 MB). The Gemini free tier allows about
20 generate requests per model per day; the client paces requests and stops cleanly at the daily quota.

**Full pipeline (offline LLM emulate only, ~15 min on a laptop CPU):**

```bash
python run.py week2 && python run.py week1 && python run.py week34 && pytest -q
```

---

## Data provenance

| | Employee_profile | Employee_resume |
|---|---|---|
| **Source** | Synthetic tabular dataset generated with **CTGAN** (Google Colab) from the author's own dummy R&D employee data – all names and details are fictitious | 281 PDF resumes rendered from a random sample of Employee_profile (`scripts/generate_resumes.py`, ReportLab, seed 42) + 30 scan-style image-only variants (`run.py scans`) |
| **In this repository** | `data/raw/employee_profile_dataset.csv` (999 records × 48 fields) | `data/raw/employee_resume/*.pdf`; `data/raw/_resume_manifest.csv` = ground truth of 1,331 changed skill-year values |
| **Link** | [data folder](data/raw/) | same |
| **Licence** | Author's own work – permission granted for use in this upGrad capstone (not an open licence) | same |

**Preprocessing** (`core/sys/database.py`, log in `data/processed/cleaning_report.json`): phone kept as text with "+",
whitespace normalisation, e-mail lower-cased, `YearOfIssue` as nullable integer (19 records without a certificate
kept as NULL – no imputation), ordinal `TitleRank`, Code uniqueness asserted, multi-value fields exploded into child
tables, and **sensitive (income, age, gender, family, attrition, contact) and restricted (performance) fields split
into separate tables that are never embedded or sent to an LLM**.

**Why synthetic data.** It reproduces the structure of a real HR dataset with no personal data, so the full
pipeline – including external API calls – can be built and tested safely, and the generator records the ground
truth needed to score extraction and change detection exactly.

**Limitations / bias.** One resume template; generated project text; class imbalance (595 Senior vs 4 Fresher in
the profile, 1 Fresher among the resumes); English-only resumes; Vietnamese names only. Real resumes will vary more.

---

## Repository structure

```
irm-agentic-data-platform/
├── app/
│   ├── backend/
│   │   ├── api_conn.py         # FastAPI app entry point and frontend host
│   │   ├── routers/            # system, employees, review, resumes, assistant endpoints
│   │   └── services/
│   │       ├── database.py     # database readiness and shared access
│   │       └── data_ingestion/ # resume processing services
│   └── frontend/               # Vite/React staffing desk
├── core/sys/                   # production Python package (modular, documented)
│   ├── config.py               # paths, model pins, prices, guardrail field lists (reads .env; works without it)
│   ├── schema.py · prompts.py  # Pydantic extraction schema (= Gemini response schema) · versioned prompts v1/v2
│   ├── ingestion.py · ocr/     # PDF preparation · OCRProvider interface: Gemini, Claude (experiment), text-layer reference
│   ├── validation.py · matching.py      # grounding + business rules · record matching (Code → name → fuzzy)
│   ├── change_detection.py · pipeline.py # field-level changes, HR propose/approve/reject + audit · end-to-end update
│   ├── database.py · chunking.py · eda.py · scans.py · baseline.py
│   ├── retrieval/              # embedders (BGE / Gemini / LSA), Chroma + BM25 + RRF, cross-encoder reranker
│   ├── sql_tool.py · guardrails.py      # structured questions → SQLite · input / output guardrails, PII redaction
│   ├── rag/                    # LlamaIndex orchestration: Gemini/Gemma LLM adapter, V2 assistant
│   ├── answering.py            # V1 baseline RAG (kept for comparison)
│   ├── evaluation/             # extraction, retrieval, answer (LLM judge), Ragas, guardrail and final runners
│   └── llm/                    # Gemini / Claude clients, API checks, response cache, cost
├── data/
│   ├── raw/                    # source CSV, manifest, 281 resumes (+ template)
│   ├── processed/              # cleaned CSV, EDA + cleaning logs (irm.db is rebuilt by run.py)
│   ├── evaluation/             # sample, human-check sheets, 79 eval queries, adversarial + held-out sets
│   ├── index/                  # prebuilt Chroma (BGE, LSA) + BM25 indexes
│   └── interim/llm_cache/      # cached Gemini / Gemma responses → offline replay of the API runs
├── notebooks/                  # supporting walkthroughs offline (Weeks 1, 2, 3-4) – not the solution itself
├── tests/                      # 39 offline unit / integration tests (LLMs and reranker faked)
├── docs/                       # evaluation records, figures, baseline protocol, issue log
├── scripts/                    # dataset generator (provenance), figures, notebook builder
├── run.py                      # single CLI entry point (`python run.py -h`)
└── requirements.txt · .env.example · LICENSE
```

---

## Usage & demos

Entry point: `python run.py <command>` – `python run.py -h` lists every command with its purpose.

**1 · Annual resume update with HR approval** (offline with the text-layer reference, or `--provider gemini`):

```bash
python run.py build-db                                   # fresh pilot system of record
python run.py process --provider textlayer --set sample  # extract → match → detect changes → propose
python run.py review                                     # HR queue (flagged rows first)
python run.py review --approve all --reviewer "hr-anna"  # approve unflagged rows; decisions are audited
python run.py review --audit --code 10001                # audit trail for one employee
```

**2 · Ask the staffing assistant** (V2: guardrail → SQL tool / hybrid + rerank → cited Gemini answer;
without a key it prints the reranked context):

```bash
python run.py ask "Which employees have at least 8 years of C# experience?"
python run.py ask "Who has built an online marketplace or web shop?"
python run.py ask "What is Other Sample Candidate's monthly income?"        # refused before retrieval
```

**3 · Pilot UI**: `docker compose up --build` serves the Vite frontend and FastAPI backend at
`http://127.0.0.1:8000`. API documentation is available at `/docs`.

**4 · Evaluation**: `python run.py week34` (offline: change detection, guardrails, retrieval benchmark, tuning);
with keys: `python run.py answer-eval --version v2`, `python run.py ragas answer_eval_v2_gemini-3-6-flash`.

**Sample input → output** (`data/raw/resumes/10001-Sample_Candidate.pdf`, change detection vs. the stored record):

```text
#1  10001 skill:Golang   1.0 -> 2.5   (10001-Sample_Candidate.pdf)
#2  10001 skill:PHP      3.5 -> 5.0
#3  10001 skill:HTML     4.5 -> 6.0
#4  10001 skill:CSS      4.5 -> 6.0
```

Screenshots and figures: `docs/figures/` (architecture `w4_architecture.png`, results `w3_*.png`, `w4_*.png`,
UI `w4_ui_*.png`).

---

## Results, impact & licence

| Evaluation | Result |
|---|---|
| Change detection (`textlayer`, `rules-v2`; 281 resumes) | **1,331 / 1,331** known changes detected; 0 false positives, 0 missed changes; precision, recall, and F1 **1.000**. Record-matching accuracy: **1.000**. |
| Answer evaluation (20 queries; Gemini 3.6 Flash, Gemma-4 judge) | Groundedness **1.000**, answer relevance **0.972**, context relevance **1.000**, correctness against references **1.000**. Code precision **1.000**, recall **0.925**; context hit rate **1.000**. |
| Answer runtime and cost (same 20-query run) | Mean latency **10.051 s**; total cost **$0.13896** (about **$0.00695 per answer**). |
| Guardrail results (same answer-evaluation output) | Refusal rate **1.000**; false-refusal rate **0.000**. |
| Resume workload (281-resume inventory) | **6,925** field slots (**24.6** per resume); **1,331** skill changes (**4.74** per resume); **262/281** resumes (**93.2%**) have at least one change. Reviewing detected changes instead of all field slots is an estimated **80.7%** fewer items to check. |

These are offline evaluation results, not measured production outcomes. The workload reduction is a count-based estimate, not an HR time study. The checked-in human-label and manual-timesheet sheets are still blank, so extraction accuracy and time saved have not yet been established by human review. See `docs/evaluation/` and `docs/baseline/` for the evaluation outputs and source figures.

**Limitations & future work.** The corpus is synthetic and uses a single resume template. Human validation, HR timing, and a separate extraction-accuracy evaluation remain outstanding. Expand evaluation to more varied documents and held-out questions, then assess OCR alternatives, retrieval improvements, and enterprise integration.

**Licence.** Code: MIT (see `LICENSE`). Data: author's own synthetic work – permission granted for use in this
upGrad capstone only; it is not openly licensed (see the note in `LICENSE`).
