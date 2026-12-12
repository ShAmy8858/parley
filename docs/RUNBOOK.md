# Runbook

How to deploy Parley, check it, roll it back, rotate its secrets and find out what is wrong. Everything runs on free tiers that need no payment method: Vercel Hobby for the web app and the API (two projects from this repository), Neon free (Postgres), GitHub Actions (CI and the outbox cron). The API's Docker image also runs on Render's free plan, but Render asks for a card first.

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
5. **API (Vercel).** Add New, Project, and import the repository a second time, beside the web project:
   - Project Name `parley-api`, Root Directory `api`, Framework Preset FastAPI (detected from `pyproject.toml`)
   - Environment variables:
     - `ENVIRONMENT`: `production`
     - `DATABASE_URL`: the Neon string
     - `WEB_ORIGINS` and `PUBLIC_WEB_URL`: the web project's URL, for example `https://parley.vercel.app`
     - `CONVERSATION_SECRET`: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
     - `ADMIN_TOKEN`: a second value made the same way
     - `TRUSTED_PROXY_HOPS`: `0` for now (step 9 sets it)
     - the optional keys from steps 2 to 4 and `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`; leave out any you do not use

   Deploy. `pyproject.toml` names the entrypoint (`app.asgi:app`) and a build step, `app/vercel_build.py`, that applies the migrations on production deploys only; a failed migration stops the deploy. `vercel.json` runs the function in Singapore (`sin1`), next to the database. Vercel sets `VERCEL=1`, which switches on serverless mode: no background worker, and a request that queues CRM writes finishes them before its response ends (`docs/ARCHITECTURE.md`). Preview deployments, such as Dependabot's, sit behind Vercel's login and do not migrate.

   **On Render instead** (it asks for a payment method on file): New, Blueprint, pick the repository. `render.yaml` creates `parley-api` from the Docker image (free plan, Singapore, health check `/readyz`) and generates `CONVERSATION_SECRET`; enter the other values above. The container runs the migrations, then starts, and its background worker writes to the CRM.
6. **Web (Vercel).** New project from the repository, root directory `web`, framework Next.js. Environment variables for Production (and Preview, with a preview API if you have one):
   - `NEXT_PUBLIC_API_URL`, `PARLEY_API_URL`: the API's URL, for example `https://parley-api.vercel.app`
   - `NEXT_PUBLIC_SITE_URL`: the Vercel URL
   - `ADMIN_TOKEN`: the same value as on the API
   - `ADMIN_USER`, `ADMIN_PASSWORD`: the owner view login (password at least 12 characters)

   Preview deployments are not indexed: `robots.txt` disallows everything unless `VERCEL_ENV` is `production`.
7. **Outbox cron (GitHub).** Repository settings, Secrets and variables, Actions: add `PARLEY_API_URL` (the API's URL) and `PARLEY_ADMIN_TOKEN` (the same admin token). The "Drain the CRM outbox" workflow then runs every 15 minutes. Scheduled workflows pause after 60 days without repository activity; re-enable it from the Actions tab.
8. **Telegram (optional).** Create a bot with BotFather. Set `TELEGRAM_BOT_TOKEN` and a random `TELEGRAM_WEBHOOK_SECRET` on the API, redeploy, then from `api/`:
   ```
   uv run python -m app.cli set-telegram-webhook https://<api-url>
   ```
9. **Rate-limit address.** From your own machine:
   ```
   curl -H "Authorization: Bearer $ADMIN_TOKEN" https://<api-url>/admin/client-ip
   ```
   Find your own public address in `forwarded_for`, count its position from the right (the last entry is 1), and set `TRUSTED_PROXY_HOPS` to that number on the API, then redeploy. On Vercel, expect your address to be the only entry, which makes the value 1. Call it again: `resolved` must now be your address. Until this is set, all visitors share one rate-limit bucket.

## Smoke test after every deploy

1. `curl https://<api-url>/readyz` answers `{"status":"ready"}` (a cold start takes a few seconds on Vercel, up to a minute on Render).
2. `curl https://<api-url>/healthz` shows the expected `llm` (`groq+gemini` with both keys, `groq` or `gemini` with one, `rules` with none) and `crm` (`hubspot` or `demo`).
3. Open the site and run the demo script from the README. The record fills in, the score is Hot and the "Written to CRM" stamp lands.
4. With HubSpot configured: the contact, the deal in the hot stage and the transcript note are in HubSpot, and the alert arrived in Slack or Discord.
5. Open `/admin`: the conversation is counted and its writes show Written and Sent.
6. Check the response headers of the site: `content-security-policy` with a nonce, `strict-transport-security`, `x-frame-options: DENY`, `x-content-type-options: nosniff`.
7. Watch the API's logs (Vercel: the `parley-api` project, Logs) for a few minutes for `"level": "error"`.

## Roll back

- **Web.** In Vercel, Deployments, pick the previous production deployment, Promote to Production. Instant.
- **API.** On Vercel, the same as the web: the previous production deployment, Promote to Production. On Render, Events, the previous deploy, Rollback. Migrations are additive, so the older code runs against the newer schema; leave the migration in place.
- **A bad migration.** Fix forward with a new migration. Downgrading in production loses data in the dropped columns; only do it on a copy.

## Rotate a secret

| Secret | Where it lives | Steps | Effect |
|---|---|---|---|
| `ADMIN_TOKEN` | API, web, GitHub Actions | Generate a new one, set it in all three, redeploy API and web | Old token stops working at once |
| `ADMIN_PASSWORD` | Web | Change it, redeploy | Owner signs in again |
| `CONVERSATION_SECRET` | API | Change it, redeploy | Open conversations can no longer be resumed; visitors start over |
| `HUBSPOT_TOKEN` | API | Rotate in HubSpot (Development, Keys, Service keys, the key, Rotate, "Rotate and expire later"), set the new one, redeploy | Queued writes continue with the new key; the old one expires after 7 days |
| `ALERT_WEBHOOK_URL` | API | Create a new webhook, delete the old one in Slack or Discord, set and redeploy | |
| `TELEGRAM_BOT_TOKEN` | API | `/revoke` in BotFather, set the new one, redeploy, run `set-telegram-webhook` again | |
| `GROQ_API_KEY`, `GEMINI_API_KEY` | API | Create a new key, set it, redeploy, delete the old key | |
| Neon password | API | Reset in Neon, update `DATABASE_URL`, redeploy | |

If a secret may have leaked, rotate it first and investigate second.

## Back up and restore

Neon keeps a restore window on the free plan (point-in-time restore through its branches). To restore: create a branch from a time before the problem, check the data on it, then point `DATABASE_URL` at the branch, or copy the needed rows back. For a manual backup:

```
pg_dump "$DATABASE_URL" --format=custom --file parley-$(date +%F).dump
pg_restore --clean --no-owner --dbname "$TARGET_DATABASE_URL" parley-YYYY-MM-DD.dump
```

Leads whose CRM write never succeeded stay in Parley's database (`outbox` rows with status `dead`) and can be retried from the owner view at any time.

## When something is wrong

**The site loads but the chat says "Waking the server" for more than a minute.** The API is down or failing to start. On Vercel, open the `parley-api` project: a failed build (a migration error is in the build log), or a function that fails at startup (Logs shows a settings error such as a missing `DATABASE_URL`; the app refuses to start without its required settings). On Render, the build or the health check failed. If `/readyz` fails while `/healthz` answers, Neon is unreachable.

**Messages fail with "too many messages".** The per-IP limit (12 a minute, 200 a day). If every visitor hits it at once, `TRUSTED_PROXY_HOPS` is wrong: see step 9 above.

**The page shows the rule-based fallback notice.** The model provider failed or the daily ceiling (`LLM_DAILY_CALL_LIMIT`) was reached. Look for `app.llm.fallback` warnings in the logs. The demo keeps working on rules.

**Leads are not reaching HubSpot.** Open `/admin`. Rows in Retrying or Failed show the last error. A 401 means the token is wrong or rotated; 403 means a missing scope; 429 means HubSpot's rate limit (the backoff handles it). Fix the cause, then Retry each row or "Process the queue now". A write that failed waits for its next attempt: on Vercel the next chat turn or the 15-minute cron makes it, on Render the worker; check the cron's runs in the Actions tab.

**No alert arrived for a hot lead.** The `handoff_alert` row in the outbox table shows whether it was sent. `ALERT_WEBHOOK_URL` must be a Slack or Discord `https` webhook, or the API refuses to start.

**The owner view answers 404.** `ADMIN_PASSWORD` is missing or shorter than 12 characters on Vercel.

**The owner view says "The API did not answer".** The API is asleep (reload in a minute) or `PARLEY_API_URL` / `ADMIN_TOKEN` differ between the web and the API (the message then shows HTTP 401).

Logs are JSON lines. Useful filters in the API's log search: `"logger": "app.request"` with `"status": 5`, `"logger": "app.audit"` for owner actions, `"event": "outbox_drained"` for worker runs, and a `request_id` to follow one request.
