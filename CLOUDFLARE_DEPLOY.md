# SMS2IDOS — free-tier hosting (Render + Neon)

This setup keeps the existing FastAPI/Python backend and Excel-processing
workflow. Cloudflare Workers Free cannot run this Linux container or a normal
long-running FastAPI process, so Cloudflare is not the application server in
this design.

## Architecture

- **Render Free Web Service:** runs the existing FastAPI app and serves the
  frontend from the same origin.
- **Neon PostgreSQL Free:** stores application records. The Render service
  connects over TLS using Psycopg 3.
- **Cloudflare Free:** optional DNS/proxy only if you later attach a custom
  domain. It is not required to get the Render URL working.

## Free-tier limitations

- Render Free web services use 512 MB RAM, spin down after 15 minutes without
  inbound traffic, and can take about a minute to wake up.
- Render grants 750 free instance-hours per workspace per month. A service
  that is kept awake continuously can use nearly all of that allowance.
- Render Free has no persistent disk. Files written by the app (temporary
  workbook uploads, analysis caches, local backup artifacts and credentials
  ledger) can disappear on restart, redeploy or spin-down.
- The existing workbook analysis can use roughly 280 MB at peak. It may fit
  within 512 MB, but this must be tested with representative workbooks; a large
  import may exceed the free instance's memory.
- This is suitable for a demo or development deployment, **not production
  storage or plant operations**. Do not upload confidential or live plant
  records until file persistence, backups and recovery have been implemented
  and tested.

Render's current free-service limits are documented at
https://render.com/docs/free.

## 1. Keep Neon as the database

Use the existing Neon project (sms2-database) if it is still active.

1. Open the Neon project and select the production branch and neondb.
2. Open **Connect** and choose the pooled connection string.
3. Copy the PostgreSQL URL. Keep it private; do not commit it or paste it into
   GitHub.
4. Confirm it includes sslmode=require (or add it as a URL query parameter).

Do not create a Render Postgres database for this setup. Render's Free
Postgres expires after 30 days; Neon is the external database used here.

## 2. Deploy the Render service

1. Sign in to https://render.com using GitHub.
2. Choose **New → Blueprint**.
3. Select msvignesh08/SMS2IDOSproject.
4. Select the branch containing this free-hosting change after its PR is merged
   (or select free-hosting-render if deploying before merge).
5. Render reads render.yaml. Confirm the service is named sms2-idos and
   the plan is **Free**.
6. When Render asks for unsynced environment variables, enter:
   - SMS2_DATABASE_URL: the Neon pooled PostgreSQL URL.
   - SMS2_ADMIN_PASSWORD: a new strong password for the initial Owner/Admin.
   - SMS2_SEED_PASSWORD: a different strong password for seeded employee
     accounts.
7. Leave ANTHROPIC_API_KEY and SMS2_AI_MODEL blank unless the optional AI
   feature is intentionally being enabled.
8. Leave SMS2_SEED_HISTORY blank unless you explicitly want the bundled
   historical heats loaded into this database.
9. Apply the Blueprint and wait for the first deploy to finish.

Never use the public demo passwords on an internet-facing deployment. Set the
two password variables before the first successful boot.

## 3. Verify the deployment

Replace YOUR-SERVICE.onrender.com with the URL Render gives you:

- https://YOUR-SERVICE.onrender.com/health — should return JSON with
  status: ok and plant_tz: Asia/Kolkata.
- https://YOUR-SERVICE.onrender.com/ — should show the SMS2IDOS login page.
- Sign in with the Owner/Admin password you configured.
- Test a small workbook upload first. Only test larger workbooks after
  checking memory and service logs.

The frontend and API share one origin, so no separate frontend API URL or
CORS allow-list is required.

## 4. Cloudflare Free

No Worker or Container deployment is needed. You can leave the Cloudflare
Workers Builds project disabled; it will keep failing while it tries to deploy
the old Containers architecture on a Free account.

If you later want a custom domain, add it to Render and configure its DNS in
Cloudflare. Do not proxy or point DNS until Render has issued the service URL
and the service passes the health check.

## 5. Before production

The PostgreSQL database persists application rows, but the app still writes
some uploaded files, caches and backup artifacts to its local filesystem.
Render Free does not preserve those files. Move durable files to object
storage (for example Cloudflare R2) and implement verified backup/restore
before using real plant data. Also test the largest expected workbook on a
host with enough RAM; Render Free is limited to 512 MB.
