# Runbook

How to deploy Parley, check it, roll it back, rotate its secrets and find out what is wrong. Everything runs on free tiers: Vercel Hobby (web), Render free (API), Neon free (Postgres), GitHub Actions (CI and the outbox cron).

## First deployment

Do these in order. Each secret is generated or copied once and entered in one dashboard; none goes into the repository.

1. **Database (Neon).** Create a project in a region near Singapore. Copy the pooled connection string. Parley converts `postgres://` to the async driver itself.
2. **HubSpot (optional).** In HubSpot, create a service key (Development, Keys, Service keys, Create service key). Service keys replaced private apps, which new accounts can no longer create; Parley sends either one the same way, as a Bearer token. Add these scopes, create the key, then Show and Copy it:
   - `crm.objects.contacts.read`, `crm.objects.contacts.write`
   - `crm.objects.deals.read`, `crm.objects.deals.write`
   - a notes scope too, if the scope search offers one for notes

   Notes are written through the v3 notes API, which HubSpot documents under the contacts write scope. If the first note write fails with a 403 about scopes, the owner view's outbox table shows it in "Last error"; add the scope to the key (Edit) in HubSpot. Without a key Parley uses its in-memory demo CRM.
3. **Alerts (optional).** Create a Slack or Discord incoming webhook for the sales channel. Without one, alerts go to the log.
4. **Models (optional).** Create a Groq API key and a Gemini API key. Without them the rule-based reader and the written templates answer. The defaults are `openai/gpt-oss-120b` (reading), `openai/gpt-oss-20b` (replies) and `gemini-3.5-flash-lite` (fallback); `GROQ_EXTRACT_MODEL`, `GROQ_REPLY_MODEL` and `GEMINI_MODEL` change them without a code change when a provider retires one.
5. **API (Render).** Render asks for a payment method before it deploys a Blueprint, even one on the free plan, so create the service by hand: New, Web Service, pick the repository, then
   - Name `parley-api`, Language Docker, Branch `main`, Region Singapore
   - Root Directory `api`, Dockerfile Path `./Dockerfile`, Docker Build Context Directory `.`
   - Instance Type Free
   - Environment variables:
     - `ENVIRONMENT`: `production`
     - `DATABASE_URL`: the Neon string
     - `WEB_ORIGINS` and `PUBLIC_WEB_URL`: the Vercel URL, for example `https://parley.vercel.app`
     - `CONVERSATION_SECRET`: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
     - `ADMIN_TOKEN`: a second value made the same way
     - `TRUSTED_PROXY_HOPS`: `0` for now (step 9 sets it)
     - the optional keys from steps 2 to 4 and `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`; leave out any you do not use
   - Advanced: Health Check Path `/readyz`, Auto-Deploy On Commit

   With a payment method on file, New, Blueprint does the same from `render.yaml` and generates `CONVERSATION_SECRET` itself. The container runs the migrations, then starts.
6. **Web (Vercel).** New project from the repository, root directory `web`, framework Next.js. Environment variables for Production (and Preview, with a preview API if you have one):
   - `NEXT_PUBLIC_API_URL`, `PARLEY_API_URL`: the Render URL
   - `NEXT_PUBLIC_SITE_URL`: the Vercel URL
   - `ADMIN_TOKEN`: the same value as on Render
   - `ADMIN_USER`, `ADMIN_PASSWORD`: the owner view login (password at least 12 characters)

   Preview deployments are not indexed: `robots.txt` disallows everything unless `VERCEL_ENV` is `production`.
7. **Outbox cron (GitHub).** Repository settings, Secrets and variables, Actions: add `PARLEY_API_URL` (the Render URL) and `PARLEY_ADMIN_TOKEN` (the same admin token). The "Drain the CRM outbox" workflow then runs every 15 minutes. Scheduled workflows pause after 60 days without repository activity; re-enable it from the Actions tab.
8. **Telegram (optional).** Create a bot with BotFather. Set `TELEGRAM_BOT_TOKEN` and a random `TELEGRAM_WEBHOOK_SECRET` on Render, redeploy, then from `api/`:
   ```
   uv run python -m app.cli set-telegram-webhook https://<render-url>
   ```
9. **Rate-limit address.** From your own machine:
   ```
   curl -H "Authorization: Bearer $ADMIN_TOKEN" https://<render-url>/admin/client-ip
   ```
   Find your own public address in `forwarded_for`, count its position from the right (the last entry is 1), and set `TRUSTED_PROXY_HOPS` to that number on Render. Call it again: `resolved` must now be your address. Until this is set, all visitors share one rate-limit bucket.

## Smoke test after every deploy

1. `curl https://<render-url>/readyz` answers `{"status":"ready"}` (the first call after idle can take a minute).
2. `curl https://<render-url>/healthz` shows the expected `llm` (`groq+gemini` with both keys, `groq` or `gemini` with one, `rules` with none) and `crm` (`hubspot` or `demo`).
3. Open the site and run the demo script from the README. The record fills in, the score is Hot and the "Written to CRM" stamp lands.
4. With HubSpot configured: the contact, the deal in the hot stage and the transcript note are in HubSpot, and the alert arrived in Slack or Discord.
5. Open `/admin`: the conversation is counted and its writes show Written and Sent.
6. Check the response headers of the site: `content-security-policy` with a nonce, `strict-transport-security`, `x-frame-options: DENY`, `x-content-type-options: nosniff`.
7. Watch the Render logs for a few minutes for `"level": "error"`.

## Roll back

- **Web.** In Vercel, Deployments, pick the previous production deployment, Promote to Production. Instant.
- **API.** In Render, Events, pick the previous deploy, Rollback. Migrations are additive, so the older code runs against the newer schema; leave the migration in place.
- **A bad migration.** Fix forward with a new migration. Downgrading in production loses data in the dropped columns; only do it on a copy.

## Rotate a secret

| Secret | Where it lives | Steps | Effect |
|---|---|---|---|
| `ADMIN_TOKEN` | Render, Vercel, GitHub Actions | Generate a new one, set it in all three, redeploy API and web | Old token stops working at once |
| `ADMIN_PASSWORD` | Vercel | Change it, redeploy | Owner signs in again |
| `CONVERSATION_SECRET` | Render | Change it, redeploy | Open conversations can no longer be resumed; visitors start over |
| `HUBSPOT_TOKEN` | Render | Rotate in HubSpot (Development, Keys, Service keys, the key, Rotate, "Rotate and expire later"), set the new one, redeploy | Queued writes continue with the new key; the old one expires after 7 days |
| `ALERT_WEBHOOK_URL` | Render | Create a new webhook, delete the old one in Slack or Discord, set and redeploy | |
| `TELEGRAM_BOT_TOKEN` | Render | `/revoke` in BotFather, set the new one, redeploy, run `set-telegram-webhook` again | |
| `GROQ_API_KEY`, `GEMINI_API_KEY` | Render | Create a new key, set it, redeploy, delete the old key | |
| Neon password | Render | Reset in Neon, update `DATABASE_URL`, redeploy | |

If a secret may have leaked, rotate it first and investigate second.

## Back up and restore

Neon keeps a restore window on the free plan (point-in-time restore through its branches). To restore: create a branch from a time before the problem, check the data on it, then point `DATABASE_URL` at the branch, or copy the needed rows back. For a manual backup:

```
pg_dump "$DATABASE_URL" --format=custom --file parley-$(date +%F).dump
pg_restore --clean --no-owner --dbname "$TARGET_DATABASE_URL" parley-YYYY-MM-DD.dump
```

Leads whose CRM write never succeeded stay in Parley's database (`outbox` rows with status `dead`) and can be retried from the owner view at any time.

## When something is wrong

**The site loads but the chat says "Waking the server" for more than a minute.** Render is starting or down. Check the Render dashboard: build failed, the container failed its health check (look for a settings error such as a missing `DATABASE_URL`; the app refuses to start without its required settings), or Neon is unreachable (`/readyz` fails while `/healthz` answers).

**Messages fail with "too many messages".** The per-IP limit (12 a minute, 200 a day). If every visitor hits it at once, `TRUSTED_PROXY_HOPS` is wrong: see step 9 above.

**The page shows the rule-based fallback notice.** The model provider failed or the daily ceiling (`LLM_DAILY_CALL_LIMIT`) was reached. Look for `app.llm.fallback` warnings in the logs. The demo keeps working on rules.

**Leads are not reaching HubSpot.** Open `/admin`. Rows in Retrying or Failed show the last error. A 401 means the token is wrong or rotated; 403 means a missing scope; 429 means HubSpot's rate limit (the backoff handles it). Fix the cause, then Retry each row or "Process the queue now". If the worker was asleep, the cron drains within 15 minutes; check its runs in the Actions tab.

**No alert arrived for a hot lead.** The `handoff_alert` row in the outbox table shows whether it was sent. `ALERT_WEBHOOK_URL` must be a Slack or Discord `https` webhook, or the API refuses to start.

**The owner view answers 404.** `ADMIN_PASSWORD` is missing or shorter than 12 characters on Vercel.

**The owner view says "The API did not answer".** The API is asleep (reload in a minute) or `PARLEY_API_URL` / `ADMIN_TOKEN` differ between Vercel and Render (the message then shows HTTP 401).

Logs are JSON lines. Useful filters in the Render log search: `"logger": "app.request"` with `"status": 5`, `"logger": "app.audit"` for owner actions, `"event": "outbox_drained"` for worker runs, and a `request_id` to follow one request.
