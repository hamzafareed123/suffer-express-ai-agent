# Google Cloud deployment

This runbook prepares Safar Express for Cloud Run in `us-central1`. It does not
deploy anything automatically; run the commands only when you are ready to
create billable Google Cloud resources. The commands below use PowerShell.

## Prerequisites

- Google Cloud CLI, Docker Desktop, and an authenticated Google Cloud account
- A Google Cloud project with billing enabled
- A project ID you control; replace the example value below

```powershell
gcloud auth login
$PROJECT_ID = "YOUR_GCP_PROJECT_ID"
$REGION = "us-central1"
$SQL_INSTANCE = "safarai-pg"
$SQL_DATABASE = "safarai"
$SQL_USER = "safarai_app"
$REPOSITORY = "safarai"
$RUNTIME_SA_NAME = "safarai-run"
$RUNTIME_SA = "$RUNTIME_SA_NAME@$PROJECT_ID.iam.gserviceaccount.com"
$FRONTEND_SA_NAME = "safarai-web"
$FRONTEND_SA = "$FRONTEND_SA_NAME@$PROJECT_ID.iam.gserviceaccount.com"
gcloud config set project $PROJECT_ID

gcloud services enable `
  run.googleapis.com `
  sqladmin.googleapis.com `
  artifactregistry.googleapis.com `
  secretmanager.googleapis.com `
  aiplatform.googleapis.com `
  --project=$PROJECT_ID
```

Vertex AI requires billing to be enabled on the project. If using the AI Studio
provider instead, store `GOOGLE_API_KEY` in Secret Manager and set
`LLM_PROVIDER=ai_studio`.

## Artifact Registry and runtime identity

Create a Docker repository and a dedicated runtime service account:

```powershell
gcloud artifacts repositories create $REPOSITORY `
  --repository-format=docker `
  --location=$REGION `
  --project=$PROJECT_ID

gcloud iam service-accounts create $RUNTIME_SA_NAME `
  --display-name="Safar Express Cloud Run" `
  --project=$PROJECT_ID

gcloud iam service-accounts create $FRONTEND_SA_NAME `
  --display-name="Safar Express frontend" `
  --project=$PROJECT_ID

gcloud projects add-iam-policy-binding $PROJECT_ID `
  --member="serviceAccount:$RUNTIME_SA" `
  --role="roles/cloudsql.client"

gcloud projects add-iam-policy-binding $PROJECT_ID `
  --member="serviceAccount:$RUNTIME_SA" `
  --role="roles/aiplatform.user"

gcloud auth configure-docker "$REGION-docker.pkg.dev"
```

The Vertex AI role is required when using `LLM_PROVIDER=vertex`; it can be
omitted for AI Studio.

## Cloud SQL PostgreSQL

`db-f1-micro` is Cloud SQL's smallest shared-core tier. It is suitable for a
small demo, not a production workload with availability or performance
requirements. Cloud SQL continues to incur charges even when both Cloud Run
services scale to zero.

```powershell
gcloud sql instances create $SQL_INSTANCE `
  --database-version=POSTGRES_16 `
  --tier=db-f1-micro `
  --edition=ENTERPRISE `
  --region=$REGION `
  --storage-type=SSD `
  --storage-size=10 `
  --availability-type=zonal `
  --project=$PROJECT_ID

gcloud sql databases create $SQL_DATABASE `
  --instance=$SQL_INSTANCE `
  --project=$PROJECT_ID
```

Create a strong database password. The following prompts without echoing the
password, creates the database user, and stores the socket DSN as a Secret
Manager version. The password is URL-encoded in the DSN.

```powershell
$DbPasswordSecure = Read-Host "Database password" -AsSecureString
$PasswordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($DbPasswordSecure)
try {
  $DbPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($PasswordPointer)
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($PasswordPointer)
}

gcloud sql users create $SQL_USER `
  --instance=$SQL_INSTANCE `
  --password="$DbPassword" `
  --project=$PROJECT_ID

$INSTANCE_CONNECTION_NAME = (gcloud sql instances describe $SQL_INSTANCE `
  --project=$PROJECT_ID `
  --format="value(connectionName)").Trim()
$EncodedDbPassword = [uri]::EscapeDataString($DbPassword)
$DatabaseUrl = "postgresql://${SQL_USER}:${EncodedDbPassword}@/${SQL_DATABASE}?host=/cloudsql/${INSTANCE_CONNECTION_NAME}"
$DatabaseUrlFile = Join-Path $env:TEMP "safarai-database-url.txt"
[IO.File]::WriteAllText($DatabaseUrlFile, $DatabaseUrl, [Text.Encoding]::ASCII)

gcloud secrets create DATABASE_URL `
  --replication-policy=automatic `
  --project=$PROJECT_ID
gcloud secrets versions add DATABASE_URL `
  --data-file="$DatabaseUrlFile" `
  --project=$PROJECT_ID
Remove-Item -LiteralPath $DatabaseUrlFile
Remove-Variable DbPassword, DbPasswordSecure, EncodedDbPassword, DatabaseUrl
```

The resulting `DATABASE_URL` has this form:

```text
postgresql://USER:URL_ENCODED_PASSWORD@/DATABASE?host=/cloudsql/PROJECT:us-central1:INSTANCE
```

The `host=/cloudsql/...` query parameter makes psycopg connect through the Cloud
SQL Unix socket. Do not use a public IP or put the database password in a
Cloud Run environment variable.

Grant the runtime identity access to the database secret:

```powershell
gcloud secrets add-iam-policy-binding DATABASE_URL `
  --member="serviceAccount:$RUNTIME_SA" `
  --role="roles/secretmanager.secretAccessor" `
  --project=$PROJECT_ID
```

## Build and push the backend image

Build from the repository root. Replace the image tag for each release.

```powershell
$BACKEND_IMAGE = "$REGION-docker.pkg.dev/$PROJECT_ID/$REPOSITORY/backend:1"
docker build -t $BACKEND_IMAGE .\backend
docker push $BACKEND_IMAGE
```

The backend image defaults to port `8080` and uses Cloud Run's injected `PORT`
value when present.

## Initialize schema and seed demo data

Run the bootstrap job against a **new, empty database**. It applies
`backend/db/schema.sql` followed by all SQL migrations. It refuses to run when
`public.cities` already exists. This job is not a production data migration.

```powershell
gcloud run jobs create safarai-db-init `
  --image=$BACKEND_IMAGE `
  --region=$REGION `
  --service-account=$RUNTIME_SA `
  --set-cloudsql-instances=$INSTANCE_CONNECTION_NAME `
  --set-secrets=DATABASE_URL=DATABASE_URL:1 `
  --set-env-vars=TIMEZONE=Asia/Karachi `
  --command=python `
  --args='^@^-m@scripts.bootstrap_db' `
  --task-timeout=900s `
  --max-retries=0 `
  --project=$PROJECT_ID

gcloud run jobs execute safarai-db-init `
  --region=$REGION `
  --wait `
  --project=$PROJECT_ID
```

The seed job inserts example routes and schedules. **`scripts.seed` truncates
existing application data, including bookings and payments. Run it only once
against the freshly initialized database, before accepting real bookings.**

```powershell
gcloud run jobs create safarai-db-seed `
  --image=$BACKEND_IMAGE `
  --region=$REGION `
  --service-account=$RUNTIME_SA `
  --set-cloudsql-instances=$INSTANCE_CONNECTION_NAME `
  --set-secrets=DATABASE_URL=DATABASE_URL:1 `
  --set-env-vars=TIMEZONE=Asia/Karachi `
  --command=python `
  --args='^@^-m@scripts.seed' `
  --task-timeout=900s `
  --max-retries=0 `
  --project=$PROJECT_ID

gcloud run jobs execute safarai-db-seed `
  --region=$REGION `
  --wait `
  --project=$PROJECT_ID
```

## Deploy the backend

Set company details and backend options before deploying. Start with a
placeholder frontend origin; replace it after the frontend is deployed.
`DATABASE_URL` is provided only through Secret Manager. Cloud Run supplies
`PORT` automatically.

```powershell
$BACKEND_ENV = "LLM_PROVIDER=vertex,GOOGLE_CLOUD_PROJECT=$PROJECT_ID,GOOGLE_CLOUD_LOCATION=global,GEMINI_MODEL=gemini-2.5-flash,SEAT_HOLD_MINUTES=5,MAX_SEATS_PER_BOOKING=4,RECEIPTS_DIR=/tmp/receipts,PUBLIC_BASE_URL=https://placeholder.invalid,FRONTEND_BASE_URL=https://placeholder.invalid,CORS_ORIGINS=https://placeholder.invalid,TIMEZONE=Asia/Karachi,COMPANY_NAME=Safar Express,COMPANY_PHONE=REPLACE_WITH_COMPANY_PHONE,COMPANY_WHATSAPP=REPLACE_WITH_E164_NUMBER,COMPANY_EMAIL=REPLACE_WITH_SUPPORT_EMAIL,PAYMENT_PROVIDER=safepay,SAFEPAY_ENV=sandbox,DEMO_PAYMENTS_ENABLED=false,ADMIN_SESSION_COOKIE_SECURE=true"

gcloud run deploy safarai-backend `
  --image=$BACKEND_IMAGE `
  --region=$REGION `
  --platform=managed `
  --allow-unauthenticated `
  --service-account=$RUNTIME_SA `
  --add-cloudsql-instances=$INSTANCE_CONNECTION_NAME `
  --port=8080 `
  --min=0 `
  --max=3 `
  --memory=1Gi `
  --cpu=1 `
  --timeout=300 `
  --set-secrets=DATABASE_URL=DATABASE_URL:1 `
  --set-env-vars="$BACKEND_ENV" `
  --project=$PROJECT_ID

$BACKEND_URL = (gcloud run services describe safarai-backend `
  --region=$REGION `
  --format="value(status.url)" `
  --project=$PROJECT_ID).Trim()
```

The backend is public because the browser client and payment/webhook callbacks
need to reach its API. Admin routes still use the application's session
authentication. Configure provider webhooks to the HTTPS backend URL and the
route required by that provider.
Online checkout remains unavailable until credentials for the selected payment
provider are added from Secret Manager.

## Build and deploy the frontend

`NEXT_PUBLIC_API_URL`, `API_PROXY_TARGET`, and `NEXT_PUBLIC_COMPANY_WHATSAPP`
are build-time arguments. The frontend calls `/api-proxy` on its own origin so
browser session cookies remain same-origin; Next.js rewrites those requests to
the backend. Set the WhatsApp number to digits with the country code and no `+`.

```powershell
$COMPANY_WHATSAPP_DIGITS = "REPLACE_WITH_COUNTRY_CODE_AND_NUMBER"
$FRONTEND_IMAGE = "$REGION-docker.pkg.dev/$PROJECT_ID/$REPOSITORY/frontend:1"

docker build `
  --build-arg "NEXT_PUBLIC_API_URL=/api-proxy" `
  --build-arg "API_PROXY_TARGET=$BACKEND_URL" `
  --build-arg "NEXT_PUBLIC_COMPANY_WHATSAPP=$COMPANY_WHATSAPP_DIGITS" `
  -t $FRONTEND_IMAGE `
  .\frontend
docker push $FRONTEND_IMAGE

gcloud run deploy safarai-frontend `
  --image=$FRONTEND_IMAGE `
  --region=$REGION `
  --platform=managed `
  --allow-unauthenticated `
  --service-account=$FRONTEND_SA `
  --port=8080 `
  --min=0 `
  --max=3 `
  --memory=512Mi `
  --cpu=1 `
  --project=$PROJECT_ID

$FRONTEND_URL = (gcloud run services describe safarai-frontend `
  --region=$REGION `
  --format="value(status.url)" `
  --project=$PROJECT_ID).Trim()
```

Update the backend URLs and CORS allowlist to the actual Cloud Run frontend
origin:

```powershell
gcloud run services update safarai-backend `
  --region=$REGION `
  --update-env-vars="PUBLIC_BASE_URL=$BACKEND_URL,FRONTEND_BASE_URL=$FRONTEND_URL,CORS_ORIGINS=$FRONTEND_URL" `
  --project=$PROJECT_ID
```

When deploying a frontend change, rebuild the image with
`NEXT_PUBLIC_API_URL=/api-proxy` and `API_PROXY_TARGET` set to the backend URL.
`NEXT_PUBLIC_*` values are not runtime secrets.

## Optional secrets and integrations

Create a secret in Secret Manager, add a version from a local file that is not
in the repository, grant the runtime service account access, then attach it to
the Cloud Run service. For Stripe test mode, create both required secrets:

```powershell
gcloud secrets create STRIPE_SECRET_KEY --replication-policy=automatic --project=$PROJECT_ID
gcloud secrets versions add STRIPE_SECRET_KEY --data-file="C:\secure\stripe-secret-key.txt" --project=$PROJECT_ID
gcloud secrets add-iam-policy-binding STRIPE_SECRET_KEY --member="serviceAccount:$RUNTIME_SA" --role="roles/secretmanager.secretAccessor" --project=$PROJECT_ID
gcloud secrets create STRIPE_WEBHOOK_SECRET --replication-policy=automatic --project=$PROJECT_ID
gcloud secrets versions add STRIPE_WEBHOOK_SECRET --data-file="C:\secure\stripe-webhook-secret.txt" --project=$PROJECT_ID
gcloud secrets add-iam-policy-binding STRIPE_WEBHOOK_SECRET --member="serviceAccount:$RUNTIME_SA" --role="roles/secretmanager.secretAccessor" --project=$PROJECT_ID
gcloud run services update safarai-backend --region=$REGION --update-secrets=STRIPE_SECRET_KEY=STRIPE_SECRET_KEY:1,STRIPE_WEBHOOK_SECRET=STRIPE_WEBHOOK_SECRET:1 --update-env-vars=PAYMENT_PROVIDER=stripe --project=$PROJECT_ID
```

Apply the same pattern to each secret you enable. For multiple values, pass
comma-separated `ENV_VAR=SECRET_NAME:VERSION` mappings to `--update-secrets`.
Use version numbers rather than `latest` for reproducible rollbacks.

To enable the admin UI, generate an `ADMIN_PASSWORD_HASH` with
`backend/scripts/hash_admin_password.py` (run `python -m scripts.hash_admin_password`
from `backend`) and place only the hash value in a local secret file. Generate
`ADMIN_SESSION_SECRET` locally with:

```powershell
$SessionSecret = python -c "import secrets; print(secrets.token_urlsafe(48))"
[IO.File]::WriteAllText("C:\secure\admin-session-secret.txt", $SessionSecret, [Text.Encoding]::ASCII)
Remove-Variable SessionSecret
```

Create and grant Secret Manager access to `ADMIN_PASSWORD_HASH` and
`ADMIN_SESSION_SECRET` using the pattern above, then attach them with
`--update-secrets=ADMIN_PASSWORD_HASH=ADMIN_PASSWORD_HASH:1,ADMIN_SESSION_SECRET=ADMIN_SESSION_SECRET:1`.

## Environment variables

### Backend Cloud Run service

The following inventory covers every setting in `backend/app/config.py`.
Configure only the integration-specific options you use; use Secret Manager
for every item marked **secret**.

| Variable(s) | Configure as |
|---|---|
| `DATABASE_URL` | **Required secret.** Cloud SQL Unix-socket DSN generated above. |
| `LLM_PROVIDER` | `vertex` or `ai_studio`. |
| `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`, `GEMINI_MODEL` | Vertex AI settings; project is `$PROJECT_ID`, location can be `global`. Choose a model available to the project. |
| `GOOGLE_API_KEY` | **Secret; AI Studio only.** Leave unset for Vertex AI. |
| `SEAT_HOLD_MINUTES`, `MAX_SEATS_PER_BOOKING` | Booking limits; defaults are `5` and `4`. |
| `RECEIPTS_DIR` | Set to `/tmp/receipts` on Cloud Run. See the storage limitation below. |
| `PUBLIC_BASE_URL`, `FRONTEND_BASE_URL`, `CORS_ORIGINS` | Set to the deployed backend URL and frontend origin as shown above. |
| `TIMEZONE` | Set to `Asia/Karachi`. |
| `COMPANY_NAME`, `COMPANY_PHONE`, `COMPANY_WHATSAPP`, `COMPANY_EMAIL` | Replace with the company's public contact details. |
| `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_APP_SECRET` | **Secrets;** required for the corresponding WhatsApp webhook/API features. |
| `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_GRAPH_API_VERSION` | WhatsApp Cloud API configuration; version defaults to `v21.0`. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, `SMTP_USE_STARTTLS`, `SMTP_AUTH_REQUIRED` | Email provider settings. |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | **Secrets** when SMTP authentication is enabled. |
| `INTERNAL_API_TOKEN` | **Secret;** only if using the internal API. |
| `SAFEPAY_ENV` | `sandbox` or `production`. |
| `SAFEPAY_MERCHANT_API_KEY`, `SAFEPAY_SECRET_KEY`, `SAFEPAY_WEBHOOK_SECRET` | **Secrets** when using Safepay. |
| `PAYMENT_PROVIDER`, `DEMO_PAYMENTS_ENABLED` | Select `safepay` or `stripe`; keep demo payments disabled in production. |
| `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` | **Secrets** when using Stripe. The current Stripe implementation accepts test-mode keys only. |
| `ADMIN_USERNAME`, `ADMIN_SESSION_TTL_MINUTES`, `ADMIN_SESSION_COOKIE_SECURE` | Set the desired admin username/TTL and set the secure-cookie flag to `true` behind HTTPS. |
| `ADMIN_PASSWORD_HASH`, `ADMIN_SESSION_SECRET` | **Secrets.** Store a generated password hash, never the plaintext password; session secret should be at least 32 characters. |
| `PORT` | Do not set manually; Cloud Run injects it and both images honor it. |
| `TEST_DATABASE_URL`, `TWILIO_AUTH_TOKEN` | Do not set in production. Tests use the test database setting; current WhatsApp integration uses Meta Cloud API, not Twilio. |

### Frontend Cloud Run service

| Variable | Configure as |
|---|---|
| `NEXT_PUBLIC_API_URL` | Set to `/api-proxy` so browser requests use the frontend origin and preserve the admin session cookie. |
| `API_PROXY_TARGET` | Required Docker build argument; set to the backend Cloud Run URL without a trailing slash. Next.js rewrites the same-origin proxy path to this target. |
| `NEXT_PUBLIC_COMPANY_WHATSAPP` | Docker build argument; use country code and digits only. |
| `PORT` | Cloud Run injects the runtime port. The standalone Next.js server honors it. |

### Storage and payment limitations

- Cloud Run's local filesystem is ephemeral. Receipt PDFs are regenerated from
  their booking records on `/receipts/{booking-code}.pdf` downloads, so existing
  links do not depend on files surviving an instance restart. Booking records
  and their receipt paths must remain in Cloud SQL.
- `db-f1-micro` is a small shared-core tier and Cloud SQL remains billable while
  Cloud Run scales to zero.
- Stripe checkout code currently supports test mode only; verify payment
  provider credentials, webhook delivery, and callbacks before accepting
  payments.
