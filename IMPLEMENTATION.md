# Safar Express — Implementation Log

Track every feature added to the system. Update this file after each completed build step.

| Status | Meaning |
|--------|---------|
| ✅ Done | Implemented and verified |
| 🚧 In progress | Currently building |
| ⏳ Pending | Not started yet |
| ⏭️ Skipped | Deferred / out of scope |

---

## Phase 1 Features

### Infra & Database
| # | Feature | Status | Notes / Files |
|---|---------|--------|---------------|
| 1.1 | Repo scaffold (`.gitignore`, README, folder layout) | ✅ Done | Present: root README, `.gitignore`, backend/frontend layout. |
| 1.2 | `docker-compose.yml` — Postgres 16 | ✅ Done | `docker-compose.yml`; `docker compose up -d` succeeds and `safarai-db` is healthy on host port 5433 (5432 is used by Windows PostgreSQL). |
| 1.3 | DB schema (`cities`, `company_info`, `terminals`, `routes`, `trips`, `bookings`, `seats`) | ✅ Done | `backend/db/schema.sql`; verified seven application tables in the database (11 total including LangGraph checkpoint tables). |
| 1.4 | Seed data — 16 cities, terminals, company policies | ✅ Done | `backend/scripts/seed.py`; verified 16 cities, 19 terminals, and 8 company info records in Postgres. |
| 1.5 | Seed data — 26 city pairs (52 directed routes) | ✅ Done | `backend/scripts/seed.py`; verified 52 directed routes. |
| 1.6 | Trip generation (next 7 days) + 40 seats/trip | ✅ Done | `backend/scripts/seed.py`; verified 1,764 trips from 2026-11-28 through 2026-12-04 and 70,560 seat rows (40 per trip). |

### Backend Core
| # | Feature | Status | Notes / Files |
|---|---------|--------|---------------|
| 2.1 | Config (`pydantic-settings`) + `.env.example` | ✅ Done | `backend/app/config.py`, `backend/.env.example`; loaded settings and connected with `DATABASE_URL` on port 5433. |
| 2.2 | DB connection pool (`psycopg` pool) | ✅ Done | `backend/app/db.py`; fresh API startup and `/health` confirmed the pool can query Postgres. |
| 2.3 | Domain errors + `/health` endpoint | ✅ Done | `/health` returned database up; domain/API errors are exercised through API tests. |
| 2.4 | City normalisation + aliases + fuzzy match | ✅ Done | `backend/app/cities.py`; aliases and fuzzy matching pass `test_city_aliases_and_fuzzy`. |
| 2.5 | Catalog service (routes, trips, terminals, destinations, seats) | ✅ Done | `backend/app/services/catalog.py`; catalog tests pass and live cities/routes/destinations/trips endpoints returned data. |
| 2.6 | Company service (profile + policies) | ✅ Done | `backend/app/services/company.py`; company policy lookup covered by catalog/API tests. |
| 2.7 | Booking service — atomic hold / release / confirm / cancel | ✅ Done | `backend/app/services/booking.py`; hold/confirm/release, expiry, validation, and concurrent seat acquisition pass backend tests. |
| 2.8 | Receipt PDF generation (`reportlab` + QR) | ✅ Done | `backend/app/services/receipts.py`; booking API test downloads a generated PDF. |
| 2.9 | Storage interface (`LocalStorage`) | ✅ Done | `backend/app/services/storage.py`; local receipt storage exercised through booking and PDF download flow. |
| 2.10 | REST API — public, bookings, admin, receipts | ✅ Done | `backend/app/api/`; booking API flow and admin auth/API routes pass tests; public catalog endpoints passed local smoke checks. |
| 2.11 | Internal expired-hold cleanup endpoint | ✅ Done | `backend/app/api/internal.py`; protected maintenance routes are present and token-gated. Expired-hold release is covered at service level. |
| 2.12 | Booking confirmation email + retry outbox | ✅ Done | Transactional outbox and protected retry endpoint implemented and tested. Actual Brevo/SMTP delivery still requires valid sender and SMTP credentials. |

### AI Agent
| # | Feature | Status | Notes / Files |
|---|---------|--------|---------------|
| 3.1 | LLM factory (AI Studio + Vertex AI Gemini via ADC) | ✅ Done | `backend/app/agent/llm.py`; both provider configurations are tested without network. Vertex uses project/location settings and ADC; live invocation needs local Google Cloud CLI credentials. |
| 3.2 | Agent tools wrapping service layer | ✅ Done | `backend/app/agent/tools.py`; service wrappers are implemented; trip tool delegation/limit has a unit test. |
| 3.3 | System prompt (EN + Roman Urdu, single-company) | ✅ Done | `backend/app/agent/prompts.py`; prompt requirements and current payment guidance are tested. |
| 3.4 | LangGraph StateGraph + confirmation `interrupt()` | 🚧 In progress | `backend/app/agent/graph.py` implements LangGraph and confirmation interrupts; confirmation classification is tested, but full model-driven conversation needs a valid Gemini key. |
| 3.5 | Postgres checkpointer (session persistence) | 🚧 In progress | `backend/app/agent/runner.py`; Postgres checkpointer initializes and shuts down cleanly. Multi-turn persistence was not verified against a live model session. |
| 3.6 | `run_turn` runner + retry / fallback | 🚧 In progress | `backend/app/agent/runner.py`; live model retry/fallback behavior was not exercised because no usable Gemini key is configured. |
| 3.7 | `POST /api/chat` endpoint | ✅ Done | `backend/app/api/chat.py`; request/response behavior tested with a mocked agent so no external model call is made. |
| 3.8 | Terminal chat CLI + tool CLI + smoke LLM | 🚧 In progress | Tool CLI and chat CLI startup/clean exit verified. `smoke_llm.py` requires a valid Gemini key and was not run against the provider. |

### Frontend (Next.js)
| # | Feature | Status | Notes / Files |
|---|---------|--------|---------------|
| 4.1 | App layout, Navbar, Tailwind theme | ✅ Done | Layout, navigation, and theme pass frontend lint, TypeScript, and production build. |
| 4.2 | Home — SearchForm + popular routes | ✅ Done | Home search and popular routes render; local API returned city/route data; production route smoke returned HTTP 200. |
| 4.3 | Search results — TripCards + filters | ✅ Done | Search page and filters pass frontend build; trips API returned seeded trip results. |
| 4.4 | Trip page — SeatMap + hold + passenger form + countdown | ✅ Done | Seat map, hold/confirm, passenger validation, and countdown are implemented; booking and concurrency flows pass backend tests. |
| 4.5 | Booking confirmation + receipt download | ✅ Done | Confirmation and receipt UI builds; backend booking test downloads the generated PDF. Checkout status names Stripe or Safepay correctly. |
| 4.6 | Company info / policies page | ✅ Done | Company information/policies route passes production build and HTTP 200 smoke check. |
| 4.7 | Admin page (stats + bookings table) | ✅ Done | Separate protected admin routes; login/session/logout, stats, bookings, and access control tested. Configure credentials in backend environment. |
| 4.8 | Floating ChatWidget (quick replies + agent activity) | 🚧 In progress | `frontend/components/ChatWidget.tsx` builds and chat API contract is tested with a mocked agent. Live conversation requires a valid Gemini API key. |
| 4.9 | `lib/api.ts`, `session.ts`, `format.ts` | ✅ Done | API client, session, and format modules compile and pass production build. |

### Quality & Deploy Prep
| # | Feature | Status | Notes / Files |
|---|---------|--------|---------------|
| 5.1 | pytest — catalog, booking, concurrency, API | ✅ Done | Full backend pytest suite: 33 passed, including catalog, booking, concurrency, payments, admin, chat contract, and internal auth. |
| 5.2 | Backend + frontend Dockerfiles (Cloud Run) | 🚧 In progress | Both Docker images build. The standalone frontend returned HTTP 200 with a custom `PORT`; backend database/socket startup and deployed Cloud Run health remain unverified. |
| 5.3 | README (setup + Phase 2 plan) | ✅ Done | Root README includes setup and Phase 2 notes; backend/frontend checks pass. |
| 5.4 | Google Cloud deployment runbook | ✅ Prepared | `docs/DEPLOY.md` documents Cloud SQL, schema/seed jobs, Secret Manager, Cloud Run services, and environment variables. No cloud resources were created. |

---

## Changelog

### 2026-11-29 — Google Cloud deployment preparation
- Updated the backend container to default to Cloud Run's port 8080 while honoring the injected `PORT`; added a standalone Next.js frontend container with `NEXT_PUBLIC_API_URL` and WhatsApp build arguments. Added Docker ignore files to keep local environments and secrets out of build contexts.
- Added a guarded `scripts.bootstrap_db` command to apply the baseline schema and migrations only to a fresh database. Added tests for ordered initialization and refusing an existing schema.
- Added `docs/DEPLOY.md` with PowerShell `gcloud` commands for a small Cloud SQL PostgreSQL instance, Cloud Run jobs/services, Artifact Registry, Secret Manager, Unix-socket `DATABASE_URL`, and a full service environment-variable inventory.
- The seed script truncates existing application data and must only be run once against a fresh database. Cloud Run receipt files are ephemeral; durable storage is still required before relying on persistent receipt links.
- Both Docker image builds passed; the frontend standalone container returned HTTP 200 when started with `PORT=18080`. Backend startup against Cloud SQL and deployed service health remain unverified.
- No Google Cloud provisioning or deployment was performed.

### 2026-11-28 — Repository audit
- Reconciled tracker statuses with the current source tree. Present code is marked in progress until runtime verification succeeds; absent frontend routes remain pending.
- Initial verification was limited by the shell's Python alias and Docker permissions. Follow-up checks found a Windows PostgreSQL process colliding with Docker on port 5432; Safar Express now uses port 5433, and a fresh API process reports database up. Frontend lint/build issues found at audit were fixed in Step 11.
- Section 12 step 11 was the first unbuilt group; its website routes are now implemented. Live booking acceptance remains unverified because the API database cannot be started here.

### 2026-11-28 — Step 11: Website booking flow
- Added home search and popular routes, searchable/filterable trip results, trip details with seat selection and polling, temporary seat holds, passenger confirmation, countdown, and booking receipt page.
- Updated the shared layout and metadata, removed build-time Google Fonts fetching, and fixed the impure date initializer found by lint.
- Files: `frontend/app/page.tsx`, `frontend/app/layout.tsx`, `frontend/app/globals.css`, `frontend/app/search/page.tsx`, `frontend/app/trips/[id]/page.tsx`, `frontend/app/booking/[code]/page.tsx`, `frontend/components/SearchForm.tsx`, `frontend/components/SearchResults.tsx`, `frontend/components/TripBooking.tsx`, `frontend/components/BookingDetails.tsx`, `frontend/lib/api.ts`.
- Verification: `npm.cmd run lint`, `node_modules/.bin/tsc.cmd --noEmit`, and `npm.cmd run build` pass. Manual booking remains unverified; the pre-existing Uvicorn process on port 8000 still needs a restart to load the new database port.

### 2026-11-28 — Safar Express database port conflict
- Windows PostgreSQL and Docker both occupied host port 5432. Moved the Docker host mapping and app defaults to 5433, updated the local backend `.env` DB URLs, and changed the test DB bootstrap to derive its admin URL from settings.
- Recreated the container without removing `pgdata`; verified the expected DB login, the seven application tables, and `/health` returning `status=ok, database=up` from a fresh API process on port 8001.
- Files: `docker-compose.yml`, `backend/.env` (local/ignored), `backend/.env.example`, `backend/app/config.py`, `backend/tests/conftest.py`.

### 2026-11-28 — Step 12: ChatWidget
- Added the floating chat panel, persistent session ID, initial suggestions, typing state, confirmation quick replies, receipt download link, and collapsible tool activity details.
- Files: `frontend/components/ChatWidget.tsx`, `frontend/app/layout.tsx`, `frontend/lib/session.ts`.
- Verification: `npm.cmd run lint`, `node_modules/.bin/tsc.cmd --noEmit`, and `npm.cmd run build` pass. Live chat remains unverified because the configured Google API key is a placeholder.

### 2026-11-28 — Seed local demo data
- The database was empty, so ran `python -m scripts.seed` after moving Safar Express to host port 5433.
- Verified 16 cities, 19 terminals, 8 company info rows, 52 directed routes, 1,764 trips across the next seven Pakistan-local dates, and 70,560 seats (40 per trip). API checks returned 16 cities, 52 routes, 10 Islamabad destinations, and 5 Islamabad-to-Lahore trips for 2026-11-29; frontend returned HTTP 200.
- No application code changed in this seed step. The command is safe to rerun, but it truncates existing demo bookings and seed data.

<!-- Append dated entries as features land. Example:
### 2026-11-28 — Step 1
- Added docker-compose + schema.sql
-->


### 2026-11-28 ? Step 13: Admin portal and customer polish
- Added a separate admin sign-in and operations dashboard with booking search/status filters, route occupancy, stats, logout, and protected backend endpoints. Admin credentials are configured through environment variables; no default password is shipped.
- Replaced the seat layout with an SVG coach diagram and accessible 2+aisle+2 interactive seats; hid the customer navigation and chat widget on admin routes. Added the company information/policies page.
- Files: `backend/app/config.py`, `backend/app/security.py`, `backend/app/schemas.py`, `backend/app/api/admin.py`, `backend/scripts/hash_admin_password.py`, `backend/tests/test_admin_security.py`, `backend/.env.example`, `frontend/app/admin/page.tsx`, `frontend/app/admin/login/page.tsx`, `frontend/app/info/page.tsx`, `frontend/components/admin/AdminDashboard.tsx`, `frontend/components/admin/AdminLoginForm.tsx`, `frontend/components/SeatMap.tsx`, `frontend/components/Navbar.tsx`, `frontend/components/ChatWidget.tsx`, `frontend/app/layout.tsx`, `frontend/lib/api.ts`, `README.md`.
- Verification: frontend lint, TypeScript check, production build, and backend pytest pass (`13 passed`). Live admin sign-in still requires environment configuration and an API restart.


### 2026-11-28 ? Step 14: Real bus photography
- Added a real Unsplash coach photograph to the customer home-page hero, with a dark overlay for legible text and a visible photographer/source credit.
- Verification: frontend lint, TypeScript check, and production build pass. The photo is served from Unsplash at runtime and therefore requires browser internet access.


### 2026-11-28 ? Step 15: Bus photo gallery
- Added three additional real coach photographs in a responsive homepage gallery, each with a visible photographer credit and Unsplash source link.
- Verification: frontend lint, TypeScript check, and production build pass. Photos are hosted by Unsplash and need browser internet access.


### 2026-11-28 ? Step 16: Booking confirmation email
- Booking form now requires a customer email. Booking creation and outbox insertion share the database transaction; confirmation emails include reference, route, departure, seats, fare, and ticket link. SMTP delivery is attempted immediately when configured and failures retry with backoff. A bearer-token-protected dispatcher supports scheduled retry. Internal maintenance routes are now protected by the same token.
- Added an idempotent migration and setup docs. Applied the migration to the local development database. Existing agent/CLI booking calls can omit email, while customer web bookings require it.
- Files: `backend/app/config.py`, `backend/app/schemas.py`, `backend/app/api/bookings.py`, `backend/app/api/internal.py`, `backend/app/services/booking.py`, `backend/app/services/email.py`, `backend/db/schema.sql`, `backend/db/migrations/0001_email_confirmations.sql`, `backend/scripts/migrate.py`, `backend/scripts/seed.py`, `backend/tests/conftest.py`, `backend/tests/test_booking.py`, `backend/tests/test_api.py`, `backend/.env.example`, `frontend/components/PassengerForm.tsx`, `frontend/components/TripBooking.tsx`, `frontend/components/BookingDetails.tsx`, `frontend/lib/api.ts`, `README.md`.
- Verification: backend pytest passes (`13 passed`), frontend lint and production build pass. TypeScript completed during the production build. Live email delivery remains unverified because no SMTP credentials are configured.


### 2026-11-28 ? Step 17: Brevo SMTP setup
- Set Brevo as the default relay (`smtp-relay.brevo.com:587` with STARTTLS), require SMTP authentication, and documented use of the Brevo SMTP login/key and verified sender. Updated local ignored `backend/.env` with the relay host/port while leaving account credentials and sender blank.
- Verification: Python compile check passes and backend pytest passes (`13 passed`). No email was sent because account credentials are not configured.


### 2026-11-28 ? Step 18: Live admin booking notifications
- Admin dashboard polls the authenticated bookings and stats endpoints every five seconds while visible. It refreshes the table and KPIs and shows an accessible in-dashboard alert for each newly observed booking without repeating notifications from the initial load.
- Files: `frontend/components/admin/AdminDashboard.tsx`.
- Verification: frontend lint and production build (including TypeScript) pass. Notifications require the admin dashboard to be open; delivery when the admin is away is not included.

| 5.4 | Safepay hosted checkout + payment reconciliation | ✅ Done | Safepay hosted checkout and reconciliation implemented; signature/reconciliation paths tested. Live sandbox checkout and webhook delivery require merchant credentials and a public HTTPS endpoint. |

### 2026-11-28 ? Step 19: Safepay hosted checkout
- Added Safepay sandbox/production configuration, server-created hosted checkout sessions, payment ledger and idempotent signed webhook reconciliation. Only a verified webhook with matching PKR amount and `TRACKER_ENDED` state marks a booking paid. Customer booking details show the payment state and checkout action; the admin table reports online payment state and online revenue.
- Applied migration `0002_safepay_payments.sql` to the local database. Checkout remains disabled until the Safepay merchant API key, secret key, and webhook signing secret are set locally; provider callbacks also require a public HTTPS endpoint. No live payment was attempted.
- Verification: backend pytest `15 passed`; Python compile check, frontend lint, TypeScript check, and production build pass. `/health` on port 8000 reports database up. Sandbox checkout remains unverified without Safepay credentials.
- Files: `backend/app/config.py`, `backend/app/services/payments.py`, `backend/app/api/payments.py`, `backend/app/api/bookings.py`, `backend/app/main.py`, `backend/app/services/booking.py`, `backend/db/schema.sql`, `backend/db/migrations/0002_safepay_payments.sql`, `backend/scripts/seed.py`, `backend/tests/conftest.py`, `backend/tests/test_booking.py`, `backend/tests/test_payments.py`, `backend/.env.example`, `frontend/lib/api.ts`, `frontend/components/BookingDetails.tsx`, `frontend/components/admin/AdminDashboard.tsx`, `README.md`.

| 5.5 | Explicit simulated payment for demo | ✅ Done | Demo payment behavior and production guard tested; demo revenue is excluded from provider revenue. |

### 2026-11-28 ? Step 20: Demo payment mode
- Added a local demo-payment endpoint that records the chosen booking as paid with provider `demo`; customer UI clearly states no money was charged, and admin payment badges identify demo records. Demo revenue is excluded from provider-confirmed revenue.
- Enabled `DEMO_PAYMENTS_ENABLED=true` and `SAFEPAY_ENV=sandbox` in the local ignored `backend/.env` so the feature is available after restarting the backend. No schema migration is needed.
- Verification: backend pytest `17 passed`; Python compile check, frontend lint, TypeScript check, and production build pass. Production-mode guard is covered by test.
- Files: `backend/app/config.py`, `backend/app/services/payments.py`, `backend/app/api/bookings.py`, `backend/app/services/booking.py`, `backend/tests/conftest.py`, `backend/tests/test_booking.py`, `backend/tests/test_payments.py`, `backend/.env.example`, `backend/.env` (local/ignored), `frontend/lib/api.ts`, `frontend/components/BookingDetails.tsx`, `frontend/components/admin/AdminDashboard.tsx`, `README.md`.

| 5.6 | Stripe test-mode Checkout | ✅ Done | Stripe test checkout and signed webhook reconciliation implemented/tested. Live sandbox API and callback delivery require user keys and a public HTTPS endpoint. |

### 2026-11-28 ? Step 21: Stripe test-mode payments
- Added Stripe hosted Checkout Sessions in PKR, test-secret-only configuration, a signed webhook endpoint for `checkout.session.completed`, and amount/currency/booking-reference validation before paid status. The UI labels Stripe Test Mode; the demo simulator is disabled and is mutually exclusive with the Stripe provider.
- Set local `PAYMENT_PROVIDER=stripe` and `DEMO_PAYMENTS_ENABLED=false`. Stripe keys remain blank until supplied by the user in `backend/.env`. No Stripe API request or charge was made.
- Stripe test records now use the distinct `stripe_test` provider label and never count as real revenue; Safepay sandbox records are also excluded from live revenue. Customer/admin views label test-mode payments clearly.
- Checkout errors now surface Stripe's safe error code and parameter name (never secret values); the invalid-key error path is covered by a focused integration test.
- On a reported Stripe HTTP 400 with no code, extended diagnostics to surface Stripe's error type/message and parameter while redacting key-shaped values; focused test covers this branch.
- Verification: backend pytest `19 passed`; Python compile check; frontend lint, TypeScript check, production build pass. Started the app with the backend virtual environment on port 8001; startup succeeded and OpenAPI includes `/api/payments/stripe/webhook`.
- Files: `backend/app/config.py`, `backend/app/services/payments.py`, `backend/app/api/payments.py`, `backend/app/services/booking.py`, `backend/tests/conftest.py`, `backend/tests/test_booking.py`, `backend/tests/test_payments.py`, `backend/.env.example`, `backend/.env` (local/ignored), `frontend/components/BookingDetails.tsx`, `README.md`.

| 5.7 | Admin notification bell + payment display polish | ✅ Done | Fare display, payment labels, and red admin notification bell implemented; frontend lint, type-check, build, and route smoke pass. |

### 2026-11-28 ? Step 22: Payment label and notification controls
- Changed the Stripe button to show the fare amount, while retaining a clear notice that test-mode payments do not charge real money. Admin payment badges now show only the status; revenue continues excluding test and simulated payments.
- Replaced the inline green booking alert with a red header bell, unread count, dropdown booking list, clear action, outside-click close, and Escape-key close. Existing five-second polling feeds new booking notifications.
- Verification: frontend lint, TypeScript check, and production build pass.
- Files: `frontend/components/BookingDetails.tsx`, `frontend/components/admin/AdminDashboard.tsx`.

### 2026-11-28 - Feature verification audit
- Re-ran the complete backend suite after adding route-level coverage: `23 passed`. Coverage includes catalog, booking/seat concurrency, receipts, payment service reconciliation and signature checks, admin authentication, chat endpoint wiring with a mocked agent, Stripe webhook signature gate/dispatch, and internal email-dispatch token enforcement. Removed a vacuous catalog price assertion; departure ordering is asserted directly.
- Frontend verification: `npm.cmd run lint`, `node_modules/.bin/tsc.cmd --noEmit`, and `npm.cmd run build` all pass. Production routes `/`, `/search`, `/info`, `/admin/login`, and `/admin` returned HTTP 200 from a local production server. Booking pending status now names the selected checkout provider (Stripe or Safepay).
- Local API smoke: `/health` returned database up; cities, routes, company info, destinations, and trip search returned data. Protected admin endpoints returned 401 without a session. `docker compose config --quiet` passes, but Docker Engine is inaccessible in this environment, so image build/container health were not verified.
- External integrations remain unverified against providers: actual SMTP/Brevo delivery, Stripe or Safepay sandbox checkout and callback delivery, and Gemini model responses. Tests mock these outbound calls; no email or payment was sent during verification. A valid Google API key is needed for live agent responses.
- `docs/SPEC.md` and `IMPLEMENTATION_LOG.md` are absent in this checkout; the available tracker is `IMPLEMENTATION.md`. The original numbered specification Section 12 is therefore unavailable here. Feature status above reflects these checks and does not imply production-provider verification.
- Files changed in this audit: `backend/tests/test_api.py`, `backend/tests/test_catalog.py`, `frontend/components/BookingDetails.tsx`.

### 2026-11-28 - Phase 1 tracker reconciliation and agent cleanup
- Reconciled the feature table against the repository and verification results. Marked implemented and verified backend, frontend, booking, payment simulation, checkout reconciliation code paths, admin, and API features as Done. Kept live Gemini conversation/checkpointer persistence, Gemini smoke call, and Docker image verification In progress because this environment lacks a valid Gemini key and usable Docker Engine. Brevo delivery and provider-hosted checkout/webhook delivery are explicitly listed as credential/network-dependent in their feature notes.
- Fixed stale agent payment instructions: the bot now directs customers to configured booking-page checkout without claiming payment success or asking for card credentials.
- Fixed agent PostgreSQL checkpointer pool shutdown. API lifespan and chat CLI now close the pool cleanly; CLI exits without the previous interpreter thread warning.
- Added credential-free tests for LLM configuration, bilingual confirmation classification, payment wording, tool delegation, and pool cleanup. Full backend suite: 33 passed. Tool CLI and chat CLI start/exit checks pass. Frontend lint, TypeScript, and production build had passed in the preceding verification audit.
- Files: `backend/app/agent/prompts.py`, `backend/app/agent/runner.py`, `backend/app/main.py`, `backend/scripts/chat_cli.py`, `backend/tests/test_agent_components.py`, `IMPLEMENTATION.md`.

### 2026-11-28 - Step 1: Vertex AI Gemini LLM factory
- Added the Vertex AI branch to `backend/app/agent/llm.py` using current `ChatGoogleGenerativeAI` Vertex support with explicit project, location, `vertexai=True`, and ADC (no API key passed). Preserved the AI Studio API-key branch. Omitted a temperature override on Vertex because the configured model reports fixed sampling defaults.
- Added `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION` settings. Updated `backend/.env.example` and local ignored `backend/.env` to `LLM_PROVIDER=vertex`, project `safarai-buildathon`, location `global`, and model `gemini-4-hydrogen`. Pinned the compatibility floor to `langchain-google-genai>=4.0.0`, where the consolidated integration supports Vertex.
- Updated `backend/scripts/smoke_llm.py` to print provider/model/project/location and identify ADC auth before checking text generation and tool calling. Added README instructions for ADC setup and removed Vertex AI from the Phase 2 list.
- Verification: `pytest tests/test_agent_components.py -q` passes (11 passed); `python -m compileall -q app scripts` passes. `langchain-google-genai` 4.5.3 accepts the configured Vertex fields. The live Gemini smoke could not run: Google Cloud CLI and local ADC credentials are absent in this environment.
- `docs/SPEC.md` is not present in this checkout, so its Section 9 could not be read; implementation follows the concrete settings and behavior specified in the request.
- Files: `backend/app/agent/llm.py`, `backend/app/config.py`, `backend/.env.example`, `backend/requirements.txt`, `backend/scripts/smoke_llm.py`, `backend/tests/test_agent_components.py`, `README.md`, `IMPLEMENTATION.md`. Local ignored `backend/.env` was updated and is not committed.


### 2026-11-28 - UI Step 1: ChatWidget activity and responsive chat
- Reworked chat messages into labeled customer/assistant bubbles with readable wrapping and compact assistant activity cards. Activity shows formatted tool names and short input summaries, omitting passenger name, phone, and email. Added animated loading dots, accessible status text, mobile full-viewport chat with safe-area padding, and removed the overlapping launcher while the dialog is open.
- Added `backend/scripts/extend_schedule.py`, an additive, repeat-safe local data seeder that preserves bookings and existing seat status. It adds missing directed city routes and fills the next 30 local dates with scheduled coach trips and 40 seats per trip. Updated README with the command.
- Seed result for 2026-11-28 through 2026-12-27: 24 directed routes added (76 total), 9,644 trips added (11,408 scheduled trips in range), 385,760 seats added (456,320 total seats), and existing 24 bookings preserved. A second run added zero duplicate routes, trips, or seats. Database check confirmed no scheduled trip lacks seats and each has exactly 40.
- Verification: `npm.cmd run lint`, `node_modules/.bin/tsc.cmd --noEmit`, and `npm.cmd run build` pass. Seeder syntax was exercised by two successful database runs.
- Files: `frontend/components/ChatWidget.tsx`, `backend/scripts/extend_schedule.py`, `README.md`, `IMPLEMENTATION.md`.

### 2026-11-28 - Chat voice input and spoken replies
- Added browser capability detection for Web Speech API recognition and synthesis; voice controls remain hidden when each capability is unavailable. Speech input offers Urdu (`ur-PK`, default) and English (`en-PK`), displays interim/final transcript text, and sends the recognized final text through the existing `/api/chat` client. Microphone permission and recognition errors are shown in the widget.
- Added per-assistant-message Listen/Stop speech playback using `speechSynthesis`, with Urdu script detection and English fallback. Closing the chat aborts recognition and stops playback. No backend files or API contracts changed.
- Verification: frontend `npm.cmd run lint`, `node_modules/.bin/tsc.cmd --noEmit`, and `npm.cmd run build` pass. Browser/device microphone and voice availability could not be exercised in this build environment.
- Files: `frontend/components/ChatWidget.tsx`, `IMPLEMENTATION.md`.

### 2026-11-28 - Voice input controls beside Send
- Moved the microphone control and Urdu/English selector beside Send. The input displays the live recognition text and the widget shows a Listening status. Recognition now stops after 1.3 seconds without new speech and automatically submits the recognized text; pressing the mic while listening also stops and submits.
- Continues to hide mic/language controls when neither `SpeechRecognition` nor `webkitSpeechRecognition` is supported. Backend/API remain unchanged.
- Verification: frontend lint, TypeScript check, and production build pass.
- Files: `frontend/components/ChatWidget.tsx`, `IMPLEMENTATION.md`.

### 2026-11-28 - Agent item 1: answer questions during booking confirmation
- An unclear confirmation reply now gets an answer through the existing read-only info tools, then the original booking summary is presented again for yes/no. Payment-related questions explicitly fetch `get_company_info('payment')`; the confirmation path only binds information tools and cannot create or alter a booking. The existing pending state and seat hold remain intact while the graph is interrupted again.
- Added a graph integration regression test with an in-memory checkpointer and test database. It verifies the payment policy tool is called, the payment answer and confirmation summary are both returned, seats stay held with no booking before consent, and a subsequent yes completes the booking.
- Verification: full backend suite `35 passed`; frontend lint, TypeScript check, and production build pass.
- Files: `backend/app/agent/graph.py`, `backend/tests/test_agent_components.py`, `IMPLEMENTATION.md`.

### 2026-11-28 - Agent payment answers and booking links
- Updated agent payment guidance to explain the two available choices: secure checkout from the booking page in test mode (no real charge), or payment at the terminal counter. The prompt explicitly prohibits asking for card details and requires payment questions to use the company payment policy. For “is my payment done?” the agent must look up the booking and report its actual payment status; only `paid` means payment is complete.
- `get_booking` now returns `payment_status` and `payment_provider` alongside booking details. Booking confirmation replies now include a clickable direct frontend booking page link. Updated the seeded payment policy and the existing local database policy text to match the checkout behavior.
- Added focused tests for payment wording/card safety, payment fields in the booking lookup tool, and the booking page link. Verification: focused agent suite `15 passed`; full backend suite `38 passed`; frontend lint, TypeScript check, and production build pass.
- Files: `backend/app/agent/prompts.py`, `backend/app/agent/tools.py`, `backend/scripts/seed.py`, `backend/tests/test_agent_components.py`, `frontend/components/ChatWidget.tsx`, `IMPLEMENTATION.md`.

### 2026-11-28 - Agent booking status and cancellation
- Added `get_booking_status` with booking/payment status and route/departure details. Added `cancel_booking`, which is confirmation-gated in the tool and intercepted by the graph to show the booking's refund policy and request yes/no confirmation. Only explicit yes invokes the existing atomic cancellation service; no leaves the booking unchanged. Successful cancellation releases seats through that service. The agent must not claim a refund was issued because refund payout is not performed by this cancellation flow.
- Updated agent rules to retrieve booking status and the company refund policy before beginning cancellation. Added tests for status output, the tool confirmation guard, policy display, yes/no confirmation behavior, and released seats.
- Verification: focused agent tests `19 passed`; cancellation seat-release test `1 passed`; full backend suite `43 passed`; frontend lint, TypeScript check, and production build pass.
- Files: `backend/app/agent/graph.py`, `backend/app/agent/prompts.py`, `backend/app/agent/tools.py`, `backend/tests/test_agent_components.py`, `backend/tests/test_booking.py`, `IMPLEMENTATION.md`.
