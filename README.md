# Safar Express

Safar Express is a bus booking demo built to make it easier for people in Pakistan to find a trip and choose a seat. The website includes an AI assistant that can answer questions and guide passengers through booking.

> Demo data only. Company name, terminals, prices and policies are fictional placeholders.  
> Replace `COMPANY_NAME` in `.env` and reseed before any real use.

## Quick start

```bash
# 1. Database
docker compose up -d

# 2. Backend
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Configure Vertex AI ADC and admin access (see Vertex AI Gemini and Admin access below)
python -m scripts.seed
# Extend an existing seed without removing bookings; adds routes and 30 days of trips/seats:
python -m scripts.extend_schedule
uvicorn app.main:app --reload --port 8000

# 3. Frontend (new terminal)
cd frontend
copy .env.local.example .env.local
npm install
npm run dev
```

- Website: http://localhost:3000  
- API docs: http://localhost:8000/docs  
- Health: http://localhost:8000/health  

The local Postgres container is published on host port `5433` so it can coexist with a Windows PostgreSQL installation on `5432`.

## Tests

```bash
cd backend
pytest -q
```

## Feature tracking

See [IMPLEMENTATION.md](./IMPLEMENTATION.md) for every feature added to the system.

## Live demo and deployment

The website is live at [safar-express on Vercel](https://frontend-nine-ochre-86.vercel.app/). It currently uses sample trip and seat data, so it is a demo rather than a live bus operator service.

The frontend is hosted on Vercel, and the backend and database run on Render. For setup details, see the [Vercel and Render deployment guide](./docs/DEPLOY-VERCEL-RENDER.md). The [Google Cloud deployment guide](./docs/DEPLOY.md) is also available.

## Admin access

The admin dashboard is separate from customer pages at `/admin/login`. It stays disabled until you configure credentials in `backend/.env`:

```powershell
# From backend, create a password hash (the password itself is not printed)
python -m scripts.hash_admin_password
# Generate a session signing secret
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated hash to `ADMIN_PASSWORD_HASH`, choose `ADMIN_USERNAME`, and set the generated secret as `ADMIN_SESSION_SECRET`. Use `ADMIN_SESSION_COOKIE_SECURE=true` behind HTTPS in production. Never commit `.env` or these values.

## Vertex AI Gemini

The default configuration uses Vertex AI with project `safarai-buildathon`, the `global` location, and model `gemini-4-hydrogen`. Local runs authenticate through Application Default Credentials (ADC); no Gemini API key is used for this provider. Install and initialize the Google Cloud CLI, then run `gcloud auth application-default login`. Ensure the Vertex AI API and billing are enabled for the project and the signed-in identity can use Vertex AI. Run `python -m scripts.smoke_llm` from `backend` to test text generation and tool calling. To use AI Studio instead, set `LLM_PROVIDER=ai_studio` and provide `GOOGLE_API_KEY`.

## Booking confirmation email

Customer web bookings require a passenger email and enqueue a confirmation message in the same database transaction as the booking. Brevo is the configured SMTP relay (`smtp-relay.brevo.com`, port `587`, STARTTLS). In Brevo, retrieve the SMTP login and generate an SMTP key under Settings → SMTP & API; use the exact SMTP login shown there as `SMTP_USERNAME` and the SMTP key as `SMTP_PASSWORD` (do not use a Brevo API key). Verify the sender/domain, then set that sender address as `SMTP_FROM_EMAIL`. The app sends immediately when SMTP is configured and retries failed deliveries from the outbox with exponential backoff. Run a scheduler against `POST /internal/email-outbox/dispatch` with `Authorization: Bearer $INTERNAL_API_TOKEN` to retry pending messages after deploys or mail-provider outages. Set `INTERNAL_API_TOKEN` to a long random secret; internal maintenance routes reject unauthenticated requests.

After adding the email feature to an existing database, run `cd backend` then `python -m scripts.migrate`. New databases get the same schema from `db/schema.sql`.

## Safepay checkout (sandbox)

Safepay hosted checkout is disabled until all three settings are present in `backend/.env`: `SAFEPAY_MERCHANT_API_KEY`, `SAFEPAY_SECRET_KEY`, and `SAFEPAY_WEBHOOK_SECRET`. Start with `SAFEPAY_ENV=sandbox`; obtain the API key and secret from your Safepay sandbox developer dashboard and configure a webhook endpoint to `https://<your-public-host>/api/payments/safepay/webhook`, copying that endpoint's shared HMAC secret into `SAFEPAY_WEBHOOK_SECRET`. Never trust the browser redirect as payment proof: bookings become paid only after a signed, amount-matched `payment.succeeded` webhook. For local sandbox testing, Safepay must be able to reach a public HTTPS tunnel to your backend. Run `python -m scripts.migrate` after pulling this payment migration.

## Demo payment (no real charge)

For a hackathon demonstration without a payment provider, set `DEMO_PAYMENTS_ENABLED=true` in `backend/.env` and keep `SAFEPAY_ENV=sandbox`. Restart the backend. The booking page will offer “Simulate demo payment (no charge)” and clearly label the result. This mode is blocked when `SAFEPAY_ENV=production`, and demo payments are excluded from provider-confirmed revenue. Do not enable it for a production deployment.

## Stripe test checkout

To use Stripe's hosted test checkout, set `PAYMENT_PROVIDER=stripe`, `DEMO_PAYMENTS_ENABLED=false`, and add a Stripe test secret key (`sk_test_...`) plus the webhook signing secret to `backend/.env`. Configure a Stripe webhook endpoint at `https://<your-public-host>/api/payments/stripe/webhook` for `checkout.session.completed`. The server accepts test-mode events only and marks bookings paid only after a signed event matches the Stripe session, booking reference, amount, and PKR currency. Restart the backend after changing `.env`. Use Stripe's documented test card numbers in Stripe Checkout; test transactions do not move real money.

## Deployment work still required

- Apply for and configure a Safepay merchant account before accepting payments; sandbox and live credentials are separate.
- Set a strong admin password hash and session secret; enable secure cookies behind HTTPS.
- Replace fictional company profile, terminals, prices, support details, and policies.

## Phase 2 (not built yet)

- Cloud Storage receipt backend behind `Storage` interface
- Cloud SQL via `DATABASE_URL` only
- Cloud Run (`PORT` already honoured in Dockerfile)
- Twilio WhatsApp webhook → same `session_id` + `run_turn`
