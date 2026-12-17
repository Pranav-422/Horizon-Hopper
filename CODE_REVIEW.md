# Horizon Hopper code review

[Open the live planner](https://horizon-hopper.vercel.app)

**Release assessment** — Suitable for a guest demo with sample data. Prioritize route accuracy and persistent account design before using it for real bookings or private travel records.

## Changes in this release

| Priority | Original issue | Change |
| --- | --- | --- |
| Critical | The user directory returned memory, feedback accepted arbitrary user IDs and the frontend contained passwords. | Removed the public directory and password autofill. Memory and feedback require a valid signed session with a matching subject. See `backend/app/api/routes.py`. |
| Critical | A known JWT signing key, a plaintext fallback and a user backup were bundled with the original project. | Configured a random production signing key, rejected malformed password hashes and excluded credentials, backups and databases from release files. See `backend/app/core`. |
| Build blocker | The blanket `lib/` Git rule excluded frontend modules. API routes imported a missing proxy. | Restored session utilities and TypeScript types. Forwarded development requests to FastAPI and routed production API requests directly to a Python function. |
| High | SQLite initialized on import and account tests depended on local records. | The Vercel app uses isolated signed guest sessions. Tests create synthetic accounts in a temporary database. Existing account login remains local. |
| High | The original npm audit reported 1 critical, 4 high and 1 moderate finding. | Updated Next.js, React and affected transitive dependencies. A clean install and repeat npm audit reported zero known findings. |
| Medium | Train durations in hours disappeared from the results, cab ranges were truncated and some cities matched offices. | Fixed the parser and prioritized exact city matches. Separated Chengalpattu from Mahabalipuram. |
| Medium | Feedback was written twice. Refinements could leave the itinerary unchanged. | Consolidated feedback writes and rebuilt the itinerary after filtering transport, accommodation or attractions. |
| Medium | The UI showed sample notifications, fabricated match scores and an edit button that discarded changes. | Removed mock account activity and scores. Preference edits now update the signed session. Fixed missing fallback images and improved narrow-screen layouts. |
| Performance | 270 hotel images contained 43 distinct files. | Mapped equivalent image names to the same JPEG. The updated source ZIP is about 37 MB, compared with 91 MB for the original archive. |

## Recommended next changes

1. **Validate travel times before public promotion.** In `backend/app/utils/maps_tool.py` the fixed 3.4 minutes per straight-line kilometre gives unrealistic long-distance estimates. The live Chennai–Madurai example showed 1,475 minutes by bus. Replace the multiplier with road routing and current operator timetables. Clearly flag missing services, out-of-budget hotels and sample images. Verify image rights before commercial use.
2. **Decide how to handle private accounts.** Use a managed database, authenticated identity, retention controls and revocable sessions for durable profiles. Guest data currently includes five recent trip summaries and three feedback notes in a signed, readable browser token. This is unsuitable for sensitive information. Rotate any real passwords reused from the original sample credentials and review any earlier shared copies of the backup.
3. **Protect public endpoints before enabling Groq.** Add per-client limits, quotas, timeouts and spending alerts. Document which trip fields leave the app. No Groq key was configured in this deployment. Core planning and basic filters use bundled data and rules. Maps and some attraction lookups depend on external services.
4. **Return structured data from the agents.** Replace text parsing in `backend/app/services/formatter.py` with typed results for price, duration, route and data provenance. Add tests for missing schedules, complex constraints and conflicting preferences.
5. **Automate release checks.** Add continuous integration for clean installs, Python dependency scanning, TypeScript checks, backend tests and a browser journey at desktop and mobile widths. Pin the tested Python dependency graph and update the test client when moving off its deprecated HTTPX integration.

## Verification

- The shipped test suite passed all 40 tests. Starlette emitted one test-client deprecation warning.
- The frontend built locally and on Vercel. The final production API returned working full-package and travel-only results. A buses-only refinement reduced four options to one and a second guest received HTTP 403 when requesting the first guest's history.
- Browser checks covered starting a guest session, planning Chennai to Madurai, viewing history, saving Train and Vegan preferences and signing out.
- The ZIP passed its integrity check. Its runtime files match the staged final release. The original archive remains unchanged.

This was a source review and functional check. The npm audit covers the JavaScript dependency tree. It does not certify the API, third-party datasets, travel times or Python dependency chain.
