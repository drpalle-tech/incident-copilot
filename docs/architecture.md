# Architecture

## Request lifecycle

1. The browser posts a question with a conversation id. The API validates length and format and checks the key.
2. The service redacts PII and starts the graph on that thread.
3. `input_guard` resets per-turn state and blocks injection attempts. Blocked text is never stored in memory.
4. `rewrite_query` classifies the message and turns it into a standalone search query using recent history.
5. `retrieve` searches runbooks and incidents in parallel, drops unsafe passages, and keeps those the model grades relevant.
6. `generate` writes an answer from those passages only; tokens stream to the browser.
7. `verify` rejects missing or invented citations in code, then asks a judge model whether claims are supported.
8. `finalize` stores the turn. If a ticket was requested, `draft_ticket` and `approval` follow.
9. On approval, `create_ticket` writes it once, using an id derived from the conversation.

## Where each concern lives

| Layer | Package | Depends on |
|---|---|---|
| HTTP and streaming | `api`, `service.py` | the compiled graph |
| Orchestration | `graph` | LangChain interfaces and the `Retriever` protocol |
| Adapters | `providers`, `retrieval`, `safety` | Azure or local SDKs |

The graph imports no Azure code. Switching `PROFILE` changes adapters only, which is also why the
tests can run it with scripted models.

## Loop bounds

| Loop | Limit | Setting |
|---|---|---|
| Retrieval | 3 attempts | `max_retrieval_attempts` |
| Generation | 2 attempts | `max_generation_attempts` |
| Whole run | 30 graph steps | `recursion_limit` |

## Cost and latency of one question

A successful answer makes four chat calls (triage, grading, generation, verification) and query
embeddings for two searches. A ticket adds one. Retries add more, which is why every loop is bounded.
To reduce cost, use a smaller model for triage and grading, or cache answers to repeated questions.
