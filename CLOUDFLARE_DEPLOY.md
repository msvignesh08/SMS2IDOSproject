# SMS2IDOS — Cloudflare deployment

This deployment replaces the AWS Amplify/Lambda path with one Cloudflare Worker
front door and a Cloudflare Container running the existing FastAPI application.
The frontend and API share one origin, so the browser no longer needs a
separately configured Lambda URL.

## Architecture

- **Cloudflare Worker:** public entry point and request router.
- **Cloudflare Container (basic instance):** existing FastAPI application,
  Uvicorn, Excel processing and report generation.
- **Neon PostgreSQL:** application database, connected from the container over
  TLS using Psycopg 3.
- **Worker secrets:** database URL and first-boot seed passwords.

The existing FastAPI routers and frontend are retained. The container is
intentionally a Linux container rather than a Python Worker: SMS2's current
Excel import analysis uses background threads and can peak around 280 MB.
Python Workers do not provide functional `threading` and have a 128 MB
per-isolate memory ceiling. A container avoids breaking that workflow.

## Cost note

Cloudflare Containers are **not available on the Free plan**. This deployment
requires Workers Paid (currently starting at US$5/month), with container
compute usage billed against the included allowance and then metered. Check
Cloudflare's current pricing before enabling production deployment. Set a
spending limit before enabling paid usage.

## One-time Cloudflare setup

1. Connect this GitHub repository to **Workers Builds** in Cloudflare.
2. Set the build root to the repository root.
3. Use `npx wrangler deploy` as the deploy command.
4. Enable the Workers Paid plan; Containers require it.
5. Add these Worker secrets in **Workers & Pages → sms2idos → Settings →
   Variables and Secrets**:
   - `SMS2_DATABASE_URL`: Neon PostgreSQL connection string. Use the
     PostgreSQL URL with TLS enabled (`sslmode=require`). Never commit it.
   - `SMS2_ADMIN_PASSWORD`: strong first-boot password for Owner/Admin.
   - `SMS2_SEED_PASSWORD`: strong first-boot password for seeded demo users.
6. Trigger a deployment and wait for the first Container rollout to finish.

The app fails closed with HTTP 503 if any required secret is missing; it will
not silently create a SQLite database in the container.

## First deployment checks

- Open `/health`; confirm `status: ok` and `plant_tz: Asia/Kolkata`.
- Open the root page; confirm the login screen and static assets load.
- Sign in with the Owner account and the configured first-boot password.
- Test a small workbook upload and correction review before using a large plant
  workbook.
- Verify database connectivity and role seeding before creating real accounts.

## Important follow-up before production use

The current import staging directory and backup engine still use local
container files. Container-local files are not the durable system of record.
The next storage change must move staged workbooks, analysis caches, backups
and the credentials ledger to Cloudflare R2, then add restore/download tests.
Until that R2 persistence work is merged and tested, treat this PR as the
Cloudflare hosting foundation, not a production-ready backup solution.

## Rollback

Cloudflare deployment is isolated from `main` until this pull request is
reviewed and merged. AWS deployment files are removed only in this branch;
the existing `main` branch remains unchanged.
