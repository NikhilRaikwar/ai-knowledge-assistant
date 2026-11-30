# Folio UI verification

## Current assessment checks

- pytest: **45 passed**.
- npx tsc --noEmit from mobile/: **passed**.
- python scripts/smoke_test.py --mode heuristic: **passed** against an isolated local API with a 0.70 relevance threshold, fastembed, Chroma, and stdio MCP.
- OpenRouter smoke test with GPT-4o mini: **passed November 30, 2026 (Asia/Kolkata)**. The authenticated model routed TXT and PDF queries to RAG with citations, declined the unrelated question, and selected real MCP tools. The task was saved for December 1 after the MCP clock call. The standalone clock returned 23:49:11 Asia/Kolkata.

- Public Render demo: **passed November 30, 2026 (Asia/Kolkata)**. Health reported OpenRouter with GPT-4o mini, fastembed, Chroma, and stdio MCP. The TXT sample indexed into six chunks. The live answer cited page 1 and reported 22 working days. Task #1 persisted with due date December 1. The live clock returned 23:55:44 Asia/Kolkata.

## Historical verification

Earlier screenshots, Expo web export, and native build are **to be re-verified** against this revision. Historical observations are retained for context.

Folio ran on Expo web in Chrome with the local FastAPI and stdio MCP services on Windows. The QA API used isolated Chroma and SQLite data with `LLM_MODE=heuristic` set for that process. Backend application code and HTTP contracts did not change during the Folio redesign.

| Check | Observed result |
| --- | --- |
| Backend suite | 37 tests passed with `python -m pytest` after the OpenRouter follow-up. |
| TypeScript and Expo versions | `npx tsc --noEmit` passed. `npx expo install --check` reported dependencies up to date. |
| Expo web export | `npx expo export --platform web` succeeded. The export included the six selected font variants and the Folio favicon. |
| Responsive Expo web | All three tabs were checked at 320, 360, 390, 430, and 768 points. The document viewport had no horizontal overflow at those widths, and every tab had a visible touch target at least 44 points wide. |
| Library | The populated list showed actual filenames, dates, and chunk counts. Search showed its no-match state and the TXT filter hid the PDF. A separate empty database showed the Library and Tasks empty states. |
| Upload | Expo web rendered the upload chooser. Real API requests accepted the TXT sample with six chunks and a generated text PDF with one chunk. A CSV returned HTTP 400. The API also logged a successful browser upload. Browser automation ended at the Windows file dialog, so the on-screen transfer, indexing, and success states are unverified. |
| RAG | The annual-leave answer reported 22 working days and cited `hr_policy.txt`, page 1. The source sheet grouped three returned excerpts for that page. A research-leave query cited the text PDF. An astronaut-sabbatical query returned the exact no-match response. |
| MCP task and clock | Chat showed a real task confirmation and linked to the saved Tasks screen. The timeline showed `get_current_datetime` before `create_task`. The clock returned November 30 in Asia/Kolkata and the task was due December 1. A separate clock request showed the returned timezone and time. |
| Task persistence | After restarting Uvicorn with the same SQLite path, `GET /tasks` still returned task 6 with the same title and December 1 due date. |
| MCP failure | An invalid absolute due date returned a tool error inside HTTP 200, created no task, and showed a failure state in the conversation. |
| API offline | With Uvicorn stopped, Library showed Offline and Reconnect. A failed chat submission restored the draft. |
| Android config | Expo config introspection returned cleartext `false` by default and `true` with the Android development opt-in. The SDK, emulator, and EAS CLI were unavailable. No Android APK or native runtime test. |
| OpenRouter | **To be re-verified** on the earlier Gemini configuration. The historical authenticated Liquid free run returned valid JSON at zero recorded cost. |

In the historical Liquid test, the first OpenRouter smoke run hit HTTP 429 after the TXT check. The paced follow-up passed the PDF and clock checks and revealed that the model dropped an article from the task title. The backend now preserves the user's wording for explicit relative-date tasks when the model only changes articles or formatting. The authenticated retest saved `Review the annual leave policy` with the MCP clock's next-day date, `2026-12-01`.

## Screenshots

These are Expo web captures at 390 × 844. They use repository sample content and actual tool results.

- [Assistant home](screenshots/folio-home.jpg), [Library](screenshots/folio-library.jpg), [Tasks](screenshots/folio-tasks.jpg)
- [Upload chooser](screenshots/folio-upload.jpg)
- [Cited answer](screenshots/folio-answer.jpg), [source details](screenshots/folio-source.jpg)
- [Task result](screenshots/folio-task.jpg), [agent timeline](screenshots/folio-agent.jpg), [clock result](screenshots/folio-clock.jpg)
- [Empty Library](screenshots/folio-library-empty.jpg), [empty Tasks](screenshots/folio-tasks-empty.jpg), [offline Library](screenshots/folio-offline.jpg)

## Redesigned files

- `mobile/app/(tabs)/` contains the three primary screens, tab layout, and legacy chat redirect.
- `mobile/app/_layout.tsx`, `mobile/app/+not-found.tsx`, and `mobile/app.json` cover first render, splash, launcher assets, and fallback navigation.
- `mobile/src/theme.ts` and `mobile/components/{ui,Motion,Artwork}.tsx` contain the shared Folio design system.
- `mobile/components/{AssistantHome,Documents,DocumentUpload,ChatMessage,AnswerText}.tsx` cover the app flows and render the API results.
- `mobile/assets/folio-mark.svg` and `mobile/assets/images/folio-*.png` contain the Folio identity.
- `mobile/package.json` and `mobile/package-lock.json` capture the Expo-compatible dependencies.
