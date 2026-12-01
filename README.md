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
- **Retrieval** — pypdf and UTF-8 TXT extraction, 800-character chunks with 120-character overlap by default, local BAAI/bge-small-en-v1.5 embeddings, and persistent cosine search in Chroma. The default search returns up to four chunks over a 0.70 similarity cutoff.
- **Tools** — `create_task`, `get_current_datetime`, and `list_tasks`. Relative task dates use the MCP clock. SQLite preserves tasks across API restarts.

LangGraph asks the LLM for a structured route decision. Document questions go to retrieval, task and live clock requests go to MCP, and greetings get a direct reply. The tool branch discovers tools through the MCP SDK before invoking them. The document branch extracts text, chunks and embeds it into Chroma, retrieves matching passages for the question, and passes them to the LLM for a cited answer.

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
OPENROUTER_MODEL=openai/gpt-4o-mini
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
MCP_TRANSPORT=stdio
```

GPT-4o mini supports structured JSON routing. Override the model using OPENROUTER_MODEL. A healthy /health confirms local configuration. Verify chat to prove provider access. [OpenRouter pricing](https://openrouter.ai/openai/gpt-4o-mini)

For a no-key demo, explicitly run the backend with `$env:LLM_MODE = "heuristic"` in that backend terminal. It uses deterministic routing and excerpts, with real local embeddings, Chroma, MCP, and SQLite. The first embedding call downloads the BGE model if it is not cached.

### Start the backend

```powershell
Set-Location backend
& ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The API uses port 8000. In stdio mode, start only Uvicorn. Alternatively, run `docker compose up --build` from the root. Compose uses port 8001 for the separate MCP service.

### Start the app

In a second terminal from the repository root:

```powershell
Set-Location mobile
npm install
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Set EXPO_PUBLIC_API_URL=http://127.0.0.1:8000 in mobile/.env for Expo web.
npx tsc --noEmit
npx expo install --check
npx expo start --web --port 8082
```

| Target | Example `EXPO_PUBLIC_API_URL` |
| --- | --- |
| Expo web on the API computer | `http://127.0.0.1:8000` |
| Standard Android emulator | `http://10.0.2.2:8000` |
| iOS simulator on the API Mac | `http://127.0.0.1:8000` |
| Physical device on a trusted test LAN | `http://<computer-lan-ip>:8000` |
| Preview or production package | The reachable `https://` URL of your backend |

For a LAN test, bind Uvicorn to `0.0.0.0` and check that the firewall allows the private network. Use only sample documents with the unauthenticated demo backend. The mobile URL is baked into the JavaScript bundle, so restart Metro after editing it.

## Linux and macOS setup

From the repository root, using Python 3.11 or 3.12 and Node 22:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
test -f .env || cp .env.example .env
python -m pytest
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal from the repository root:

```bash
cd mobile
npm ci
EXPO_PUBLIC_API_URL=http://127.0.0.1:8000 npx expo start --web --port 8082
```

## Deploy on Render

1. Create a Blueprint in Render and connect the repository. Render reads the root `render.yaml` and installs the Python dependencies.
2. Set `OPENROUTER_API_KEY` in the service environment and choose an available `OPENROUTER_MODEL` if needed. Set `LLM_MODE=openrouter` to require hosted completions.
3. Use the HTTPS service URL and check `/health`, then run a chat request to verify the provider.

The Blueprint uses a paid Starter service. FastEmbed warms up during startup. Starter still has 512 MB RAM, so check Render events for memory failures during the demo. Upload only sample documents to this public assessment service. [Render pricing](https://render.com/pricing)

**Cold start.** Without a persistent disk, Render instance restarts and redeploys can reset Chroma and tasks.db. Re-upload samples/hr_policy.txt before the demo.

### Android emulator or APK

- Start the Android emulator in Android Studio and set the emulator URL. Run `npm run android` from `mobile/` with matching Expo Go, or use a development build.
- For a locally compiled Android development build with an HTTP API, set `$env:ANDROID_ALLOW_CLEARTEXT = "1"` before `npx expo run:android`. The app config plugin sets the generated Android manifest. The default manifest setting disables cleartext. An already installed binary needs rebuilding to pick up manifest changes.
- For an APK, run `eas login` and `eas init` from `mobile/` to link the project and populate `extra.eas.projectId`. Set the API URL with `eas env:create --environment preview --name EXPO_PUBLIC_API_URL --value https://YOUR-SERVICE.onrender.com --visibility plaintext`. Run `eas build -p android --profile preview` and follow the Android signing prompts. The production profile outputs an Android App Bundle. Release bundles require HTTPS. Install the preview APK and run the demo before sharing its link.

## Demo scenarios

- Live API: [Folio on Render](https://ai-knowledge-assistant-api-98tb.onrender.com/health)
- APK: [Download Android preview](https://expo.dev/artifacts/eas/9GLX11gIQgtKBWELWQZIrjemhjHqAP0UzwB7ai7x6gE.apk) · [Expo build details](https://expo.dev/accounts/nikhilraikwar/projects/ai-knowledge-assistant/builds/b5cd6b8f-c466-49f1-9f73-ca3ef707aec4). Expo lists the artifact expiration as December 15, 2026 at 1:14 AM IST.
- Demo video: `<VIDEO_LINK>`

1. In **Library**, choose **Upload → From Files**, select `samples/hr_policy.txt`, then confirm with **Upload Document**. Folio shows the real chunk count and offers **Ask a Question** after indexing.
2. In **Assistant**, ask “What is our company's annual leave policy?” The sample says **22 working days**. The **From your documents** badge and a source on page 1 should appear. Open the source to see the returned excerpts.
3. Ask “What is the sabbatical policy for astronauts?” The intended response is `I couldn't find this in your documents.`
4. Ask “Create a task to review the annual leave policy tomorrow.” Open **Agent details** to see `get_current_datetime` before `create_task`. The task date should be one day after the date returned in Asia/Kolkata. Open **View Tasks** to confirm the saved record.
5. Ask “What is the current date and time?” Confirm that the clock result includes date, time and the returned timezone.

The live smoke script uploads the sample TXT and a generated text PDF, checks citations and the no-match answer, and creates a task. Run it against a disposable data directory. Use `--mode openrouter` only with a verified free model and a configured key.

```powershell
& .\.venv\Scripts\python.exe -B scripts\smoke_test.py --url http://127.0.0.1:8000 --mode heuristic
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
