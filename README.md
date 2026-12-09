# Folio · AI Knowledge Assistant

Folio answers questions from uploaded PDF and TXT files, cites the page it used, and can file a task or a leave request through a real MCP server. It is a small system with the pieces an applied-AI role actually argues about: hybrid retrieval, a measured eval, a tool with a confirmation step, and a trace of latency and tokens.

The demo UI is an Expo app. The API is FastAPI. Routing is a LangGraph graph. Vectors are BGE-small in Chroma. The tool server is FastMCP over stdio.

## Problem

A handbook assistant that only does dense top-4 with a fixed cutoff cannot show whether a rare citation (`§2612`, `$7.25`, `Garcetti`) was retrieved, whether an off-topic question was refused, or what the call cost. Folio is that assistant, plus the measurement and the guardrails around it.

## Results

Recorded on the test split of a 50-question set (34 answerable, 8 unanswerable on test) over 20 truncated Wikipedia articles, 264 chunks. Embeddings are `BAAI/bge-small-en-v1.5`. The answerer is the **heuristic quoter**, not a hosted model. Full definitions, the dev split, and the lexical run are in [eval/README.md](eval/README.md). The JSON is `eval/results/bge-small.json` and `eval/results/bge-small-colbert.json`. Figures below are rounded from those files. Nothing here was typed in by hand.

Ranking metrics use no cosine cutoff. Recall@4 is saturated, so MRR is the ranking comparison.

| Configuration | Recall@1 | Recall@4 | MRR | Citation correct | Evidence in answer | Gated recall@4 | Abstention |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Dense only | 0.824 | 1.000 | 0.895 | 0.853 | 0.676 | 0.941 | 0.875 |
| Hybrid, RRF, no rerank | 0.853 | 1.000 | 0.914 | 0.824 | 0.618 | 0.971 | 0.625 |
| Hybrid + lexical rerank | 0.735 | 0.971 | 0.843 | 0.824 | 0.618 | 0.941 | 0.625 |
| Hybrid + ColBERT | 0.912 | 1.000 | 0.939 | 0.794 | 0.618 | 0.971 | 0.625 |

Deltas against dense, same test split, same BGE index:

- RRF fusion: MRR **+0.020**, gated recall@4 **+0.029**, abstention **−0.250**.
- Lexical proximity rerank: MRR **−0.051**. It is not the default.
- ColBERT late-interaction rerank (`answerdotai/answerai-colbert-small-v1`): MRR **+0.044** versus dense and **+0.025** versus fusion. Abstention stays at the fusion level, 0.625.

Lexical support is 1.000 in every row because the heuristic copies a sentence from the cited chunk. That is not model faithfulness. `llm_judge_faithfulness` is null. Scoring it needs a provider key. See [eval/README.md](eval/README.md).

The default API configuration is hybrid fusion with `RERANKER=none`. That choice was made after this table. It was not a held-out decision. BM25 `k1`/`b`, RRF `k=60`, the candidate pool, and the 0.70 cutoff were fixed before the run. The 0.70 cutoff is the old handbook threshold for BGE. It was not tuned on these questions. On the lexical hash embedder the same cutoff gates almost everything out (system recall@4 0.029). That run is `eval/results/lexical.json`, and CI fails if it changes.

## Architecture

```mermaid
flowchart TB
  subgraph app [Expo]
    Library
    Assistant
    Tasks
  end
  app --> API[FastAPI]
  API --> Graph[LangGraph router]
  Graph --> Retriever
  subgraph retrieval [Hybrid retrieval]
    Dense[BGE cosine in Chroma]
    Sparse[BM25 over the same chunks]
    Fuse[Reciprocal rank fusion]
    Head[Optional rerank of the head]
    Dense --> Fuse
    Sparse --> Fuse
    Fuse --> Head
  end
  Retriever --> retrieval
  Graph --> Models[OpenRouter or OpenAI or Anthropic or heuristic]
  Graph --> MCP[FastMCP stdio]
  MCP --> DB[(SQLite: tasks, leave, audit)]
  API --> Trace[JSON log: latency, tokens, cost if priced]
```

Upload extracts text with pypdf or UTF-8, splits each page on its own (800 characters, 120 overlap), and embeds with `BAAI/bge-small-en-v1.5`. A question is routed to documents, to tools, or to a short reply.

Hybrid search takes 20 dense neighbors and 20 BM25 neighbors, fuses them with reciprocal rank fusion (`k = 60`), and optionally reranks the first 8. A chunk below the cosine cutoff is kept only when it contains a rare query term. If the query names an 8-character token the index has never seen, that lexical rescue is turned off, so the word "policy" cannot save a question about sabbaticals for astronauts.

The model client is one interface with four implementations: OpenRouter, OpenAI (same Chat Completions API, different base URL), Anthropic Messages, and the heuristic. Retries cover timeouts and 429/5xx. A 401 does not retry and does not fall back unless `LLM_FALLBACK=heuristic` is set. Cost is computed only when you set a price and the provider returned token counts.

## Tools

`create_task`, `list_tasks`, and `get_current_datetime` are the small tools. The one with side effects is leave:

1. `preview_leave_request` validates dates (at most 30 days), writes a pending row, and returns a one-time token. It does not file anything. The token is stored as a SHA-256 hash.
2. The graph will not call `confirm_leave_request` unless the user's own message contains that pending id and token. A model that just saw the token cannot confirm it in the same turn.
3. `decide_leave_request` requires the process role `manager` or `admin`. The role is `MCP_ACTOR_ROLE`. It is not a tool argument.
4. `list_audit_log` is admin-only. Denied calls are audited too.

Employees see their own requests. The same SQLite file holds tasks, pending confirmations, leave rows, and the audit log.

## Reproduce

```bash
bash scripts/reproduce.sh
```

Python 3.11 or 3.12. That installs the venv, runs pytest, and checks the lexical eval. No key. No model download.

```bash
make api
```

Then, in `mobile/`: `npm ci` and `EXPO_PUBLIC_API_URL=http://127.0.0.1:8000 npx expo start --web --port 8082`.

`docker compose up --build` runs the API and a separate HTTP MCP process. The hosted path is [docs/deploy.md](docs/deploy.md). Copy `.env.example` to `.env` and leave the keys empty for the heuristic.

BGE and ColBERT numbers, which do download models:

```bash
make eval-bge
make eval-colbert
```

## Design choices

- **Fusion before a neural rerank.** BM25 is there for identifiers the embedding smooths over. RRF does not require the two scores to share a scale. ColBERT is opt-in because it won on MRR and because it is a 130 MB download on the first query.
- **The lexical reranker lost, so it is not the default.** Shipping it would freeze a measured regression. It remains available as `RERANKER=lexical` for machines that cannot download ColBERT.
- **The cutoff stays at 0.70.** Moving it to maximize this table would make the README a tuning log. The gated columns show what that old threshold does, including the abstention drop once rare-term rescue is on.
- **The heuristic is a stand-in, not a fake GPT.** Tests, CI, and the answer metrics run with no key. Hosted quality is not claimed.
- **Confirmation is two calls plus an agent-side check.** The server stores only the hash. The agent refuses to forward a confirm whose token is not in the user message.
- **Prices are configuration.** Unknown models and estimated heuristic tokens get `estimated_cost_usd: null`.

## Failure modes

- Hybrid rescue answers more unanswerable traps. Abstention on the test split falls from 0.875 to 0.625. Two traps share `sabbatical` and `FMLA` with the corpus on purpose.
- Recall@4 does not distinguish these retrievers on this set. A harder corpus would.
- The heuristic's perfect lexical support is an artifact of copying a sentence. A hosted model can be less faithful and more fluent. That has not been measured.
- The confirmation token is in the chat reply, because the API is stateless and there is no confirm button. The reply is the secret.
- One process role is not per-user auth. Anyone who can hit `/chat` acts as `MCP_ACTOR_ID`.
- Render has no disk. Uploads and leave rows die on restart.
- The Wikipedia files are excerpts. A miss can mean "not in the excerpt."
- BM25 is rebuilt from Chroma on each query. That is fine at a few hundred chunks and wasteful past that.
- ColBERT on the hot path adds a model load and a MaxSim over the head. It is off unless `RERANKER=colbert`.

## What I would do next

- Fit the cosine cutoff on the dev split only, freeze it, and re-report test. Do not touch the 34 test questions while doing it.
- Run a pinned model as a faithfulness judge, cache the completions, and publish the cache. Until that exists the judge column stays null.
- Replace the token-in-the-reply with a confirm control that sends the token without asking the model to copy it.
- Pass a real user id into MCP per request, and separate indexes per tenant, before any document that is not a sample.
- Keep a BM25 postings list next to Chroma instead of scanning every chunk per query.
- Sample production traces into the eval set so the next corpus is not only Wikipedia.

## Demo

Live API health: [Folio on Render](https://ai-knowledge-assistant-api-98tb.onrender.com/health). The Android preview APK is [here](https://expo.dev/artifacts/eas/9GLX11gIQgtKBWELWQZIrjemhjHqAP0UzwB7ai7x6gE.apk) (Expo lists expiry as 15 December 2026, 1:14 AM IST). The screenshot pass is in [docs/folio-verification.md](docs/folio-verification.md).

| Library | Assistant | Tasks |
| --- | --- | --- |
| ![Library](docs/screenshots/folio-library.jpg) | ![Assistant](docs/screenshots/folio-home.jpg) | ![Tasks](docs/screenshots/folio-tasks.jpg) |

1. Upload `samples/hr_policy.txt`. The handbook says full-time employees receive **22 working days** of annual leave.
2. Ask for the annual leave policy. The reply should cite `hr_policy.txt`.
3. Ask for the sabbatical policy for astronauts. The intended reply is `I couldn't find this in your documents.`
4. Ask to create a task to review that policy tomorrow. The trace should show the clock tool before `create_task`.
5. Ask to file a leave request with two ISO dates and a reason. The reply must say it is **not filed** and must include a pending id and a token. Send those back to file it. An employee role cannot approve it.

`scripts/smoke_test.py` runs the upload, citation, no-match, and task checks against a disposable data directory.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Provider, embeddings, retrieval mode, reranker, document count |
| POST | `/upload` | One PDF or TXT, up to 10 MiB |
| GET | `/documents` | Filename and chunk count |
| POST | `/chat` | Answer, route, sources, tool calls, and a trace |
| GET | `/tasks` | Tasks, newest first |
| GET | `/docs` | OpenAPI |

`/chat` adds `trace.latency_ms`, token totals, and `estimated_cost_usd`. Cost is null until both price settings are set. Heuristic token counts are `tokens_estimated: true` and are not priced.

## Known limits

- One turn is one request. History is not sent back.
- PDFs must have a text layer. There is no OCR, delete, or edit.
- The public demo is unauthenticated. Keep private files off it. A hosted model receives the retrieved chunks.
- Native keyboard and signing behavior still need a device even when Expo web is fine.
