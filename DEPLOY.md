# Deploying SMS-2 IDOS

## Why Vercel showed `404: NOT_FOUND`

Vercel, Netlify and GitHub Pages are built for **static sites and serverless
functions**. SMS-2 is neither. It is a long-running Python service that:

- keeps a **uvicorn server running continuously** (serverless functions wake
  per request and are then destroyed),
- **writes to a database on disk** (serverless filesystems are read-only and
  wiped between invocations),
- **serves the frontend from the backend** — `frontend/index.html` is returned
  by FastAPI, so there is nothing at the repository root for a static host to
  publish. That is the literal cause of the 404.

This is not a configuration problem. Those platforms cannot run this kind of
application. Use a host that runs a real web service instead.

---

## Recommended: Render (free)

1. Go to <https://render.com> and sign in **with GitHub**.
2. Click **New → Blueprint**.
3. Choose the `SMS2IDOSproject` repository. Render reads `render.yaml`
   from the repository root and fills everything in.
4. Click **Apply**. The first build takes 2–4 minutes.
5. You get a URL like `https://sms2-idos.onrender.com`.

Sign in with the Owner/Admin credentials configured in Render. Do not use the public demo credentials on an internet-facing deployment.

### Free-tier behaviour

- Render Free web services use 512 MB RAM, spin down after 15 minutes without
  inbound traffic, and can take about a minute to wake.
- Render Free has no persistent disk. Local uploaded files, caches and backup
  artifacts can disappear when the service restarts, redeploys or spins down.
- The workbook analysis has previously used around 280 MB at peak. Test with
  representative files; the 512 MB free instance may not handle the largest
  workbook reliably.
- Render provides 750 free instance-hours per workspace per month. A service
  kept awake all month can use nearly all of them.

### Persistent database — use Neon, not Render Postgres

The Render Blueprint is configured to ask for an external Neon connection
string. Use the existing Neon project if it is still active:

1. Open Neon → production branch → Connect.
2. Select the pooled connection string for neondb.
3. Paste it into the Render Blueprint's SMS2_DATABASE_URL prompt.
4. Set SMS2_ADMIN_PASSWORD and SMS2_SEED_PASSWORD to different strong values.

Do not create a Render Free Postgres database: Render's free database expires
after 30 days. The Neon PostgreSQL database is external to Render and is the
persistent store for application rows. The Render service is configured to
refuse startup if SMS2_DATABASE_URL is missing, rather than silently creating
an ephemeral SQLite database.

The app's local file-based upload staging, caches and backup artifacts are
still ephemeral on Render Free. Use this deployment only for a demo or
development until those files are moved to durable object storage and a
restore test is completed. PostgreSQL backups must also be configured
independently; see RECOVERY.md.

---
 
## Loading the plant's production history

The real history from the company's workbook ships with the repo as a compact
bundle (`backend/app/data/history.json.gz`, ~150 KB), so the server never needs
the spreadsheet.

**On Render's free tier there is no Shell**, so set an environment variable and
the service loads it itself on the next boot:

```
SMS2_SEED_HISTORY = 1
```

The log then shows `SMS-2: history backfill seeded 667 heats`. It runs once —
later restarts print `history already present — backfill skipped`.

**If you do have shell access** (a paid instance, or your own server), run it
explicitly instead — same result, with a preview available:

1. `cd backend`
2. `python tools/seed_history.py --dry-run`   ← optional preview
3. `python tools/seed_history.py`

It loads 667 heats with their consumption, refining, casting and delay records,
then advances the heat-number series past them so the next heat an operator
creates cannot collide with a historical one.

- Run it **after** the app has started once — the masters (materials, delay
  codes, users) must exist first. The seeder checks and refuses rather than
  writing records that point at nothing.
- **Safe to re-run.** Heat numbers already present are skipped, never
  duplicated, so an interrupted deploy just needs the command again.
- Preview first with `python tools/seed_history.py --dry-run`.

Imported heats are flagged as archived history: they carry no approval
signatures, and the app does not judge them against current entry rules —
it says so on screen rather than implying they passed.

**When the plant revises the workbook**, regenerate the bundle on a machine
that has the file, then commit and redeploy:

```
python tools/import_history.py "path/to/IDOS.xlsx" --export
```

---

## Alternatives

| Host | Notes |
|---|---|
| **Railway** | Same model as Render, similar free allowance. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, root directory `backend`. |
| **Fly.io** | Gives a real persistent volume, so SQLite survives. More setup (needs a Dockerfile). |
| **A plant server** | What SMS-2 was actually designed for — see the README. Zero internet dependency, data never leaves the site. |

---

## Security before any public deployment

The repository ships with **demo credentials** (`admin@123`, `steel@123`)
documented in the README and shown on the login page. They are fine for a
portfolio demo. Before this is used for anything real:

1. Change every password in **Admin → Users**.
2. Remove the demo-account hint from `frontend/index.html` (the
   `.login-demo` block).
3. Keep `credentials.txt` out of git — it is already in `.gitignore` and must
   stay there. It stores issued passwords in plain text.

---

## Reading the workbook straight from Microsoft 365

Admin → Masters carries an **Excel connection** panel. Configured, it pulls the
plant's live workbook from the company Microsoft account and loads it with the
same parser used for the file by hand — so the quirks that took a day to find
(multi-row headers, merged dates, transposed caster dates) are handled once.

IT registers an Azure AD application and grants **admin consent** for
`Files.Read.All` (or `Sites.Read.All` for a SharePoint library). Then set on the
server — never in the repository:

```
SMS2_GRAPH_TENANT         directory (tenant) ID
SMS2_GRAPH_CLIENT_ID      application (client) ID
SMS2_GRAPH_CLIENT_SECRET  client secret
SMS2_GRAPH_FILE           the sharing link, or a drive-item path
```

**Getting `SMS2_GRAPH_FILE`** — open the workbook in SharePoint or OneDrive,
press **Share → Copy link**, and paste the whole URL. That is all. Set the
link's audience to *People in your organisation* rather than *Anyone*: the app
signs in as itself and is authorised by the admin consent above, so an
anonymous link buys nothing and leaves the plant's production data reachable by
whoever holds the URL.

A drive-item path still works if you prefer one
(`drives/{drive-id}/root:/Plant/IDOS.xlsx:` — note the trailing colon).

The link only **addresses** the file. App-only tokens carry no user identity, so
"anyone with the link" does not apply to them and `Files.Read.All` consent is
required either way.

The panel shows which variables are set, the file it points at, and the last
sync result. **Check connection** fetches and parses without writing;
**Sync now** loads. Loading is idempotent — heat numbers already present are
skipped, never duplicated.

The secret is read only at call time. No endpoint returns it, it never reaches
the browser, and it is never written to the audit trail.

The server needs outbound access to `login.microsoftonline.com` and
`graph.microsoft.com`. That is fine on Render and commonly blocked on a plant
intranet — if it is, keep using the committed bundle instead.

---

## The AI Production Engineer's reasoning layer

Admin → the AI page reports which brain is answering. Two exist and they are a
floor and a ceiling, not alternatives:

- **Rules engine** (`engines/insights.py`) — deterministic, offline, always
  there. Window statistics, trend detection, alerting, keyword-matched
  answers. This is what a plant with no internet gets, and it never regresses.
- **Reasoning layer** (`engines/ai_brain.py`) — when a key is set, questions go
  to Claude with **read-only** tools over the plant's own database, so answers
  come from this plant's heats rather than from general steelmaking knowledge.

Set on the server, never in the repository:

```
ANTHROPIC_API_KEY   the key
SMS2_AI_MODEL       optional, default claude-opus-4-8
SMS2_AI_EFFORT      optional — low|medium|high|xhigh|max, default high
```

`pip install -r requirements.txt` brings the client in. **With no key the app
behaves exactly as before** — the deterministic engine answers, and the screen
says so rather than letting an operator assume they got reasoning.

**What leaves the plant when it is on.** The question, plus whatever the tools
return for it: heat numbers, process values, chemistry, delays. No
credentials, no passwords, no audit trail. Nothing is written back — every
tool is a `SELECT`, and there is no writing tool at all, which is how the
Constitution's read-only rule for the AI Production Engineer is enforced.

That is a real disclosure decision, not a footnote: on a plant intranet with
no outbound access the reasoning layer simply never engages. Leave the key
unset and SMS-2 remains fully offline.

**Cost.** Opus 4.8 is $5 / $25 per million tokens in/out. The persona and tool
definitions are prompt-cached, so repeat questions bill the cached prefix at
about a tenth of that. `claude-fable-5` is available via `SMS2_AI_MODEL` for
the hardest reasoning — it is roughly double the price and requires 30-day
data retention on the account, so it is not the default.

---

## Running it on a PC in the plant (recommended)

This is what SMS-2 was built for, and it removes the constraint that makes a
free hosted tier awkward: reading a full-year workbook peaks around 250 MB,
and a 512 MB instance has to serve the entire application inside that budget.
An ordinary office PC has 30× the headroom.

**Start it:** double-click `START-SMS2.bat` in the project root. Leave the
window open — closing it stops the server.

It prints two addresses:

```
On this PC        http://localhost:8000
On the network    http://<this-pc-ip>:8000
```

Everyone else in the plant uses the second one, in any browser. Nothing is
installed on their machines.

### One-time setup

**1. Open the port.** Windows blocks incoming connections by default, so other
machines cannot reach the server until you allow it. Run PowerShell **as
Administrator**, once:

```
New-NetFirewallRule -DisplayName "SMS-2 IDOS" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private
```

`-Profile Private` keeps it to networks Windows treats as private. If the
plant network is marked Public in Windows, add `,Public` — but do that only on
a network you control, never on a café or hotel connection.

**2. Give the PC a fixed address.** The launcher prints whatever address the
router handed out today; if that changes, everyone's bookmark breaks. Ask IT
for a DHCP reservation, or set a static IP on that machine.

**3. Change the passwords.** Until you do, the seeded demo passwords from
`app/seed.py` are the live ones. Either use Admin → Users, or uncomment
`SMS2_ADMIN_PASSWORD` and `SMS2_SEED_PASSWORD` in `START-SMS2.bat` before the
first start.

### Things worth knowing

- **The database is a file**: `backend/data/sms2_idos.db`. Back it up by
  copying it, or use Admin → Backup. Unlike the free hosted tier, it does not
  reset and does not expire.
- **The PC must stay on** for others to reach it. Sleep stops the server —
  check Settings → Power for a machine acting as the plant server.
- **`--workers 1` is deliberate.** The app holds state in the process; a second
  worker would answer some requests from a different copy of it.
- **This is a plant-network deployment, not an internet-facing one.** There is
  no TLS in front of it. Do not port-forward it to the internet — if it needs
  to be reachable from outside, put it behind a reverse proxy with a
  certificate and talk to IT first.
- **To make it start with Windows**, put a shortcut to `START-SMS2.bat` in
  `shell:startup` (Win+R → `shell:startup`).
