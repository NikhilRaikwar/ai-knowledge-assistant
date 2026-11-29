# AI Knowledge Assistant

A mobile app for asking questions about uploaded PDF and TXT documents, plus a small agent that can create tasks and read the clock. The agent decides which path to take. Document answers come from retrieval. Task and clock requests go through an MCP server.

## Architecture

```mermaid
flowchart LR
  subgraph phone [Expo app]
    docs[Documents]
    chat[Chat]
    tasks[Tasks]
  end

  subgraph api [FastAPI]
    router[Router node]
    rag[RAG node]
    tool[Tool node]
    direct[Direct reply]
  end

  phone -->|upload, chat, tasks| api
  router -->|documents| rag
  router -->|tool| tool
  router -->|direct| direct
  rag --> chroma[(ChromaDB)]
  rag --> embed[fastembed BGE]
  embed --> chroma
  rag --> llm[OpenRouter LLM]
  direct --> llm
  tool --> llm
  tool -->|list_tools and call_tool| mcp[MCP server]
  mcp --> sqlite[(SQLite tasks)]
```

The router is a LangGraph node. It returns `{"route": "rag" | "tool" | "direct", "reason": "..."}` and the graph branches. Nothing in the tool path calls a Python function by a name baked into the agent. The MCP client asks the server which tools exist, then the model picks one of those names.

## The five concepts

| Concept | Where it lives | What it does |
| --- | --- | --- |
| LLM | `backend/app/llm.py` | OpenRouter through the OpenAI-compatible API (`https://openrouter.ai/api/v1`). Model defaults to `google/gemini-2.0-flash-001`. |
| Agentic AI | `backend/app/agent/graph.py` | A `StateGraph` with an explicit router, then a document node, a tool node, or a direct reply, then a responder. |
| RAG | `backend/app/rag/` | PDF via `pypdf`, TXT as text, chunks of about 800 characters with 120 of overlap, top 4 chunks above a similarity cutoff. Answers cite `[filename, page N]`. If nothing clears the cutoff, the reply is exactly `I couldn't find this in your documents.` |
| MCP | `mcp_server/server.py`, `backend/app/agent/mcp_client.py` | One FastMCP server. Tools: `create_task`, `get_current_datetime`, `list_tasks`. The client uses the official MCP session and `list_tools()`. |
| Vector database | `backend/app/rag/vectorstore.py`, `backend/app/rag/embeddings.py` | Embeddings behind an `Embeddings` interface. Chroma persistent store behind a `VectorStore` interface, cosine similarity. |

Relative dates such as "tomorrow" are not guessed from the API clock. If the request contains one, and the server advertised `get_current_datetime`, the tool node calls that tool first and only then creates the task with a `YYYY-MM-DD` due date.

## Why these choices

- **Expo (React Native, TypeScript).** One codebase, and `eas build -p android --profile preview` produces an APK. The app opens on a welcome screen, then a home screen with upload, chat, documents, and tasks.
- **FastAPI.** Async routes fit the MCP session and the LangGraph `ainvoke` call.
- **LangGraph `StateGraph`.** The branch is visible in `build_graph` instead of hidden inside a single prompt.
- **OpenRouter.** Any OpenAI-compatible model can be swapped with `OPENROUTER_MODEL`. No provider SDK beyond the OpenAI client.
- **fastembed `BAAI/bge-small-en-v1.5`.** Local, free, and small enough for a free-tier host. The model downloads on the first embed. Tests use `LexicalEmbeddings` so they never download it and never need an API key.
- **Chroma.** Persistent similarity search with a small API. `VectorStore` is the seam where pgvector would plug in: `add`, `similarity_search`, `delete_by_filename`, `list_documents`.
- **MCP transport.** **stdio is the default.** The API process spawns `python -m mcp_server.server`. One container, no extra port, which is the reliable shape for a single Render service. **docker-compose uses streamable HTTP** so the tools server is a separate container. Both paths call `list_tools()` and then `call_tool()`. The package is pinned to `mcp` 1.30 because FastMCP was renamed in 2.x.
- **Heuristic fallback.** If `OPENROUTER_API_KEY` is empty and `LLM_MODE=auto`, the same graph runs with `HeuristicLLM`. It follows the same route and tool JSON contracts, and document answers are quoted from retrieved chunks. `/health` reports `llm_mode: heuristic`. This is what the tests and the offline demo use. It is not a language model.

## Project layout

```
backend/app/main.py              uvicorn entry
backend/app/api/routes.py        /upload /chat /documents /tasks /health
backend/app/agent/graph.py       router -> rag | tool | direct -> responder
backend/app/agent/mcp_client.py  stdio or streamable HTTP client
backend/app/rag/                 loader, chunker, embeddings, Chroma, retriever
mcp_server/server.py             FastMCP tools
mcp_server/tasks_db.py           SQLite
mobile/                          Expo app: welcome, home, chat, documents, tasks, upload
samples/hr_policy.txt            handbook used in the demo
```

`POST /chat` returns:

```json
{
  "answer": "...",
  "route": "rag",
  "reason": "...",
  "sources": [{ "filename": "hr_policy.txt", "page": 1, "snippet": "..." }],
  "tool_calls": [{ "name": "create_task", "args": {}, "result": {} }]
}
```

## Setup

Python 3.11 or 3.12. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt
cp .env.example .env
```

Put your key in `.env` when you want the real model. Leave `OPENROUTER_API_KEY` empty to run the heuristic fallback.

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API spawns the MCP server itself in stdio mode. You only start the MCP server by hand for the HTTP mode:

```bash
# from the repository root, with the venv active
MCP_TRANSPORT=http MCP_HOST=127.0.0.1 MCP_PORT=8001 python -m mcp_server.server
```

Then set `MCP_TRANSPORT=http` and `MCP_HTTP_URL=http://127.0.0.1:8001/mcp` for the API.

Tests do not need a key, a model download, or a running server:

```bash
pytest
```

### Mobile

```bash
cd mobile
npm install
cp .env.example .env
```

`EXPO_PUBLIC_API_URL` examples:

| Where the app runs | URL |
| --- | --- |
| Android emulator | `http://10.0.2.2:8000` |
| iOS simulator or Expo web | `http://localhost:8000` |
| A phone on the same Wi-Fi | `http://<your-lan-ip>:8000` |
| Render | `https://<your-service>.onrender.com` |

Android cleartext HTTP is enabled in `app.json` so an `http://` API works. Then:

```bash
npx expo start
npx tsc --noEmit
```

### Docker Compose

```bash
docker compose up --build
```

The API is on port 8000 and the MCP server is on port 8001. Pass `OPENROUTER_API_KEY` in the environment or a root `.env` if you want the real model. Compose stores Chroma and the task database in named volumes.

## Deploy the API on Render

`render.yaml` describes one Docker web service. The MCP server is not a second service: `MCP_TRANSPORT=stdio` makes the API spawn it.

1. Push this repository to GitHub.
2. In Render, create a Blueprint from `render.yaml`, or a new Web Service with Docker, root directory `/`, and health check `/health`.
3. Set `OPENROUTER_API_KEY`. The other variables are already in `render.yaml`.
4. Deploy. The first request that embeds text downloads `BAAI/bge-small-en-v1.5` (about 70 MB).

The free tier disk is ephemeral. Uploaded chunks and tasks disappear when the instance restarts. That is fine for the interview demo and called out under limitations.

## Android APK with EAS

`mobile/eas.json` has a `preview` profile that builds an APK (`eas build -p android --profile preview`).

1. Install the EAS CLI and log in: `npm install -g eas-cli && eas login`.
2. From `mobile/`, set the public API URL to the deployed backend. Either edit `eas.json` → `build.preview.env.EXPO_PUBLIC_API_URL`, or run the build with that variable in the environment. The value is baked in at build time.
3. `eas build -p android --profile preview`
4. Install the APK from the Expo build page. The phone must be able to reach the URL you baked in.

`10.0.2.2` only works inside the Android emulator. A real device needs the LAN IP or the Render URL.

## Demo script

Start the API, then the app. With no API key the heuristic mode still runs all three scenarios, because the answers are taken from retrieved chunks and the tools are the real MCP server.

1. **Document question.** From Home, open Upload Document and process `samples/hr_policy.txt`. In Chat, ask `What is our company's annual leave policy?` The answer includes 22 working days, and the source card cites `hr_policy.txt` page 1. Tap the card to read the excerpt.
2. **Task.** Ask `Create a task to review the annual leave policy tomorrow.` The reply is a task card. The assistant calls `get_current_datetime` first, then `create_task` with tomorrow's date. My Tasks lists it.
3. **Clock.** Ask `What is the current date and time?` The card shows the date and time from `get_current_datetime` in Asia/Kolkata.

The same three calls with curl:

```bash
curl -F "file=@samples/hr_policy.txt" http://127.0.0.1:8000/upload
curl -H 'content-type: application/json' \
  -d '{"message":"What is our company'\''s annual leave policy?"}' \
  http://127.0.0.1:8000/chat
curl -H 'content-type: application/json' \
  -d '{"message":"Create a task to review the annual leave policy tomorrow."}' \
  http://127.0.0.1:8000/chat
curl -H 'content-type: application/json' \
  -d '{"message":"What is the current date and time?"}' \
  http://127.0.0.1:8000/chat
curl http://127.0.0.1:8000/tasks
```

A question the handbook does not contain, such as a sabbatical policy, returns `I couldn't find this in your documents.`

## Configuration

See `.env.example`. The settings that matter:

| Variable | Default | Role |
| --- | --- | --- |
| `OPENROUTER_API_KEY` | empty | Empty selects the heuristic fallback when `LLM_MODE=auto`. |
| `OPENROUTER_MODEL` | `google/gemini-2.0-flash-001` | Any tool-capable model on OpenRouter. |
| `EMBEDDINGS_PROVIDER` | `fastembed` | `lexical` is the offline test embedder. |
| `RELEVANCE_THRESHOLD` | `0.62` | Cosine cutoff tuned for bge-small. Raise it if unrelated chunks slip in. |
| `MCP_TRANSPORT` | `stdio` | `http` plus `MCP_HTTP_URL` for a remote MCP server. |
| `EXPO_PUBLIC_API_URL` | emulator localhost | Mobile only. See `mobile/.env.example`. |

Switching embedding providers means deleting the Chroma directory (`data/chroma`). Vectors from one model are not comparable with another.

## Limitations

- Heuristic mode quotes retrieved sentences. It does not write a fresh paragraph. Set the OpenRouter key for that.
- No accounts. Everyone shares one Chroma collection and one task list.
- Render's free disk does not persist uploads or tasks across restarts.
- A TXT file is page 1 unless it contains form feeds. PDF page numbers are real.
- The similarity cutoff is tuned for this embedding model and this handbook. Another corpus may need a different `RELEVANCE_THRESHOLD`.
- The APK URL is fixed at build time.
- Tool calls are limited to four steps after the optional clock lookup.

## Possible next steps

- Sign-in and a collection per user.
- Swap `ChromaVectorStore` for pgvector without changing the agent.
- Stream the answer into the chat bubble.
- Persist the Render disk, or move files to object storage.
- Add MCP tools the agent will pick up through `list_tools()` without a client change, as long as the tool description is clear.
