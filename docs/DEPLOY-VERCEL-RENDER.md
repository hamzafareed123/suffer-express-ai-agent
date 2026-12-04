# Deploy Safar Express to Vercel and Render

This guide deploys the Next.js frontend to Vercel and the FastAPI backend plus
PostgreSQL to Render. It prepares the app for those platforms; it does not
deploy anything automatically.

## Before you start

- Push the repository to GitHub (or another Git provider supported by both
  platforms).
- Create a Vercel account and a Render account.
- Get a Gemini API key from Google AI Studio. Render does not automatically
  inherit the Google Cloud ADC credentials used by a local or Cloud Run setup.
- Decide which optional integrations you will enable (email, WhatsApp, Stripe,
  or Safepay). Add their credentials only in the hosting dashboard, never to
  Git.

### Repository structure

The frontend is tracked as a normal directory in this repository, so Vercel
can import the parent repository and use `frontend` as its Root Directory.

## 1. Create Render PostgreSQL

1. In the [Render Dashboard](https://dashboard.render.com/), choose **New →
   PostgreSQL**.
2. Set a database name such as `safarai`, and choose a region. Use the same
   region for the backend service.
3. Choose a plan and create the database.
4. From the database page, copy its **Internal Database URL**. Use that URL
   for the backend's `DATABASE_URL`; keep it private.

For a short hackathon demo, Render's free Postgres may be sufficient if it is
available to your account. Free databases expire after 30 days, and free web
services spin down after 15 minutes without traffic. A sleeping service can
take about a minute to wake up. See Render's [free instance limitations](https://render.com/docs/free).

## 2. Create the Render backend

1. In Render, choose **New → Web Service** and connect this repository.
2. Set **Root Directory** to `backend`.
3. Choose **Docker** as the runtime and use `Dockerfile` as the Dockerfile
   path. Leave the Docker command empty so the existing Dockerfile starts
   Uvicorn and honors Render's injected `PORT`.
4. Set the health check path to `/health`.
5. Choose the same region as the database and create the service.
6. In **Environment**, set the variables in the backend table below. Set
   `DATABASE_URL` to the Render Postgres **Internal Database URL**.
7. Deploy, then copy the backend's `https://....onrender.com` URL.

### Backend environment variables

Set these for the base booking and AI agent experience:

| Variable | Value |
|---|---|
| `DATABASE_URL` | Render Postgres **Internal Database URL** (secret) |
| `LLM_PROVIDER` | `ai_studio` |
| `GOOGLE_API_KEY` | Google AI Studio API key (secret) |
| `GEMINI_MODEL` | A model currently available to that API key |
| `SEAT_HOLD_MINUTES` | `5` |
| `MAX_SEATS_PER_BOOKING` | `4` |
| `RECEIPTS_DIR` | `/tmp/receipts` |
| `PUBLIC_BASE_URL` | Render backend URL, e.g. `https://safarai-api.onrender.com` |
| `FRONTEND_BASE_URL` | Vercel production URL; set after step 4 |
| `CORS_ORIGINS` | Exact Vercel production origin, e.g. `https://safarai.vercel.app`; update after step 4 |
| `TIMEZONE` | `Asia/Karachi` |
| `COMPANY_NAME` | `Safar Express` (or your public business name) |
| `COMPANY_PHONE` | Public support phone number |
| `COMPANY_WHATSAPP` | WhatsApp number in international format, e.g. `+923XXXXXXXXX` |
| `COMPANY_EMAIL` | Public support email |
| `ADMIN_USERNAME` | Your chosen admin username |
| `ADMIN_PASSWORD_HASH` | Password hash generated with `python -m scripts.hash_admin_password` (secret) |
| `ADMIN_SESSION_SECRET` | Random secret of at least 32 characters (secret) |
| `ADMIN_SESSION_COOKIE_SECURE` | `true` |
| `ADMIN_SESSION_TTL_MINUTES` | `480` |

Render provides `PORT` automatically; do not override it.

Optional integrations:

| Feature | Variables |
|---|---|
| WhatsApp Cloud API | `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET` (secrets); `WHATSAPP_GRAPH_API_VERSION` (e.g. `v21.0`) |
| SMTP email | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME` (secret), `SMTP_PASSWORD` (secret), `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, `SMTP_USE_STARTTLS=true`, `SMTP_AUTH_REQUIRED=true` |
| Stripe test checkout | `PAYMENT_PROVIDER=stripe`, `DEMO_PAYMENTS_ENABLED=false`, `STRIPE_SECRET_KEY` (secret), `STRIPE_WEBHOOK_SECRET` (secret). The current implementation accepts Stripe test-mode keys only. |
| Safepay | `PAYMENT_PROVIDER=safepay`, `SAFEPAY_ENV=sandbox`, `SAFEPAY_MERCHANT_API_KEY` (secret), `SAFEPAY_SECRET_KEY` (secret), `SAFEPAY_WEBHOOK_SECRET` (secret) |
| No payment provider for a demo | `PAYMENT_PROVIDER=safepay`, `SAFEPAY_ENV=sandbox`, `DEMO_PAYMENTS_ENABLED=true` to clearly labeled simulated payments only; no real charge is made. |

Do not set `TEST_DATABASE_URL`, `TWILIO_AUTH_TOKEN`, or Google Cloud Vertex
variables for this Render setup. Use AI Studio with `GOOGLE_API_KEY` rather
than assuming Cloud Run's ADC identity is available on Render.

## 3. Initialize and seed the database

Only run these commands against a new, empty database. The seed script
truncates existing application data, including bookings and payments.

If the Render plan provides a Shell for the backend service, open it and run:

```sh
python -m scripts.bootstrap_db
python -m scripts.seed
```

Both scripts are included in the backend image. If Shell is unavailable, run
the commands locally from PowerShell using the Postgres **External Database
URL** from Render. Ensure the external connection is allowed by your Render
database settings. In the example below, type the URL at the secure prompt;
it is not echoed or passed as a command-line argument:

```powershell
Set-Location .\backend
$DatabaseUrlSecure = Read-Host "Render External Database URL" -AsSecureString
$Pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($DatabaseUrlSecure)
try {
  $env:DATABASE_URL = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Pointer)
  python -m scripts.bootstrap_db
  if ($LASTEXITCODE -ne 0) { throw "Database initialization failed." }
  python -m scripts.seed
  if ($LASTEXITCODE -ne 0) { throw "Database seeding failed." }
} finally {
  Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Pointer)
  $DatabaseUrlSecure.Dispose()
}
Set-Location ..
```

Use the project's backend virtual environment if `python` does not have the
backend requirements installed. Do not run `scripts.seed` again after the
database contains bookings.

## 4. Deploy the frontend to Vercel

1. In Vercel, choose **Add New → Project** and import this repository.
2. Set **Root Directory** to `frontend`. Keep the detected Next.js framework
   and default build command (`npm run build`).
3. Add these environment variables for **Production**, and for Preview only
   if you also want working preview deployments:

   | Variable | Value |
   |---|---|
   | `NEXT_PUBLIC_API_URL` | `/api-proxy` |
   | `API_PROXY_TARGET` | Render backend URL without a trailing slash, e.g. `https://safarai-api.onrender.com` |
   | `NEXT_PUBLIC_COMPANY_WHATSAPP` | Optional public number, country code and digits only |

4. Deploy and copy the Vercel production URL.

The same-origin `/api-proxy` rewrite sends browser requests through the
frontend domain and preserves the admin session cookie. Do not point
`NEXT_PUBLIC_API_URL` directly at the Render hostname.

## 5. Finish backend URLs and verify

In the Render backend environment, set:

- `FRONTEND_BASE_URL` to the exact Vercel production origin (scheme and host,
  no path).
- `CORS_ORIGINS` to that same origin.

Save and redeploy the backend. Then verify:

1. Open `https://<render-backend>.onrender.com/health`; expect
   `{"status":"ok","database":"up"}`.
2. Open `https://<vercel-project>.vercel.app/`; the page should load.
3. Open `https://<vercel-project>.vercel.app/api-proxy/health`; expect the
   same healthy backend response.
4. Test trip search and chat. Test admin login in the browser to confirm its
   session cookie persists.

For Stripe webhooks, use
`https://<render-backend>.onrender.com/api/payments/stripe/webhook`. For
WhatsApp, use
`https://<render-backend>.onrender.com/api/whatsapp/webhook`; Meta must approve
and enable the WhatsApp account/number for sends. Set up provider webhook
secrets in Render before enabling those integrations.

## Hosting behavior to keep in mind

- Render free web services sleep when idle and may take about a minute to wake;
  that can make the first demo request slow.
- Render free Postgres expires after 30 days. Back up or upgrade before
  relying on it beyond a short demo.
- Receipt PDFs are regenerated from booking records, so the backend's
  ephemeral filesystem does not need to persist them.
- This guide uses a managed Render Postgres URL, not the Cloud SQL Unix socket.
