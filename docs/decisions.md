# Design decisions

| Decision | Why | Cost of it |
|---|---|---|
| Explicit graph instead of a free-running ReAct agent | Predictable path, testable branches, bounded spend | Less flexible for unplanned tasks |
| Two verification layers | Citation checks are free and exact; the judge covers meaning | One extra model call; a judge can be wrong |
| Structured outputs for routing | No parsing of free text | Needs a model that supports them |
| `interrupt()` before the side effect, in its own node | The node re-runs on resume, so it must be side-effect free | One more node |
| Deterministic ticket id | A replayed step cannot create a duplicate | Local file store is not multi-replica safe |
| Section-based chunking | Runbook sections are coherent units and give readable citations | Assumes well-structured markdown |
| Local and Azure profiles | Runs and tests without a subscription | Local results do not predict Azure quality |
| Synchronous graph execution | Works with both checkpointers; FastAPI runs it in a thread pool | Lower concurrency than async |
