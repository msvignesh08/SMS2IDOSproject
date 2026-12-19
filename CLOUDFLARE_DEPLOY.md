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

## Cost and free-tier reality

- **Neon Free:** US$0/month. Current allowance: 1 GB PostgreSQL storage per
  project, 100 CU-hours per month, and 5 GB monthly public network transfer.
  Compute scales to zero after 5 minutes idle. If compute or egress allowance
  is exhausted, the project is suspended until the allowance resets or the
  plan is upgraded. This is suitable for development, testing and a small
  demo—not a production availability or backup guarantee.
- **Cloudflare Worker:** the ordinary Worker can use the Free plan, but
  **Cloudflare Containers are Workers Paid only**. This repository's current
  container deployment therefore is not a fully free Cloudflare deployment.
  Workers Paid starts at US$5/month; Container CPU, memory, disk, Durable
  Objects and egress have usage-based billing and included allowances. Set a
  spending limit before enabling it.

Official pricing references:
- https://neon.com/docs/introduction/plans
- https://developers.cloudflare.com/containers/platform/pricing/
- https://developers.cloudflare.com/workers/platform/pricing/

## 1. Create the free Neon PostgreSQL database

1. Create a project at https://console.neon.tech/ and select the **Free** plan.
2. Choose a region close to the Cloudflare deployment/users (for India, compare
   the available Asia-Pacific regions and latency).
3. Create or use the default database and a dedicated application role.
4. In the Neon dashboard, open **Connect** and copy the PostgreSQL connection
   string. Use the pooled connection option if available; otherwise use the
   direct connection string. Keep the password URL-encoded if it contains
   reserved URL characters.
5. Append `?sslmode=require` if the copied URL does not already require TLS.
6. Store the URL only as the Cloudflare Worker secret
   `SMS2_DATABASE_URL`. Never commit it, put it in frontend configuration, or
   paste it into a PR.

The app's SQLAlchemy startup calls `Base.metadata.create_all()` and seeds
initial master data and users. A new empty Neon database therefore needs no
manual table creation for the first boot. This is not a schema migration
system: future model changes that require ALTER/backfill operations need an
explicit migration before rollout.

**Important:** Free Neon computes suspend after 5 minutes of inactivity. The
first database operation after idle can be slower while the compute resumes.
Keep an eye on the project's storage, compute and egress meters.

## 2. Configure Cloudflare

1. Connect this GitHub repository to **Workers Builds** in Cloudflare.
2. Set the build root to the repository root.
3. Use `npx wrangler deploy` as the deploy command.
4. Enable the Workers Paid plan; Containers require it.
5. Add these Worker secrets in **Workers & Pages → sms2idos → Settings →
   Variables and Secrets**:
   - `SMS2_DATABASE_URL`: the Neon PostgreSQL connection string described
     above.
   - `SMS2_ADMIN_PASSWORD`: strong first-boot password for Owner/Admin.
   - `SMS2_SEED_PASSWORD`: a different strong first-boot password for seeded
     employee accounts.
6. Trigger a deployment and wait for the first Container rollout to finish.

The app fails closed with HTTP 503 if any required secret is missing; it will
not silently create a SQLite database in the container.

**Connection note:** this design connects from the Linux Container directly
to Neon using Psycopg 3. Cloudflare Hyperdrive is not wired into this path:
Hyperdrive is a Worker binding, and the database client currently runs inside
the Container. Do not create a Hyperdrive binding expecting the container to
inherit it.

## 3. First deployment checks

- Open `/health`; confirm `status: ok` and `plant_tz: Asia/Kolkata`.
- Open the root page; confirm the login screen and static assets load.
- Sign in with the Owner account and the configured first-boot password.
- Test a small workbook upload and correction review before using a large plant
  workbook.
- Verify database connectivity and role seeding before creating real accounts.
- Restart/redeploy the container and confirm users, heats and audit history
  remain present in Neon.

## 4. Important follow-up before production use

The current import staging directory, analysis cache, backup engine and
credentials ledger still use local container files. Container-local files are
not the durable system of record. Move staged workbooks, analysis caches,
backups and the credentials ledger to Cloudflare R2, then add restore/download
and restart tests. Until that persistence work is merged and tested, treat
this as a Cloudflare hosting foundation for development/demo data, not a
production-ready deployment for real plant records.

Also configure and test PostgreSQL backups independently of the container.
Neon's free plan is not a substitute for a tested off-site recovery process.

## 5. Rollback

Cloudflare deployment is isolated from `main` until this pull request is
reviewed and merged. AWS deployment files are removed only in this branch;
the existing `main` branch remains unchanged.
