# Interview guide

Questions this project invites, with short answers and where to look.

## LangGraph

**Why LangGraph and not a chain?** The flow has loops, branches and a pause for a human. A linear chain cannot express those. (`graph/build.py`)

**State versus memory?** State is the data for a run. The checkpointer persists it per `thread_id`; only `messages` accumulates, the rest is reset each turn. (`graph/state.py`)

**What is a reducer?** How updates to a key are combined. `add_messages` appends to history; `operator.add` merges the two parallel searches. (`graph/retrieval.py`)

**How does interrupt and resume work?** `interrupt()` saves a checkpoint and stops. `Command(resume=...)` re-runs that node from the top and the call returns the value. So nothing before it may have side effects.

**How do you stop infinite loops?** Attempt counters in state, plus `recursion_limit` as a backstop.

**How do you test an agent?** Script the model and assert the node path, including the failure branches. (`tests/test_graph.py`)

## LLM and RAG

**How do you limit hallucination?** Grade passages, restrict the prompt to them, require citations, verify them in code, judge the claims, and escalate instead of guessing. It reduces the risk; it does not remove it.

**Why hybrid search?** Error codes need exact matching; symptoms described differently need vectors. (`retrieval/`)

**How did you choose chunking?** By section, so a citation points to one coherent step. Longer sections split on paragraphs. (`ingestion/chunking.py`)

**What is indirect prompt injection?** Instructions hidden in retrieved content. Documents are screened, the prompt treats them as data, and the only side effect needs approval.

**How would you evaluate it?** Separate retrieval (hit rate) from generation (citations, groundedness) from routing (outcome accuracy), and include questions it should refuse. (`evals/`)

## Azure

**How do services authenticate?** Managed Identity with least-privilege roles; key auth is disabled. (`infra/modules/`)

**Why Cosmos DB?** Replicas are stateless and can scale to zero, so conversation and pending approvals must live outside them.

**How would you scale to 100x?** Provisioned throughput or multiple deployments behind API Management, more Search replicas, async execution, a semantic cache, cheaper models for triage and grading.

**What would you change for production?** Entra ID sign-in, per-user document filtering, private endpoints, rate limits, a real ticket system, evaluation gates in CI.

## Say this accurately
Until you have deployed it, describe the Azure side as designed and written in Bicep, not as operated in production. Read `tests/` and `infra/` before claiming either in detail.
