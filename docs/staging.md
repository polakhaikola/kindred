# Staging on Render

Staging runs the API from `main` in Render's Singapore region, with managed Postgres 16
(pgvector), Render Key Value for rate limits, and HTTPS on a `*.onrender.com` address.
Everything is described in [`render.yaml`](../render.yaml).

**Fake data only** (CLAUDE.md rule 8). Staging may hold your own account and made-up test
accounts. Never real students' data, never a copy of production, and never its secrets
anywhere else.

## What runs

| Piece | Render name | Plan | Notes |
|---|---|---|---|
| API (Docker, `backend/Dockerfile`) | `kindred-api-staging` | free | sleeps after 15 idle minutes; the first request then takes about a minute |
| Postgres 16 | `kindred-staging-db` | free | **deleted after 30 days** (see below); 1 GB, no backups; private network only |
| Key Value (Redis) | `kindred-staging-redis` | free | private network only; `noeviction`, so a full store fails closed |

Each start runs `alembic upgrade head`, then `python -m app.seed` (the AIUB domain), then
uvicorn (`backend/start.sh`). Render deploys `main` only after CI passes.

## First deploy (about 15 minutes)

1. Sign up at <https://render.com> and connect GitHub, giving Render access to the
   `kindred` repository only.
2. In the dashboard: **New → Blueprint**, pick the repository and branch `main`. Render
   reads `render.yaml` and lists the three resources. **Check the price shown** before
   applying: all three are free, so it should be $0.
3. Click **Apply**. Render creates the database and Key Value, generates `AUTH_HMAC_KEY`
   and `JWT_SECRET` (you never see or copy them), builds the image and starts it.
4. When the deploy shows **Live**, copy the service URL (for example
   `https://kindred-api-staging.onrender.com`) and tell Claude, who will run the smoke
   checks below.
5. Open `<URL>/health` on your phone, on mobile data and on Wi-Fi. It should show
   `{"status":"ok"}`, with a padlock in the browser. That is the tracker's "done when".
6. Put a reminder in your calendar for 25 days after the database's creation date (shown
   on its **Info** page), to recreate it before it expires (below).

If the first build fails on `CREATE EXTENSION vector`, run `CREATE EXTENSION vector;` once
with the PSQL command from the database's **Info** page, then redeploy.

## When the free database expires

Render's free Postgres is for trying things out, not for keeping data:

- **Day 30** after creation it **expires**: the API can no longer reach it, so `/health`
  and every request that uses the database fail. Render emails before this happens.
- **Day 44** (after a 14-day grace period) Render **deletes it with all its data**, unless
  it is upgraded to a paid plan. Free databases have no backups.
- Only **one** free database can be active per Render workspace, so the old one must be
  deleted before a new free one can be created.

Staging holds fake data only, so losing it is fine: recreate it and the app rebuilds the
schema and seed on its next start. Do this before day 30, or as soon as it has expired:

1. In the dashboard, open `kindred-staging-db` → **Settings** → **Delete Database**.
   (Upgrading instead keeps the data, but then it is paid.)
2. Open the Blueprint (**Blueprints** → the Kindred one) and click **Manual Sync**. The
   database is still in `render.yaml`, so Render should offer to create it again; check
   the price shows $0 and apply. The service's `DATABASE_URL` comes from `fromDatabase`, so
   it points at the new database without being copied.
3. If the sync does not offer the database, create it by hand: **New → Postgres**, name
   `kindred-staging-db`, region Singapore, PostgreSQL 16, plan **Free**. Then on
   `kindred-api-staging` → **Environment**, set `DATABASE_URL` to the new database's
   **Internal Database URL** and save. Sync the Blueprint afterwards so it links the
   database again.
4. Redeploy `kindred-api-staging` (**Manual Deploy → Deploy latest commit**) if it did not
   redeploy by itself. `start.sh` runs the migrations and the seed on the empty database.
   If it fails on `CREATE EXTENSION vector`, use the fix above.
5. Open `<URL>/health`, ask Claude to run the smoke checks, and set the calendar reminder
   for the new database's creation date + 25 days.

Test accounts, sessions and anything else in the old database are gone; sign in again.
Rate-limit counters live in Key Value and are not affected.

## Smoke checks (Claude runs these with the URL)

```bash
URL=https://kindred-api-staging.onrender.com
curl -si $URL/health | head -20                # 200 {"status":"ok"}, HSTS, no-store
curl -s -o /dev/null -w '%{http_code}\n' http://${URL#https://}/health  # redirects to HTTPS
curl -s $URL/me                                # 401 not_authenticated
curl -s -X POST $URL/auth/request-code -H 'content-type: application/json' \
  -d '{"email": "someone@gmail.com"}'          # 422 not_university_email (DB and Redis work)
curl -s -X POST $URL/auth/request-code -H 'content-type: application/json' \
  -d '{"email": "<your AIUB address>"}'        # 202 sent (503 if email is not set up)
```

The last one sends a real email, so use your own address. A 503 `try_again_later` means
the database and Redis work but Brevo refused or is not configured (see "Email" below);
the endpoint refuses rather than dropping a code it cannot send.

## Demo sign-in (no email provider)

Brevo's signup needs SMS verification, which failed for us, so staging can run without
email: with **demo mode** on, every `@student.aiub.edu` address signs in with one fixed
code and nothing is emailed.

1. Render → `kindred-api-staging` → **Environment** → add:
   - `DEMO_MODE` = `true`
   - `DEMO_CODE` = 6 digits you choose (not `123456`, `111111` or similar; the API
     refuses to start with an easy one). Keep it to yourself.
2. Save; Render redeploys in a few minutes.
3. In the app, enter any `@student.aiub.edu` address, then the demo code.

With demo mode on, every start also adds 30 made-up students
(`demo.rumana@student.aiub.edu`, `demo.tanvir@...`; the full list is in
`backend/app/seed_demo.py`) with profiles, tags and Big Five scores, so matches have
people in them. Sign in as one of them to show matching at its best. Edits to them are
reset at the next start.

Logs show `demo_code_requested` and `demo_login` (with the user id only), never the code
or the address (CLAUDE.md rule 5). Other university domains still need real email.

Anyone who knows the code can sign in as any `@student.aiub.edu` address, so this is for
fake data only (rule 8), and `DEMO_MODE` goes back to `false` after the demo. It cannot be
turned on in production: with `APP_ENV=production` the API refuses to start, and the
sign-in routes check again.

## Email (day 12): Brevo

Render's free web services block outbound SMTP ports (25, 465, 587), so staging sends the
sign-in codes through **Brevo's HTTPS API** (`EMAIL_PROVIDER=brevo`). Brevo's free plan
sends a few hundred emails a day (check the current limit on your Brevo plan page) and
needs no domain: you verify one sender address.

1. Sign up at <https://www.brevo.com> (free plan).
2. **Senders** (<https://account.brevo.com/senders>): add the address codes come from, for
   example your own Gmail, and click the link Brevo emails to it.
3. **SMTP & API → API keys** (<https://app.brevo.com/settings/keys/api>): create an API key
   named `kindred-staging`. Use an **API key**, not an SMTP key. Copy it once.
4. Render → `kindred-api-staging` → **Environment**: set
   - `BREVO_API_KEY` = the key (keep it secret: never in chat, the repo or a screenshot)
   - `EMAIL_FROM` = `Kindred <the verified address>`

   `EMAIL_PROVIDER=brevo` comes from `render.yaml`. Save; Render redeploys.
5. Request a code for your AIUB address in the app. If it does not arrive within a minute,
   check the junk folder: a Gmail sender sent through Brevo is often filtered. A domain of
   our own (SPF and DKIM) fixes that before the pilot.

If the API answers 503, Render's **Logs** show `otp_email_failed` with the error type only
(never the address); a 401 from Brevo there means the key is wrong.

## Check the client IP (day 12, once sign-in works)

`FORWARDED_HOPS=1` assumes Render's proxy appends the caller's address as the last
`X-Forwarded-For` entry. Render's docs do not say this, so confirm it: after signing in
from the phone, the newest `sessions.ip_prefix` row should match the phone's network, not
a Render address. If it shows a Render or private address, change `FORWARDED_HOPS` and
note it in `docs/decisions.md`.

## Settings

| Variable | Staging value | Why |
|---|---|---|
| `APP_ENV` | `staging` | JSON logs, HSTS; docs stay on (fake data) |
| `DATABASE_URL` | from the database | rewritten to the psycopg driver by the app |
| `DATABASE_SSLMODE` | `require` | TLS to Postgres (self-signed inside Render: encrypted, not verified) |
| `REDIS_URL` | from Key Value | plain `redis://` on the private network |
| `FORWARDED_HOPS` | `1` | client IP from Render's proxy header |
| `AUTH_HMAC_KEY`, `JWT_SECRET` | generated by Render | staging only; never reuse elsewhere |
| `REVIEWER_LOGIN_ENABLED` | `false` | turn on only while an app-store review runs |
| `DEMO_MODE` | set in the dashboard | `true` only for demos; never possible in production |
| `DEMO_CODE` | set in the dashboard | secret; the fixed 6-digit demo code |
| `EMAIL_PROVIDER` | `brevo` | HTTPS email API; SMTP ports are blocked on free services |
| `BREVO_API_KEY` | set in the dashboard | secret; Brevo API key, staging only |
| `EMAIL_FROM` | set in the dashboard | `Kindred <verified sender>` |

To change one: the service's **Environment** tab, then save (Render redeploys). Change
`render.yaml` in a pull request too, so the file stays the source of truth.

## Test the image locally

The Docker socket needs root on this machine, so in your own terminal:

```bash
cd backend
sudo docker build -t kindred-api .
sudo docker run --rm --network host \
  -e APP_ENV=staging -e PORT=8090 \
  -e DATABASE_URL=postgresql://kindred:<your local password>@localhost:5432/kindred \
  -e REDIS_URL=redis://localhost:6379/0 \
  -e AUTH_HMAC_KEY=local-image-test-key-0123456789abcdef \
  -e JWT_SECRET=local-image-test-jwt-0123456789abcdef \
  kindred-api
# in another terminal: curl -si localhost:8090/health
```
