<div align="center">

# Horizon Hopper

**Plan a trip across Tamil Nadu, compare routes, and refine the itinerary in your own words.**

[![CI](https://github.com/Pranav-422/Horizon-Hopper/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Pranav-422/Horizon-Hopper/actions/workflows/ci.yml)

[**Open the live planner ↗**](https://horizon-hopper.vercel.app) · [Try a trip](#try-a-trip) · [Run locally](#run-locally) · [Explore the API](#explore-the-api) · [Contribute](#contribute)

</div>

Horizon Hopper helps you decide how to get there, where to stay, and what to visit. Pick from **23 destinations** in the web planner and tell it whether you're traveling for leisure, a commute, a meeting, or an interview. You can try the full planning flow as a guest without an account or an API key.

## Try a trip

**Chennai → Madurai** &nbsp;·&nbsp; Leisure &nbsp;·&nbsp; ₹5,000 budget

1. Open the [live demo](https://horizon-hopper.vercel.app) and select **Start planning**.
2. Under **Full Experience**, select **Plan a full trip**. Choose Chennai as your departure point and Madurai as your destination.
3. Keep the ₹5,000 budget and select **Generate My Plan**. Open a transport card to see the route on the map.
4. Enter **Show only buses** under **Feedback & Refine**, then select **Refine My Itinerary**. The transport list narrows to the SETC bus and the itinerary updates with it.

Here's what the bundled data and default planner returned for that trip in v3.1.0.

| Transport | Estimated time | Estimated cost |
| --- | ---: | ---: |
| Pandian Express | 8 h 30 min | ₹245 |
| SETC A/C bus | 10 h 06 min | ₹760 |
| Self-drive or rental car | 9 h 26 min | ₹6,078 |
| Cab | 9 h 26 min | ₹7,091 |

The full plan also suggested three stays and five places to visit, including Meenakshi Amman Temple and Thirumalai Nayakkar Palace. For a transport-focused plan, choose **One Day Trip** instead.

> [!NOTE]
> The budget helps rank stays. Some options can exceed it. Fares, routes, travel times and hotel prices are estimates. Confirm schedules and availability with the operator before you travel.

## How it works

```mermaid
flowchart TD
    A["Next.js planner"] -->|"Trip details and guest token"| B["FastAPI"]
    B --> C["Resolve locations and identify trip purpose"]
    C --> D["Compare transport"]
    C --> E["Rank stays for full trips"]
    C --> F["Find attractions"]
    G[("Bundled CSV data")] --> D
    G --> E
    G --> F
    D --> H["Build itinerary and map data"]
    E --> H
    F --> H
    H --> I["Route cards, map and itinerary"]
    I -->|"Refine one section"| B
```

- **Location matching** resolves aliases such as `Madras` and `Trichy` to Chennai and Tiruchirappalli. The API rejects unknown places so a plan cannot silently start at the wrong city.
- **Travel estimates** use the bundled rail schedule when a direct match exists. For roads, the planner estimates distance at 1.2 times the straight-line distance and uses different speeds for city and highway travel.
- **Maps** use Leaflet and OpenStreetMap tiles. Road geometry comes from OSRM when available. The frontend also has a local rail network and a straight-line fallback.
- **Refinement** recognizes requests such as “Show only buses” or “Show temple attractions only.” If a filter finds no match, the planner keeps the available suggestions.
- **Optional Groq support** can help classify the trip, compare transport and write the itinerary. The planner also works with rules and templates. Destinations without local attraction data may use Wikipedia.

### Where to find the code

| Area | Start here |
| --- | --- |
| Web interface | [Next.js pages](frontend/src/app) · [Planner dashboard](frontend/src/components/planner-dashboard.tsx) · [Map](frontend/src/components/map-canvas.tsx) |
| Sessions and API | [Browser session](frontend/src/lib/session.ts) · [FastAPI routes](backend/app/api/routes.py) · [Request models](backend/app/models/schemas.py) |
| Planning logic | [Trip pipeline](backend/app/agents/single_call_agent.py) · [Feedback filters](backend/app/agents/feedback_agent.py) · [Response formatter](backend/app/services/formatter.py) |
| Travel data | [153 rail records](backend/data/railway_schedule.csv) · [108 stays](backend/data/stays.csv) · [86 attractions](backend/data/attractions.csv) · [Metro](backend/data/metro_routes.csv) · [Offices](backend/data/offices.csv) |

## Run locally

Use **Python 3.12**, **Node.js 24**, npm and Git. The frontend uses Next.js 15, React 19 and TypeScript. The API runs on FastAPI and Uvicorn.

```sh
git clone https://github.com/Pranav-422/Horizon-Hopper.git
cd Horizon-Hopper
```

### 1. Start the API

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.txt
.venv/bin/python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

Check [API health](http://127.0.0.1:8000/api/health) or open the [interactive API docs](http://127.0.0.1:8000/docs).

### 2. Start the web app

In a second terminal, run these commands from the repository root.

```sh
npm ci --prefix frontend
npm run dev --prefix frontend
```

Open [localhost:3000](http://localhost:3000) and select **Start planning**. The development server forwards requests under `/api` to port 8000. To use a different backend, set `BACKEND_URL` in `frontend/.env.local` and restart the frontend.

<details>
<summary><strong>Run both services with Docker Compose</strong></summary>

Create `backend/.env` from [the example](backend/.env.example) if you don't already have one. Set `JWT_SECRET` to a fresh random value of at least 32 characters. You can generate one locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

```sh
docker compose up --build
```

Open [127.0.0.1:3000](http://127.0.0.1:3000). Nginx serves the static frontend and proxies API calls to FastAPI on the private Compose network. SQLite data lives in the `hh-data` volume. Stop the stack with `docker compose down`.

</details>

## Explore the API

The following Python example uses `httpx`, included in the development requirements. Run it with the virtual environment's Python while the local API is running.

```python
import httpx

with httpx.Client(base_url="http://127.0.0.1:8000/api/", timeout=60) as client:
    guest = client.post("auth/demo", json={}).raise_for_status().json()
    client.headers["Authorization"] = f"Bearer {guest['token']}"

    trip = {
        "source": "Chennai",
        "destination": "Madurai",
        "purpose": "Leisure / Tourism",
        "budget": "5000",
        "service_mode": "full_package",
    }
    plan = client.post("trips/plan", json=trip).raise_for_status().json()
    for item in plan["sections"]["commute"]["items"]:
        print(item["mode"], item["duration"], item["price"])

    # Keep the latest token so the next request includes updated guest history.
    client.headers["Authorization"] = f"Bearer {plan['token']}"
    changes = {
        "result": plan["agent_result"],
        "trip_context": plan["trip_context"],
        "service_mode": plan["service_mode"],
        "feedback": "Show only buses",
    }
    revised = client.post("trips/refine", json=changes).raise_for_status().json()
    print(revised["sections"]["itinerary"])
```

<details>
<summary><strong>Endpoints and error responses</strong></summary>

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Check the running API version |
| POST | `/api/auth/demo` | Start a guest session |
| POST | `/api/auth/login` | Sign in to an existing database account on a stateful backend |
| GET | `/api/auth/me` | Read the current profile |
| POST | `/api/trips/plan` | Generate a `full_package` or `travel_only` plan |
| POST | `/api/trips/refine` | Revise a previous plan with feedback |
| GET, PATCH | `/api/users/{user_id}/memory` | Read or change your preferences |
| POST | `/api/users/{user_id}/feedback` | Save a feedback note |

Use the bearer token for profile, trip and memory requests. Use the ID returned in `guest["user"]["id"]` for user-specific paths. Keep the newest token whenever a response includes one.

- **401** — Start a new session if your token is missing or expired.
- **403** — Check that the requested profile belongs to the current session. Account login is disabled on Vercel.
- **422** — Check the city, service mode and input lengths.
- **429** — Wait for the number of seconds in the `Retry-After` header before retrying.

</details>

## Configuration and privacy

Local development works without an environment file. If you need custom settings, start with [`backend/.env.example`](backend/.env.example). Keep real keys in a private environment file or your deployment settings.

| Variable | Default behavior |
| --- | --- |
| `JWT_SECRET` | Local development generates a temporary signing key. Production requires a private random value of at least 32 characters. |
| `GROQ_API_KEY` | Optional. Enabling it sends trip details to Groq for model-assisted planning. |
| `LLM_TIMEOUT_SECONDS` | 8 seconds per model request |
| `CORS_ORIGINS` | Empty for same-origin use. Specify allowed origins as a comma-separated list for direct cross-origin requests. |
| `RATE_LIMIT_LOGIN_PER_MIN` | 10 combined guest creation and login requests per IP, per process |
| `RATE_LIMIT_PLAN_PER_MIN` | 10 combined planning and refinement requests per IP, per process |

**Guest sessions** keep the latest five trip summaries, three feedback notes and current preferences in a signed token stored in the browser tab. The token is readable by the browser and expires after 24 hours. Updates can issue a fresh token. Sign out to clear the tab's session. Avoid entering sensitive details.

**Local accounts** use SQLite. The optional [seed script](backend/scripts/seed_demo_users.py) creates only development users with explicitly supplied passwords. The public Vercel deployment uses stateless guest sessions.

## Deploy on Vercel

1. Import the repository **root** and choose the **Other** framework preset. The [Vercel configuration](vercel.json) builds the frontend and routes `/api/*` to the [Python entry point](api/index.py).
2. Set a distinct `JWT_SECRET` for each environment you deploy. Add `GROQ_API_KEY` only if you want model-assisted planning.
3. Deploy and check `/api/health`. Start a guest session and run the [sample trip](#try-a-trip) to verify the frontend and API together.

The frontend build produces `frontend/out`. Publishing that directory alone leaves the planner without its Python API. For multiple instances, use a shared rate limiter and spending controls before enabling paid model calls.

## Contribute

Found a route with a missing train or a city alias that doesn't resolve? Include the source, destination, travel mode and expected result in an [issue](https://github.com/Pranav-422/Horizon-Hopper/issues). For data corrections, include a source and the date you checked it.

For code changes, create a branch from `main`, add a regression test where relevant, and run these checks from the repository root with the virtual environment active.

```sh
cd backend
python -m pytest -q
cd ..
npm run typecheck --prefix frontend
npm run build --prefix frontend
npm audit --prefix frontend --omit=dev --audit-level=high
```

Open a pull request against `main` with a short description of the change and how you tested it. The [CI workflow](.github/workflows/ci.yml) runs backend tests, frontend checks, a secret scan and a Docker Compose smoke test.

[Meet the contributors](https://github.com/Pranav-422/Horizon-Hopper/graphs/contributors) · [See the code review](CODE_REVIEW.md) · [Open Horizon Hopper](https://horizon-hopper.vercel.app)
