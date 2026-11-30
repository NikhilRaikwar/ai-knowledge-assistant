# Verification report

## Current assessment checks

- pytest: **45 passed**.
- npx tsc --noEmit from mobile/: **passed**.
- python scripts/smoke_test.py --mode heuristic: **passed** against an isolated local API with a 0.70 relevance threshold, fastembed, Chroma, and stdio MCP.
- OpenRouter smoke test with GPT-4o mini: **passed November 30, 2026 (Asia/Kolkata)**. The authenticated model routed TXT and PDF queries to RAG with citations, declined the unrelated question, and selected real MCP tools. The task was saved for December 1 after the MCP clock call. The standalone clock returned 23:49:11 Asia/Kolkata.

- Public Render demo: **passed November 30, 2026 (Asia/Kolkata)**. Health reported OpenRouter with GPT-4o mini, fastembed, Chroma, and stdio MCP. The TXT sample indexed into six chunks. The live answer cited page 1 and reported 22 working days. Task #1 persisted with due date December 1. The live clock returned 23:55:44 Asia/Kolkata.

## Historical verification

Earlier screenshots, Expo web export, and native build are **to be re-verified** against this revision. Historical observations are retained for context.

Tested on Windows with Python 3.12.16, Node 22, and Chrome. The local QA API used an isolated Chroma collection and SQLite DB, with `LLM_MODE=heuristic` set in that process only. The app used Expo web. No native binary or physical device was used.

| Check | Result |
| --- | --- |
| 1. Authenticated OpenRouter completion | **To be re-verified** on the earlier Gemini configuration. A later historical run passed using the Liquid free override. |
| 2. Model-driven routing | **To be re-verified** on the earlier Gemini configuration. Historical live and unit checks covered routing. |
| 3. TXT ingestion | **Passed.** `hr_policy.txt` yielded six real BGE/Chroma chunks. |
| 4. PDF ingestion | **Passed.** A generated text-based PDF yielded one real BGE/Chroma chunk. |
| 5. Grounded answer and citations | **Passed in heuristic mode.** The handbook answer reported 22 working days and cited `hr_policy.txt`, page 1. A research leave question found the PDF and cited its page 1. Chrome opened the grouped citation sheet with actual excerpts. |
| 6. Out-of-scope question | **Passed in heuristic mode.** The astronaut sabbatical query returned the exact no-match response. |
| 7. MCP task creation | **Passed.** A real stdio child process ran `create_task`. The API and browser showed the stored task. |
| 8. Relative due date | **Passed.** `get_current_datetime` ran before `create_task`. The returned November 30 Asia/Kolkata date produced December 1. |
| 9. MCP date and time | **Passed.** Standalone clock returned a live date, time, timezone, and ISO timestamp. Chrome displayed the clock card. |
| 10. Persistence after restart | **Passed.** Both documents and the original task remained available via GET after restarting Uvicorn on the same test data directory. |
| 11. Tool failure handling | **Passed.** An invalid February date produced a real MCP error inside HTTP 200, inserted no task, and showed a failure notice in Chrome. |
| 12. Picker and unsupported file | **Partial.** The Chrome chooser returned without selection and the Library returned to idle with two documents unchanged. The real upload API rejected CSV with HTTP 400 and a TXT file one byte over 10 MiB with HTTP 413. Browser automation could not select a local file because the Chrome extension lacks file URL access. Selection and upload from the picker, and native cancellation, still need a device or manual browser check. |
| 13. Backend unavailable | **Passed in Chrome.** With Uvicorn stopped, Library displayed a disconnected state and a reconnect action. Chat reported the failed request and restored the draft. |
| 14. Backend suite | **Passed.** 35 pytest tests, including the original 23. |
| 15. TypeScript | **Passed.** `npx tsc --noEmit` from `mobile/`. |
| 16. Expo dependency compatibility | **Passed.** Online `npx expo install --check` reported dependencies up to date. |
| 17. Expo web responsive UI | **Passed for the tested browser.** Library, Assistant, and Tasks each rendered at 320, 360, 390, 430, and 768 points without horizontal document overflow or tab bar clipping. The fallback route and back link also worked. |
| 18. Android native | **Blocked on this machine.** The generated config manifest reported cleartext `true` with the local opt-in and `false` by default. No Android SDK, emulator, linked EAS project, or ready HTTPS API for packaging was established. No APK was generated. iOS was not run. |

## Visual evidence

All images are captures of the Expo web app at 390 × 844. The sample responses and task cards use the live test API.

- [Library](screenshots/library.jpg), [Assistant](screenshots/assistant.jpg), and [Tasks](screenshots/tasks.jpg)
- [Upload sheet](screenshots/upload.jpg), [cited answer](screenshots/answer.jpg), and [source details](screenshots/source.jpg)
- [Task confirmation](screenshots/task-created.jpg), [clock card](screenshots/clock.jpg), and [fallback route](screenshots/not-found.jpg)

## Changed paths

The ignored root .env was configured locally. The versioned files and evidence are listed below.

~~~text
.env.example
backend/app/agent/graph.py
backend/app/agent/mcp_client.py
backend/app/agent/prompts.py
backend/app/api/routes.py
backend/app/config.py
backend/app/llm.py
backend/tests/test_mcp_tools.py
backend/tests/test_provider_errors.py
backend/tests/test_router.py
docker-compose.yml
docs/screenshots/answer.jpg
docs/screenshots/assistant.jpg
docs/screenshots/clock.jpg
docs/screenshots/library.jpg
docs/screenshots/not-found.jpg
docs/screenshots/source.jpg
docs/screenshots/task-created.jpg
docs/screenshots/tasks.jpg
docs/screenshots/upload.jpg
docs/verification.md
mcp_server/tasks_db.py
mobile/app.config.js
mobile/app.json
mobile/app/_layout.tsx
mobile/app/(tabs)/_layout.tsx
mobile/app/(tabs)/chat.tsx
mobile/app/(tabs)/index.tsx
mobile/app/(tabs)/tasks.tsx
mobile/app/+not-found.tsx
mobile/components/AnswerText.tsx
mobile/components/ChatMessage.tsx
mobile/components/ui.tsx
mobile/eas.json
mobile/src/api.ts
mobile/src/theme.ts
mobile/src/useResource.ts
README.md
render.yaml
scripts/smoke_test.py
~~~
