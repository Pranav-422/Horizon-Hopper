# Horizon Hopper

[Try Horizon Hopper](https://horizon-hopper.vercel.app) · [Code review and remaining work](CODE_REVIEW.md)

Tamil Nadu trip planner with a Next.js static frontend, a FastAPI backend and bundled CSV data. The production app runs on one origin. No API key is required to try the planner.

## Start locally

Use Python 3.12 and Node.js 24. Run these commands from the project root in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In a second terminal, start the frontend.

```powershell
npm ci --prefix frontend
npm run dev --prefix frontend
```

Open [the local planner](http://localhost:3000), choose **Start planning**, choose a mode and select two cities. The development server forwards API requests to the local backend. Local sign-in is only for existing SQLite accounts. No accounts or password backups ship with this release.

## Verify changes

```powershell
Push-Location backend
..\.venv\Scripts\python.exe -m pytest -q
Pop-Location
npm run build --prefix frontend
npm run typecheck --prefix frontend
npm audit --prefix frontend
```

Tests use an isolated temporary database and synthetic users. The build writes static files to `frontend/out`. The static files need the Python API for interactive features.

## Vercel

Link the repository root to the intended Vercel project. Use the **Other** framework preset. The root `vercel.json` specifies the frontend commands and API rewrite. Set a different random `JWT_SECRET` of at least 32 characters in each deployed environment before running `vercel deploy --prod`. Configure production and preview secrets separately. Keep all keys outside the repository. The supplied ZIP omits account links and all credentials.

Production uses guest sessions. A signed bearer token in session storage carries the latest five trip summaries, three feedback notes and current preferences. This data is readable by the browser. Signing prevents modification and does not encrypt it. Sign-out clears the current tab. Tokens expire after 24 hours and a successful update issues a fresh token. Do not enter sensitive information. Serverless code does not use SQLite. Local development initializes SQLite automatically and uses a temporary signing key unless configured.

## Limits

The default planner uses rules, estimates and dated sample datasets. Check availability, fares and schedules independently. Photos illustrate categories. Maps can request external tiles and route geometry, and destinations without CSV attractions may use Wikipedia. Optional Groq calls require a server-side `GROQ_API_KEY` and send trip details to Groq. Add quotas, cost controls and appropriate privacy notices before enabling that feature publicly. Durable accounts need an external database, a migration plan and a private authentication flow.

## Merged deployment hardening

The API rejects unknown places, resolves city aliases and checks session ownership. It limits login and guest creation to 10 combined requests per minute per client IP. Planning and refinement share a separate 10-request limit. These counters apply to a single process, so use a shared gateway limit before enabling paid model calls at scale. A rate-limited client receives HTTP 429 with a retry interval.

Travel times are estimates. Road distance uses 1.2 times straight-line distance. The duration model assumes 20 km/h for the first 30 km and 60 km/h for the rest. Verify routes independently.

### Optional Docker deployment

Copy the backend example to a new local file at `backend/.env`, set a fresh random `JWT_SECRET` and run `docker compose up --build` from the repository root. Open [the local site](http://127.0.0.1:3000). Nginx serves the same static export and forwards API requests to FastAPI. Keep its backend port private. The Docker stack is independent of the hosted Vercel site.

The development seed script only creates missing accounts with passwords supplied via `DEMO_PASSWORD_ARJUN`, `DEMO_PASSWORD_PRIYA` or `DEMO_PASSWORD_VIKRAM`. It refuses to run in production. The public UI uses guest sessions.

### Continuous integration

Pull requests and pushes to main run Python tests, frontend type checks, build, npm audit, a source-tree secret scan and a Compose smoke test. The scan covers the current checkout. Always revoke previously exposed credentials even after removing them from tracked files.

## Project materials

The original design mockups, download utilities and May 2026 report are kept for reference. The report describes an earlier architecture. Use this README for the current configuration. The optional download and report tools require Requests and python-docx respectively. They are excluded from the Vercel deployment.
