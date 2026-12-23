<div align="center">

# MNEMO v2

### Self-Evolving Cognitive Knowledge Engine

*Memory that evolves. Knowledge that remains accountable.*

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-Strict-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Neo4j](https://img.shields.io/badge/Neo4j-5.x%20Graph-008CC1?style=for-the-badge&logo=neo4j&logoColor=white)](https://neo4j.com/)
[![Groq](https://img.shields.io/badge/Groq-GPT%20OSS%20120B-F55036?style=for-the-badge)](https://console.groq.com/)
[![Tests](https://img.shields.io/badge/Pytest-19%2F19%20Passing-2EA44F?style=for-the-badge&logo=pytest&logoColor=white)](backend/tests/)

</div>

---

## Why MNEMO v2?

Conventional RAG and conversational memory systems treat memory as an **append-only log** or a **blind overwrite store**. When facts change, sources disagree, or delayed documents arrive out of order, stale and contradictory beliefs silently accumulate—corrupting downstream reasoning with zero audit trail.

**MNEMO v2** replaces append-and-hope with **Cognitive Knowledge Evolution (CKE)**: an explicit, deterministic, evidence-aware decision layer that evaluates every incoming assertion against existing graph memory and chooses a principled evolution action.

Every mutation in MNEMO v2 is:

| Property | Guarantee |
| :--- | :--- |
| **Explainable** | Every evolution decision persists its quantitative evidence breakdown, rationale, and policy rule. |
| **Traceable** | Every `Fact` links to originating `Source` nodes, `Decision` records, and immutable `Event` history. |
| **Bitemporal** | Separates **Valid Time** (`valid_from` / `valid_until` in the world) from **Transaction Time** (`recorded_at` in MNEMO). |
| **Conflict-Aware** | Weak, ambiguous, or tied contradictions are **quarantined**, never silently overwritten or presented as settled truth. |
| **Reversible** | Graph mutations are reversed via compensating `OPERATION_REVERTED` events—historical records are never destroyed. |
| **Measurable** | Ships with an annotated CKE benchmark dataset, multi-baseline comparisons, and systematic ablation runner. |

---

## Core Mechanism: Four-State Cognitive Knowledge Evolution (CKE)

When new knowledge arrives, the provider-independent CKE engine (`backend/app/core/cke_engine.py`) evaluates semantic similarity, entity/predicate alignment, logical compatibility, source reliability, source independence, and bitemporal ordering to assign one of four states:

| State | Trigger Condition | Graph Operation |
| :--- | :--- | :--- |
| **`NOVEL`** | No equivalent or competing knowledge exists for `(subject, predicate)`. | Create new `ACTIVE` fact with provenance & initial validity interval. |
| **`REINFORCING`** | Incoming evidence agrees with an existing fact. | Attach source provenance; increase confidence **only for independent sources** (duplicate copies cannot inflate confidence). |
| **`SUPERSEDING`** | Authoritative or decisively stronger evidence (with valid temporal progression) establishes an update. | Close previous fact's `valid_until` interval (`SUPERSEDED`) and create a linked successor fact without deleting history. |
| **`CONTESTED`** | Incoming claim contradicts existing knowledge, but evidence is weak, tied, outdated, or unverified. | Preserve both claims as `CONTESTED` and open a persistent `Conflict` node in **Conflict Quarantine**. |

> **Core Invariant:** *Newer information is never automatically treated as more accurate.* A low-reliability rumor arriving today cannot overwrite an authoritative record from last year.

---

## System Architecture

```mermaid
flowchart TD
    A["Incoming Document / Conversation / Observation"] --> B["Ingestion Agent\nSanitization · SHA-256 Hash · Idempotency"]
    B --> C["Extraction Agent\nGroq LLM (GPT OSS 120B) + Deterministic Fallback"]
    C --> D["Resolution & Evidence Agents\nEntity Linking · Source Independence · Reliability"]
    D --> E{"CKE Decision Engine\n(Rule-Validated, Provider-Independent)"}

    E -->|NOVEL| N["Create Active Fact"]
    E -->|REINFORCING| R["Attach Provenance & Calibrate Confidence"]
    E -->|SUPERSEDING| S["Close Validity Interval & Link Successor"]
    E -->|CONTESTED| Q["Quarantine Conflict (Preserve Both Claims)"]

    N & R & S & Q --> V["Evolution Agent\nTransactional Commit + Immutable Event Log"]
    V --> G[("Bitemporal Cognitive Graph\nNeo4j 5.x / Transactional In-Memory Store")]

    G --> H["Hybrid Retriever\nMulti-Hop Graph + BGE Vector + Temporal Filter"]
    H --> I["Grounded Reasoning Agent\nFact Citations · Conflict Disclosure · Abstention"]
    G --> J["Reversibility & Time-Travel Engine\nCompensating Rollbacks · Point-in-Time Reconstruction"]
```

### Bitemporal Knowledge Graph Schema

```mermaid
flowchart LR
    E1(["Entity"]) -->|SUBJECT_OF| F(["Fact\nvalid_from · valid_until · recorded_at"])
    F -->|OBJECT_OF| E2(["Entity"])
    F -->|SUPPORTED_BY| S(["Source\nreliability · independence_group"])
    F -->|CREATED_BY| D(["Decision\nstate · rationale · evidence"])
    D -->|EVOLVES| F
    F -->|CONFLICTS_WITH| C(["Conflict\nOPEN · UNDER_REVIEW · RESOLVED"])
    F -->|SUPERSEDED_BY| F2(["Successor Fact"])
```

---

## Empirical CKE Benchmark Results

Running the built-in benchmark harness (`python backend/scripts/run_benchmark.py`) on the annotated four-state dataset (`cke_builtin_v1` — covering novel facts, independent reinforcement, duplicate syndication, authoritative supersession, weak rumors, tied evidence, and delayed outdated documents):

| System | CKE Accuracy | Stale-Fact Error Rate | Temporal Accuracy | Conflict Resolution Accuracy | Provenance Completeness |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **MNEMO v2 (Full CKE)** | **100.0%** | **0.0%** | **100.0%** | **100.0%** | **100.0%** |
| Overwrite Baseline | 70.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| Graph RAG (No CKE) | 40.0% | 30.0% | 0.0% | 0.0% | 100.0% |
| MNEMO without CKE (Ablation) | 20.0% | 30.0% | 0.0% | 0.0% | 100.0% |
| Vector RAG (Append-Only) | 20.0% | 30.0% | 0.0% | 0.0% | 0.0% |

*Reproduce locally at any time with `python backend/scripts/run_benchmark.py`.*

---

## MNEMO Studio (Live Frontend)

The React + TypeScript control plane (`frontend/`) connects directly to the live FastAPI cognitive engine with **zero mock data**:

- **Overview Dashboard:** Live fact/entity/decision/conflict counters, CKE evolution time-series, recent decision feed, and real-time service health.
- **Knowledge Graph Explorer:** Interactive `react-force-graph-2d` canvas with category, CKE state, predicate, search, and point-in-time filters.
- **CKE Decision Center:** Full decision audit table with slide-over **Decision Inspector Drawer** showing evidence breakdowns, policy rules, and Cypher mutation previews.
- **Conflict Observatory:** Side-by-side competing claim inspection and 5-outcome resolution workflow (`accept_incoming`, `retain_existing`, `merge_evidence`, `keep_contested`, `mark_invalid`).
- **Temporal Explorer:** Valid-time and transaction-time event timeline with point-in-time historical graph reconstruction.
- **Memory Playground:** Grounded Q&A backed by hybrid retrieval and Groq inference, with inline `[fact_id]` citations, explicit conflict disclosure, temporal queries, and principled abstention.
- **Sources & Experiments:** Provenance tracking, live document/text/conversation ingestion, and reproducible experiment runs.

---

## Repository Structure

```text
mnemo-v2/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app factory, CORS, structured errors
│   │   ├── config.py               # Pydantic Settings (Groq, Neo4j, CKE thresholds)
│   │   ├── dependencies.py         # ServiceContainer DI wiring
│   │   ├── security.py             # API-key RBAC, rate limiter, prompt-injection defense
│   │   ├── api/routes/             # /api/v1/* core endpoints + /api/v1/studio/* UI adapter
│   │   ├── agents/                 # Ingestion, Extraction, Resolution, Evidence, CKE, Evolution, Retrieval, Reasoning, Orchestrator
│   │   ├── core/                   # CKE Engine, Temporal, Confidence, Provenance, Quarantine, Reversibility, Selective Forgetting
│   │   ├── graph/                  # Neo4j 5.x schema/Cypher/client + transactional InMemoryGraphStore + GraphRepository
│   │   ├── retrieval/              # BGE-small-en-v1.5 / hash embeddings, Vector, Graph, Hybrid retriever
│   │   ├── llm/                    # Provider-agnostic LLM interface, Groq adapter, injection-resistant prompts
│   │   ├── evaluation/             # Annotated CKE dataset, metrics, baselines, ablation runner
│   │   └── schemas/                # Strict Pydantic v2 domain models
│   ├── scripts/                    # Neo4j schema init, sample seeder, benchmark CLI
│   ├── tests/                      # 19 unit, core, API, and Studio integration tests
│   ├── requirements.txt
│   ├── .env.example
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── features/               # Overview, Knowledge Graph, Decisions, Conflicts, Timeline, Playground, Sources, Experiments
│   │   ├── components/             # AppShell, DecisionInspectorDrawer, IngestKnowledgeModal, GlobalSearchModal
│   │   ├── services/apiClient.ts   # Typed client targeting /api/v1/studio
│   │   ├── stores/uiStore.ts       # Zustand UI state
│   │   └── types/mnemo.ts          # Zod schemas & TypeScript contracts
│   ├── vite.config.ts              # Dev proxy -> FastAPI (127.0.0.1:8000)
│   └── package.json
└── v2.md                           # Full MNEMO v2 research & architecture specification
```

---

## Quickstart

### 1. Backend (FastAPI + CKE Engine)

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` to set your Groq API key (optional—MNEMO also runs deterministically without a key):

```env
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key_here
# Supported Groq reasoning/text models:
#   openai/gpt-oss-120b (default) | openai/gpt-oss-20b | qwen/qwen3.8-27b
GROQ_MODEL=openai/gpt-oss-120b

# Storage: "memory" (zero-setup local dev) or "neo4j" (Neo4j 5.x Bolt)
MNEMO_STORAGE_BACKEND=memory
```

Start the FastAPI server:

```bash
uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI docs are available at **http://127.0.0.1:8000/docs**.

### 2. Frontend (MNEMO Studio)

```bash
cd frontend
npm install
npm run dev
```

Open **http://127.0.0.1:5173** — Vite automatically proxies `/api` and `/health` to `http://127.0.0.1:8000`.

### 3. Deploy to Vercel (Frontend + FastAPI Backend)

This repo is preconfigured for **Vercel Services (Beta)** via root [`vercel.json`](vercel.json), deploying the Vite frontend (`frontend/`) and FastAPI backend (`backend/app/main.py`) together in a single Vercel project with automatic `/api/*` and `/health` routing:

1. Import `akashka005/mnemo-v2` in the [Vercel Dashboard](https://vercel.com/new) (leave Root Directory as repo root `.`).
2. Add Environment Variables:
   - `GROQ_API_KEY` — your Groq API key
   - `GROQ_MODEL` — `openai/gpt-oss-120b` (or `openai/gpt-oss-20b` / `qwen/qwen3.8-27b`)
   - `MNEMO_ENV` — `production`
   - `MNEMO_STORAGE_BACKEND` — `memory` (or `neo4j` with `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` for Neo4j AuraDB persistence across serverless invocations)
3. Click **Deploy**.

### 4. Neo4j Persistence (Optional)

When running Neo4j 5.x locally or in Docker, set `MNEMO_STORAGE_BACKEND=neo4j` and `NEO4J_URI` / `NEO4J_USER` / `NEO4J_PASSWORD` in `backend/.env`, then initialize constraints, indexes, and the native vector index:

```bash
cd backend
python scripts/init_neo4j_schema.py
```

---

## Core REST API Reference

| Endpoint | Method | Description |
| :--- | :---: | :--- |
| `/api/v1/memory/ingest` | `POST` | Ingest text/structured facts through the multi-agent CKE pipeline (supports `idempotency_key`). |
| `/api/v1/memory/query` | `POST` | Hybrid graph + vector retrieval with grounded reasoning, citations, and conflict disclosure. |
| `/api/v1/memory/revert` | `POST` | Execute a compensating reversal (`OPERATION_REVERTED`) for any reversible evolution event. |
| `/api/v1/memory/forget` | `POST` | Run selective forgetting archival (`dry_run=true/false`) while protecting conflicts & history. |
| `/api/v1/memory/stats` | `GET` | High-level cognitive memory metrics and CKE state distribution. |
| `/api/v1/knowledge/facts` | `GET` | Filterable list of facts (`status`, `subject`, `predicate`). |
| `/api/v1/knowledge/facts/{id}` | `GET` | Inspect a fact with its full provenance chain (sources, decisions, events, conflicts, supersession chain). |
| `/api/v1/decisions` | `GET` | Paginated CKE decision log and four-state distribution. |
| `/api/v1/conflicts` | `GET` | List quarantined conflicts (`OPEN`, `UNDER_REVIEW`, `RESOLVED`). |
| `/api/v1/conflicts/{id}/resolve` | `POST` | Resolve a conflict with rationale (`accept_incoming`, `retain_existing`, `merge_evidence`, `keep_contested`, `mark_invalid`). |
| `/api/v1/timeline` | `GET` | Immutable chronological graph-evolution event stream. |
| `/api/v1/timeline/reconstruct` | `POST` | Reconstruct historical memory state at any timestamp (`valid`, `transaction`, or `bitemporal`). |
| `/api/v1/evaluation/run` | `POST` | Execute reproducible multi-baseline & ablation benchmark suites. |
| `/health` | `GET` | Service health and backend storage/LLM diagnostics. |

---

## Security & Engineering Guarantees

- **Prompt-Injection Defense:** Untrusted ingested text is scanned and blocked/neutralized before reaching LLM prompts, and enclosed in strict `<untrusted_content>` boundaries so ingested documents can never override CKE policies.
- **Transactional Safety:** Multi-node mutations (closing validity intervals, linking conflicts, writing immutable events) execute atomically with rollback on failure.
- **Idempotent Ingestion:** Optional `idempotency_key` and SHA-256 content hashes prevent duplicate processing.
- **RBAC & Rate Limiting:** Configurable API-key role enforcement (`reader`, `writer`, `admin`) and per-client sliding-window rate limiting.

---

## Testing & Verification

```bash
# Backend unit, core engine, security, benchmark, and API integration tests
cd backend
python -m pytest -v

# Run CLI baseline & ablation benchmark
python scripts/run_benchmark.py

# Frontend TypeScript check & production build
cd ../frontend
npm run lint
npm run build
```

---

## Architecture & Research Specification

---

<div align="center">
<sub>Built for accountable, long-horizon AI memory · <strong>MNEMO v2</strong></sub>
</div>
