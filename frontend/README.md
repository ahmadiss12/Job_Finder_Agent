# Frontend — Job Finder dashboard

Next.js 16 + TypeScript + Tailwind dashboard for the FastAPI backend in `../backend`.

## Run

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The backend must be running on port 8123 (`cd ../backend; .venv\Scripts\python -m uvicorn app.main:app --port 8123`).

`NEXT_PUBLIC_API_URL` in `.env.local` points the UI at the API (copy `.env.example` if missing).

## Pages

- `/login` — sign in (JWT stored in localStorage; 401 responses auto-redirect here)
- `/signup` — create an account (email + password, 8+ chars); logs you in immediately
- `/dashboard` — last-run stats, top matches, Run now button with live polling
- `/history` — all runs; `/history/[id]` shows the jobs a run scored
- `/jobs` — "My matches" (keyword/score/location filters) and "Semantic search" (free-text, ranked by meaning via Gemini + pgvector)
- `/preferences` — edit what the agent looks for; saved via the API, no more hand-editing JSON

## End-to-end test

```powershell
npx playwright install chromium   # once
npx playwright test
```

Drives the real browser through login → edit preferences → Run now → ranked results appear → history shows the run. Needs the backend running with a real `GEMINI_API_KEY` and something reachable at the preferences' seed URLs — it's a local integration check, not part of the backend CI job (`../.github/workflows/backend-tests.yml`), which only runs the pytest suite.
