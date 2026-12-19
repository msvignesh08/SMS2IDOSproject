# SMS2IDOS — Free deployment (Cloudflare Pages + Render + Neon)

This keeps the existing Python/FastAPI application and uses free tiers:
- **Cloudflare Pages:** static frontend.
- **Render Free Web Service:** existing FastAPI backend.
- **Neon:** PostgreSQL database.

Neon is the database, not an application runtime. The FastAPI process still needs a Python host; do not try to run FastAPI inside Neon.

## 1. Deploy the backend on Render

1. Open Render and choose **New → Blueprint**.
2. Select `msvignesh08/SMS2IDOSproject`, branch `main`, and the repository's `render.yaml`.
3. When prompted, provide:
   - `SMS2_DATABASE_URL`: Neon pooled PostgreSQL URL; keep `sslmode=require`.
   - `SMS2_ADMIN_PASSWORD`: a new strong admin password.
   - `SMS2_SEED_PASSWORD`: a different strong password.
   - `SMS2_SEED_HISTORY`: `0` unless the imported history is intentionally required.
   - `ANTHROPIC_API_KEY`: leave blank if not using the optional AI provider.
4. Create the service. Wait for the first deploy to finish.
5. Test `https://YOUR-RENDER-SERVICE.onrender.com/health`. It must return JSON with `"status":"ok"`.

The blueprint names the service `sms2-idos`; Render normally assigns
`https://sms2-idos.onrender.com`. Use the exact URL shown by Render.

## 2. Deploy the frontend on Cloudflare Pages

1. In Cloudflare, open **Workers & Pages → Create → Pages → Connect to Git**.
2. Select this repository and branch `main`.
3. Set:
   - Framework preset: **None**
   - Build command: leave blank
   - Build output directory: `frontend`
   - Root directory: `/`
4. Create the Pages project and wait for its `*.pages.dev` URL.

The Pages Function in `functions/[[path]].js` forwards dynamic/API requests to
FastAPI, while static files are served by Pages. The browser therefore uses one
origin and does not need a separate CORS allow-list.

## 3. Connect Pages to Render

In the Cloudflare Pages project:
1. Open **Settings → Variables and Secrets**.
2. Add a Production variable:
   - Name: `SMS2_BACKEND_ORIGIN`
   - Value: the exact Render service origin, e.g. `https://sms2-idos.onrender.com`
3. Save and trigger **Retry deployment** (or create a new deployment).

## 4. Verify

1. Open the Pages `*.pages.dev` URL.
2. Open `/health` on that same Pages URL. It should return the FastAPI health JSON.
3. Sign in using the admin password configured in Render.
4. Verify a test heat, dashboard, Excel import, and report download before using real production data.

## Free-tier limitations

- Render Free sleeps after inactivity and may take around a minute to wake.
- Render Free has limited RAM and no persistent local disk. Database rows persist in Neon; local upload staging, caches, and backup files do not.
- Large Excel imports must be tested against the Render memory and request limits.
- This is a demo/development deployment, not a production plant-data deployment until durable object storage and recovery are implemented and tested.

Never commit database URLs, API tokens, or passwords to Git.
