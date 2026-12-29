# Incident Copilot

An agentic RAG application for on-call engineers, built with **LangGraph** and designed for **Azure**.
Ask about a production problem; it answers from runbooks and past incidents with citations, says
so when it does not know, and opens a ticket only after a human approves it.

## Project status

| Area | State |
|---|---|
| Graph, API, ingestion, safety logic | Covered by 20 offline tests with scripted models |
| HTTP streaming, approval and resume on SQLite | Smoke-tested with a scripted model |
| Bicep | Compiles with `az bicep build` |
| Run with a real LLM (Ollama) and evaluation scores | **Not yet run** |
| Docker image | Built by CI (GitHub Actions); the container has not been run with a model |
| Azure deployment and Azure SDK paths | **Not yet run against live Azure** |

All data in `data/` is synthetic.

## What it does

- **Grounded answers.** Every answer cites passage ids. Invented citations are rejected in code, then a model judge checks the claims.
- **Self-correcting retrieval.** Weak results trigger up to two query rewrites, then an honest escalation.
- **Human in the loop.** The graph pauses with `interrupt()` before the only side effect.
- **Memory.** Follow-up questions work, because state is checkpointed per conversation.
- **Safety.** PII redaction, injection checks on the question and on retrieved documents, fail-closed Prompt Shields on Azure.
- **Live visibility.** The UI streams tokens and shows each graph node as it finishes.

## Architecture

```mermaid
flowchart LR
  U[Engineer] -->|HTTPS + SSE| API

  subgraph ACA[Azure Container Apps]
    API[FastAPI] --> G[LangGraph agent]
  end

  G -->|chat| AOAI[Azure OpenAI]
  G -->|hybrid + semantic query| SEARCH[Azure AI Search]
  G -->|checkpoints| COSMOS[(Cosmos DB)]
  G -->|prompt shields| CS[Content Safety]
  API -.->|traces| AI[Application Insights]
  KV[Key Vault] -.->|API key| API

  BLOB[(Blob Storage)] --> ING[Ingestion job] -->|chunks + vectors| SEARCH
  ING -->|embeddings| AOAI
```

The app authenticates to Azure services with a **Managed Identity**. Key-based auth is disabled on
Azure OpenAI, AI Search, Content Safety, Storage and Cosmos DB.

## The agent graph

```mermaid
flowchart TD
  S((start)) --> input_guard
  input_guard -->|attack| X((end))
  input_guard --> rewrite_query
  rewrite_query -->|out of scope| X
  rewrite_query --> retrieve
  retrieve -->|nothing relevant, retries left| rewrite_query
  retrieve -->|nothing relevant| escalate
  retrieve --> generate
  generate --> verify
  verify -->|rejected, retry left| generate
  verify -->|rejected| escalate
  verify -->|grounded| finalize
  finalize -->|ticket requested| draft_ticket
  finalize --> X
  draft_ticket --> approval{{approval: interrupt}}
  approval -->|approved| create_ticket
  approval -->|rejected| X
  create_ticket --> X
  escalate --> X
```

`retrieve` runs a subgraph that fans out in parallel:

```mermaid
flowchart LR
  A((start)) --> search_runbooks --> grade_documents
  A --> search_incidents --> grade_documents --> B((end))
```

### LangGraph concepts, and where to read them

| Concept | Code |
|---|---|
| Typed state and reducers | [state.py](src/copilot/graph/state.py) |
| Conditional edges and bounded loops | [build.py](src/copilot/graph/build.py) |
| Subgraph, parallel fan-out and join | [retrieval.py](src/copilot/graph/retrieval.py) |
| Structured output for routing | [schemas.py](src/copilot/graph/schemas.py) |
| Tool calling | `draft_ticket` in [build.py](src/copilot/graph/build.py) |
| Interrupt and resume | `approval` in [build.py](src/copilot/graph/build.py) |
| Checkpointers | [checkpoint.py](src/copilot/providers/checkpoint.py) |
| Token and node streaming | [service.py](src/copilot/service.py) |
| Retry policies | [build.py](src/copilot/graph/build.py) |

## Azure services and how they map to the workflow

| Azure service | Graph step | Why | Local substitute |
|---|---|---|---|
| Azure OpenAI (Microsoft Foundry) | triage, grading, generation, verification, ticket draft, embeddings | Managed models with Entra ID auth and content filtering | Ollama |
| Azure AI Search | `search_runbooks`, `search_incidents` | BM25 + HNSW vector search, fused and semantically reranked | BM25 + cosine with rank fusion |
| Blob Storage | ingestion | Source of truth for documents | `data/` folder |
| Cosmos DB | checkpointer | Stateless replicas can resume any conversation or approval | SQLite |
| AI Content Safety | `input_guard`, `grade_documents` | Prompt Shields for direct and indirect injection | Pattern rules |
| Container Apps + Container Registry | API hosting | Scale to zero, HTTP autoscaling | Docker Compose |
| Managed Identity + RBAC | every Azure call | No service keys to store or rotate | none needed |
| Key Vault | API key | The one shared secret | `.env` |
| Application Insights | run and node timings | Latency and failure analysis | console logs |
| Bicep + `azd` | infrastructure | Repeatable environments | none |

Details and trade-offs: [docs/azure-mapping.md](docs/azure-mapping.md).

## Quick start (local, no Azure)

With Docker (first start downloads about 5 GB of models):

```bash
docker compose up --build
```

Or with Python 3.11+ and [Ollama](https://ollama.com) already installed:

```bash
python -m venv .venv
.venv/Scripts/activate          # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
python -m copilot.ingestion
uvicorn --factory copilot.api.app:create_app
```

Open http://localhost:8000. On Windows, create the virtual environment at a short path if `pip`
or imports fail with "filename too long".

## Deploy to Azure

See [docs/deployment.md](docs/deployment.md). This creates billable resources.

## Test and evaluate

```bash
pytest                 # offline, no model needed
ruff check .
python evals/run.py    # real models; writes evals/results-<profile>.json
```

The golden set in [evals/golden.jsonl](evals/golden.jsonl) checks outcome accuracy, retrieval hit
rate, citation precision and latency, including questions the system should refuse or escalate.

## API

| Endpoint | Body | Result |
|---|---|---|
| `POST /api/chat` | `{"thread_id", "message"}` | Server-Sent Events: `step`, `token`, then `done` or `approval_required` |
| `POST /api/approve` | `{"thread_id", "approved"}` | Resumes the paused run |
| `GET /healthz` | | Liveness |

## Repository layout

```
src/copilot/   graph, providers, retrieval, ingestion, safety, api
web/           chat UI with graph trace and approval
data/          synthetic runbooks and incidents
infra/         Bicep modules
evals/         golden questions and runner
tests/         offline tests
docs/          architecture, Azure mapping, decisions, deployment, interview guide
```

## Known limits

- One shared API key; no per-user sign-in. Anyone with the key and a conversation id can continue that conversation.
- Tickets are written to a local file, a stand-in for Azure DevOps or ServiceNow. On Container Apps it is lost when a replica restarts.
- No rate limiting or token budget.
- Answer tokens stream before verification, so the UI marks them as a draft and replaces them if rejected.
- The local pattern-based guard is easy to bypass; it is not a substitute for Prompt Shields.

## Production extensions (not implemented)

Entra ID sign-in with document-level security filters, API Management as an AI gateway (token
limits, caching, load balancing), Event Grid triggered ingestion, private endpoints and VNet
integration, and continuous evaluation in CI with Azure AI Foundry.
