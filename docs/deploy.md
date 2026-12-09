# Deploy and local run

Folio is a single API process plus the Expo app. The API spawns the MCP server over stdio, so a laptop and a Render web service do not need a second container. Docker Compose runs MCP as its own HTTP service to show that path too.

There is no authentication. Do not upload private documents to a public URL.

## One command on a laptop

From the repository root, with Python 3.11 or 3.12:

```bash
bash scripts/reproduce.sh
```

That creates `.venv`, installs `backend/requirements-dev.txt`, copies `.env.example` to `.env` if you do not already have one, runs pytest, and checks the lexical eval against the recorded file. It does not download an embedding model and it does not need an API key.

Start the API with the heuristic answerer (no key):

```bash
make api
```

`GET /health` should report `llm_mode` `heuristic`, `retrieval_mode` `hybrid`, and `reranker` `none`.

Or start both processes with Compose. The first build downloads the BGE model inside the image's runtime, not at image build, so the first request after boot is slow:

```bash
docker compose up --build
```

The API listens on port 8000. Compose points it at the MCP container on port 8001. Leave `OPENROUTER_API_KEY` empty to stay on the heuristic.

## Keys and providers

`.env.example` lists every setting. `LLM_MODE=auto` uses OpenRouter when `OPENROUTER_API_KEY` is set, otherwise OpenAI, otherwise Anthropic, otherwise the heuristic. A bad key is not silently rewritten into the heuristic. Set `LLM_FALLBACK=heuristic` only if you want timeouts and 429/5xx to fall back, and read the warning in the logs when that happens.

`ANTHROPIC_MODEL` has no default. Set it to a current Claude model id before `LLM_MODE=anthropic`.

Token cost stays null until you set `LLM_INPUT_USD_PER_MILLION` and `LLM_OUTPUT_USD_PER_MILLION`. The trace then prices provider token counts. It does not price the heuristic's character estimates.

## Expo

```bash
cd mobile
npm ci
# Expo web on the same machine:
EXPO_PUBLIC_API_URL=http://127.0.0.1:8000 npx expo start --web --port 8082
```

| Target | `EXPO_PUBLIC_API_URL` |
| --- | --- |
| Expo web on the API computer | `http://127.0.0.1:8000` |
| Android emulator | `http://10.0.2.2:8000` |
| Physical device on a trusted LAN | `http://<lan-ip>:8000` |
| A hosted build | the `https://` URL of the API |

The URL is baked into the bundle. Restart Metro after changing it. The demo has no login. Use the sample handbook, not private files.

## Render

`render.yaml` is a Blueprint for one Python web service. It installs `backend/requirements.txt`, starts Uvicorn, and health-checks `/health`. Set `OPENROUTER_API_KEY` in the dashboard. The blueprint sets `LLM_MODE=openrouter`, `RETRIEVAL_MODE=hybrid`, and `RERANKER=none`.

The service has no persistent disk. A restart drops Chroma and `tasks.db`. Re-upload `samples/hr_policy.txt` after a cold start. FastEmbed loads BGE on startup. The Starter instance has 512 MB of RAM. Watch the deploy log if the process is killed while the model loads.

Hosted chat sends retrieved text to the provider you configured.

## What is intentionally not production

- No accounts, no per-user index, no auth on MCP.
- `MCP_ACTOR_ROLE` is one role for the whole process. Change it in the environment to demo a manager. The model cannot pass a role.
- Leave confirmation shows a one-time token in the chat reply. That is the stateless substitute for a confirm button.
- JSON logs omit the question text and the document text. They include route, latency, token totals, and tool names.
