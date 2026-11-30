# Folio · AI Knowledge Assistant

Folio is an AI Knowledge Assistant for searching uploaded PDF and TXT documents, creating tasks, and reading the current time. Answers can cite filenames, pages, and excerpts. Tool results come from a real MCP server. The Expo app opens on Assistant, with Library and Tasks in the bottom navigation.

## Screenshots

Expo web at 390 points with the repository's sample data.

| Library | Assistant | Tasks |
| --- | --- | --- |
| ![Library](docs/screenshots/folio-library.jpg) | ![Assistant](docs/screenshots/folio-home.jpg) | ![Tasks](docs/screenshots/folio-tasks.jpg) |

[Upload chooser](docs/screenshots/folio-upload.jpg) · [Cited answer](docs/screenshots/folio-answer.jpg) · [Source details](docs/screenshots/folio-source.jpg) · [Task result](docs/screenshots/folio-task.jpg) · [Agent timeline](docs/screenshots/folio-agent.jpg) · [Clock result](docs/screenshots/folio-clock.jpg) · [Empty Library](docs/screenshots/folio-library-empty.jpg) · [Empty Tasks](docs/screenshots/folio-tasks-empty.jpg) · [Connection error](docs/screenshots/folio-offline.jpg)

See the [Folio verification report](docs/folio-verification.md) for the tested flows and remaining native and provider checks.

## Architecture

```mermaid
flowchart LR
    Expo[Expo · Library, Assistant, Tasks] --> API[FastAPI]
    API -->|Upload| Ingest[pypdf or TXT · page-aware chunks]
    Ingest --> BGE[fastembed · BGE small v1.5]
    BGE --> Chroma[(Chroma)]
    API -->|Chat| Graph[LangGraph router]
    Graph -->|Documents| Chroma
    Graph -->|Route and answer| LLM[OpenRouter or explicit local mode]
    Graph -->|Tools| MCP[FastMCP · stdio]
    API -->|List tasks| MCP
    MCP --> SQLite[(SQLite)]
    MCP --> Clock[Timezone-aware system clock]
```

- **Mobile** — Expo SDK 58, React 19, React Native 0.88, TypeScript 6, Expo Router, and React Native Web. Folio uses bundled Fraunces, DM Sans, and Lora, local SVG illustrations, reduced-motion-aware Reanimated transitions, and native haptics. Native DocumentPicker provides PDF and TXT selection. Upload progress covers transfer only. Indexing is reported as pending until the server returns.
- **API** — Python 3.11 or 3.12, FastAPI, Pydantic Settings, Uvicorn, and LangGraph. The API opens a real stdio MCP subprocess on demand. Docker Compose also defines a separate streamable HTTP MCP service.
- **Retrieval** — pypdf and UTF-8 TXT extraction, 800-character chunks with 120-character overlap by default, local BAAI/bge-small-en-v1.5 embeddings, and persistent cosine search in Chroma. The default search returns up to four chunks over a 0.62 similarity cutoff.
- **Tools** — `create_task`, `get_current_datetime`, and `list_tasks`. Relative task dates use the MCP clock. SQLite preserves tasks across API restarts.

## Windows setup

Use PowerShell from the repository root. The first install requires Python 3.11 or 3.12 and Node 22. The example uses an installed Python 3.12 on PATH. Preserve existing local environment files.

```powershell
python3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
& .\.venv\Scripts\python.exe -m pytest
```

### OpenRouter

Set these values in the root `.env`. Paste your key after `OPENROUTER_API_KEY=` and keep the file local. It is ignored by Git. The key belongs on the backend only.

```dotenv
LLM_MODE=openrouter
OPENROUTER_API_KEY=
OPENROUTER_MODEL=liquid/lfm-3-1.7b:free
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
MCP_TRANSPORT=stdio
```

The [OpenRouter model catalog](https://openrouter.ai/api/v1/models) lists this model at zero prompt and completion token cost with structured output support. Free availability and quotas can change. Check the catalog before selecting a different model. Chat returns a configuration error if the key is missing in OpenRouter mode. Credential, rate limit, model, timeout, and malformed-output errors are surfaced without switching providers. A healthy `/health` confirms the local app configuration. Verify chat to prove completion access.

For a no-key demo, explicitly run the backend with `$env:LLM_MODE = "heuristic"` in that backend terminal. It uses deterministic routing and excerpts, with real local embeddings, Chroma, MCP, and SQLite. The first embedding call downloads the BGE model if it is not cached.

### Start the backend

```powershell
Set-Location backend
& ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

The backend example uses port 8001 because port 8000 conflicted on the Windows test machine. Port 8000 also works when available. Keep the mobile URL in sync. In stdio mode, start only Uvicorn. For Compose instead, run `docker compose up --build` from the root. Compose exposes FastAPI on 8000 and an independent MCP service on 8001.

### Start the app

In a second terminal from the repository root:

```powershell
Set-Location mobile
npm install
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Set EXPO_PUBLIC_API_URL=http://127.0.0.1:8001 in mobile/.env for Expo web.
npx tsc --noEmit
npx expo install --check
npx expo start --web --port 8082
```

| Target | Example `EXPO_PUBLIC_API_URL` |
| --- | --- |
| Expo web on the API computer | `http://127.0.0.1:8001` |
| Standard Android emulator | `http://10.0.2.2:8001` |
| iOS simulator on the API Mac | `http://127.0.0.1:8001` |
| Physical device on a trusted test LAN | `http://<computer-lan-ip>:8001` |
| Preview or production package | The reachable `https://` URL of your backend |

For a LAN test, bind Uvicorn to `0.0.0.0` and check that the firewall allows the private network. Use only sample documents with the unauthenticated demo backend. The mobile URL is baked into the JavaScript bundle, so restart Metro after editing it.

### Android emulator or APK

- Start the Android emulator in Android Studio and set the emulator URL. Run `npm run android` from `mobile/` with matching Expo Go, or use a development build.
- For a locally compiled Android development build with an HTTP API, set `$env:ANDROID_ALLOW_CLEARTEXT = "1"` before `npx expo run:android`. The app config plugin sets the generated Android manifest. The default manifest setting disables cleartext. An already installed binary needs rebuilding to pick up manifest changes.
- For an APK, link the project to your Expo account, provide signing credentials, and set `EXPO_PUBLIC_API_URL` to a reachable HTTPS URL in the EAS `preview` environment. Run `eas build --platform android --profile preview` from `mobile/`. The production profile outputs an Android App Bundle. Release bundles require HTTPS. A build result must be downloaded and installed before claiming native device verification.

## Interview demo

1. In **Library**, choose **Upload → From Files**, select `samples/hr_policy.txt`, then confirm with **Upload Document**. Folio shows the real chunk count and offers **Ask a Question** after indexing.
2. In **Assistant**, ask “What is our company's annual leave policy?” The sample says **22 working days**. The **From your documents** badge and a source on page 1 should appear. Open the source to see the returned excerpts.
3. Ask “What is the sabbatical policy for astronauts?” The intended response is `I couldn't find this in your documents.`
4. Ask “Create a task to review the annual leave policy tomorrow.” Open **Agent details** to see `get_current_datetime` before `create_task`. The task date should be one day after the date returned in Asia/Kolkata. Open **View Tasks** to confirm the saved record.
5. Ask “What is the current date and time?” Confirm that the clock result includes date, time and the returned timezone.

The live smoke script uploads the sample TXT and a generated text PDF, checks citations and the no-match answer, and creates a task. Run it against a disposable data directory. Use `--mode openrouter` only with a verified free model and a configured key.

```powershell
& .\.venv\Scripts\python.exe -B scripts\smoke_test.py --url http://127.0.0.1:8001 --mode heuristic
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Local model, embeddings, vector store, transport, and document status. |
| POST | `/upload` | Multipart part `file`, one PDF or TXT up to 10 MiB. Returns indexed document metadata. |
| GET | `/documents` | Document metadata and chunk counts. |
| POST | `/chat` | JSON `{"message":"..."}` → answer, route, reason, sources, and ordered tool calls. |
| GET | `/tasks` | Saved tasks, newest first. |
| GET | `/docs` | Interactive API schema. |

## Known limits

- Each turn is independent. Chat history is temporary and the API returns one complete response per turn. The browser routes are `/` for Assistant, `/library` for Library, and `/tasks` for Tasks. The legacy `/chat` route redirects to Assistant.
- PDF support requires extractable text. There is no OCR, original file preview, document deletion, task editing, or reminder scheduler.
- Sources are retrieved passages and may include related excerpts. The global cosine threshold was tuned for the sample corpus.
- The demo has no user authentication or private workspaces. Keep private documents out of public or shared demos. Hosted model calls send retrieved context to the configured provider.
- Local data persists on disk. The Render blueprint lacks a persistent disk, so it may lose uploads and tasks when the instance is replaced.
- Native gestures, keyboard behavior, signing, and device connectivity require an emulator or physical device run even when Expo web passes.
