# Decisions

Each entry says what was decided, what was rejected and what it costs. The first three are the ones the README calls out.

## 1. CRM writes go through an outbox table, not the request

**Decided.** Confirming a lead writes the lead and an `outbox` row in one database transaction. A worker inside the API process claims due rows with `FOR UPDATE SKIP LOCKED` and a 60-second lease, writes the HubSpot contact, deal and note, and saves each step's id on the row. Failures back off (about 10 s, 40 s, 160 s, 640 s, with 20% jitter, capped at six hours) up to five attempts, then the row is dead-lettered and the owner is alerted. A GitHub Actions cron calls `/admin/outbox/drain` every 15 minutes, because on Vercel there is no background worker (decision 24).

**Rejected.** Calling HubSpot inside `POST /chat`. The reply would wait on HubSpot, and a HubSpot outage would lose the lead or fail the visitor's message.

**Cost.** The record says "Queued" for a moment before it says "Written", so the page polls the lead while a write is in flight. SQLite ignores `FOR UPDATE`, so local development assumes one API process; production runs on Postgres.

## 2. The score comes from written rules, not the model

**Decided.** `api/app/scoring/` is a pure function from the lead's fields to points, caps and a tier (hot from 70, warm from 40). The same rules are exported to `web/src/content/scoring-rules.json` and shown on the page.

**Rejected.** Asking the model for a score or a tier. The owner could not read or change the reasoning, and the same lead could score differently on two runs.

**Cost.** The rules are blunt (a bill bracket, roof ownership, timeline, reachability). Changing them is a code change with a test, which is the point.

## 3. HubSpot contacts are upserted by normalised phone number

**Decided.** Pakistani mobile numbers in any common form (`0300 1234567`, `+92 300 1234567`, `923001234567`) are normalised to `+923XXXXXXXXX`. The worker searches HubSpot for a contact whose `phone` equals the normalised number and updates it, or creates one. Deals are found by the lead reference in their name.

**Rejected.** Upserting by email (most visitors in this market never give one) and keeping a HubSpot id only on Parley's side (a second conversation from the same person would create a duplicate).

**Cost.** Two people sharing a phone become one contact with two deals, which is how a salesperson would treat them anyway.

## 4. The model has no tools; code drives the conversation

**Decided.** The model extracts fields (with quotes that must appear in the message) and phrases the reply from a plan the state machine wrote. The estimate, the service-area check, the callback and every CRM write are called by code.

**Rejected.** A tool-calling agent loop. It is harder to test, it can skip a required question, and a prompt injection could make it call a tool.

**Cost.** The conversation is less free-form. An off-script question gets "Our salesperson will answer that on the call" and the next question, not an answer.

## 5. Replies are checked, and fall back to templates

**Decided.** A model reply longer than the cap, or containing a number that is not in the plan's facts, is replaced by the written template for that step. With no model key, or once the daily call ceiling is reached, the rule-based reader and the templates answer on their own, with a visible notice.

**Rejected.** Trusting the model's wording as is. A wrong price or payback figure in a sales conversation is worse than a plain sentence.

## 6. Extraction is the model plus rules, and quotes are verified

**Decided.** Every field needs the words it came from. `extraction/evidence.py` finds the quote in the message (in code points, so emoji do not shift the underline) and drops fields whose quote is not there. A deterministic reader for English and Roman Urdu runs beside the model and covers it when the model is unavailable.

**Rejected.** Model-only extraction. It cannot be tested offline and fails closed when the free quota runs out.

## 7. LangChain sits behind Parley's own interface

**Decided.** `LLMProvider` is Parley's interface; LangChain's Groq and Gemini chat models implement it, with a fallback chain and a fake for tests. The PRD names LangChain.

**Rejected.** LangChain agents and chains throughout. Only structured output and streaming are used; everything else is plain code.

## 8. Conversation tokens instead of visitor accounts

**Decided.** The first `meta` event returns an HMAC of the conversation id. Reading a conversation or sending a later turn needs it, compared in constant time. The browser keeps it in `sessionStorage`.

**Rejected.** Accounts (a sign-up wall in front of a lead form defeats the purpose) and bare UUIDs (knowing an id would be enough to read a phone number).

## 9. A nonce CSP, so every page renders per request

**Decided.** Middleware creates a nonce per request and sends a `script-src 'nonce-…' 'strict-dynamic'` policy. The root layout reads it with `headers()`, which makes every page dynamic.

**Rejected.** Static pages with `'unsafe-inline'` scripts, which would make the CSP decorative.

**Cost.** No static prerendering of the home page. Vercel renders it on each request, which is fast at this size.

## 10. The rate limiter trusts X-Forwarded-For only by hop count

**Decided.** `TRUSTED_PROXY_HOPS` (default 0) says how many proxies append to `X-Forwarded-For`. The address is read that many entries from the right, so whatever a client writes on the left is never used. `GET /admin/client-ip` shows the chain the API sees, so the value can be set after a deploy.

**Rejected.** Taking the leftmost entry, which a client controls: rotating it would dodge the per-IP limit and drain the free model quota. Hosts differ in how they set the header (Render appends to it, Vercel replaces it), so the code does not assume either.

**Cost.** With the default of 0, every visitor shares the proxy's address and one rate-limit bucket until the value is set.

## 11. Next.js 15 and ESLint 9

**Decided.** Next.js 15.5 as the PRD specifies, so `eslint-config-next` 15 and therefore ESLint 9, which is past its own end of life. Dependabot ignores major updates for these three until the move to Next.js 16 is made on purpose.

## 12. Monorepo with `web/` and `api/`, routes without a version prefix

**Decided.** The PRD's layout, which differs from the skill's `apps/*` default. The API has one client and no public consumers, so routes are `/chat`, `/admin/...` without `/api/v1`. A breaking change ships with the web app in the same commit.

## 13. SQLite locally, Postgres in production, tests on both

**Decided.** `uv run python -m app.cli setup` gives a working local database with no installs. CI runs the whole suite on SQLite and again on Postgres 17, plus `alembic check` on Postgres. Production refuses to start on SQLite.

**Cost.** Two dialects to keep in step. JSON columns are JSONB on Postgres, and the CI run on Postgres is what proves the claim query and constraints there.

## 14. Enum-like columns are `Literal` types with check constraints

**Decided.** Status, tier, role, channel and kind columns are strings with a database check constraint and a `Literal` type in Python, both generated from one tuple.

**Rejected.** Native Postgres enums, which need a migration for every new value and behave differently on SQLite.

## 15. Daily counts use Pakistan time as a fixed offset

**Decided.** The owner view groups by day in UTC+5 (`PKT`). Pakistan has not observed daylight saving since 2009, so a fixed offset avoids a time-zone database dependency on the slim image.

## 16. Pyright instead of mypy

**Decided.** Pyright in strict mode on `app`, `tests` and `evals`. On the development laptop, Windows Smart App Control blocks mypy's compiled extension.

**Rejected.** Skipping static type checks.

## 17. The Roman Urdu eval set is a regression set

**Decided.** Forty messages written by the developer, scored by exact field match. The rule-based reader scored 34 of 40 on its first run; its rules were then extended for what the set found (fraction words such as "derh" and "sawa", "mushtarka", "Isloo", "bol raha hoon", "roof is mine") and it now scores 40 of 40. The page says this plainly. A test fails if the published figure drifts from a fresh run. The model's score is shown as "not measured" until it is run with a real key.

**Rejected.** Presenting 40 of 40 as an accuracy figure. The set was used to tune the rules, so it measures regressions, not accuracy on unseen messages.

## 18. Motion by surface: the PRD's in the console, the skill's around it

**Decided.** The console moves exactly as the PRD says: field values type in over 200 ms, the stamp lands in 320 ms, and the mobile sheet slides because it is a state change. The owner view gets functional motion only: the chart's bars grow once on load and the figures tween when an action changes them. The home page around the console uses the skill's section 8.7 patterns: smooth scrolling, a hero entrance, a canvas drawing of messages becoming a record, fill buttons, heading and block reveals, count-ups of real figures, a marquee of test-set messages, tilted product shots and one pinned scene. Reduced motion turns all of it off, and no content waits on an animation. `docs/DESIGN.md` has the full plan.

**Rejected.** Reading the PRD's "Nothing else moves" as covering the whole site, which the first build did: the home page was the console under a slim header, with no first screen saying what Parley is and none of the motion the skill asks for. The skill itself limits work areas to functional motion, so the two agree once each is applied to its own surface. Also rejected: any ambient motion inside the console or the owner view.

**Cost.** The home page carries Lenis and a canvas loop (the route is 70.5 kB, 188 kB first load). The accessibility checks wait for reveals to settle before running axe, and run once more with reduced motion so every section is checked.

## 19. The stamp sits in the record's header

**Decided.** "Written to CRM" lands next to the lead reference at the top of the record, on desktop and in the phone sheet.

**Rejected.** Inside the CRM block at the bottom of the record, where it was first placed: at 1440 x 900 it landed below the fold, so the demo's last beat happened off screen.

## 20. The owner view is unlisted and behind two locks

**Decided.** `/admin` is not linked from the public site. Vercel middleware asks for Basic auth (the page answers 404 if no password of at least 12 characters is configured). The page then calls the API from the server with a bearer token that never reaches the browser. Changes are server actions that validate their input with zod.

**Rejected.** A full sign-in system for one owner, which would add a user table, sessions and a password reset flow to protect a demo.

## 21. Migrations run with the deploy

**Decided.** On Vercel, the build step (`app/vercel_build.py`) runs `alembic upgrade head` for production deploys, and a failed migration stops the deploy. The Docker image runs it before `uvicorn`, because Render's free plan has no pre-deploy step. Migrations are written to be additive, so the old version keeps working while the new one migrates.

**Rejected.** Running migrations from CI against production, which would need the production database URL in GitHub secrets.

## 22. No error tracker yet

**Decided.** Errors are structured JSON logs with request ids, and dead CRM writes alert Slack or Discord. Sentry's free tier needs an account and a DSN, which only the owner can create, and an untested integration would be worse than none. Adding it is in the README's next steps.

## 23. ECharts only on the owner view, coloured from the tokens

**Decided.** ECharts is loaded on `/admin` only, with the bar chart, four components and the SVG renderer registered. Its colours come from `src/lib/palette.ts`, a hex copy of the OKLCH tokens that the home page's canvas drawing also reads, and a unit test converts `globals.css` and fails if the two drift. A light and a dark ECharts theme are built from it in code and registered, and a change of colour scheme switches the chart with `setTheme` instead of rebuilding it.

**Rejected.** A JSON theme file, which would be a third copy of the colours with no test.

## 24. The API runs on Vercel Functions, not Render

**Decided.** The API deploys to Vercel as a second project, beside the web one. Render, the first plan, asks for a payment method before it deploys even a free service, and the owner's cards were declined. On Vercel there is no process between requests, so serverless mode (switched on by Vercel's `VERCEL=1`) skips the background worker and drains the outbox at the end of the request that queued the work, after the reply has gone out. The 15-minute cron retries what fails. The Dockerfile and `render.yaml` stay, so the API can still run on Render or any container host, where the worker runs as before.

**Rejected.** Hugging Face Spaces, which now charge for Docker Spaces, and Koyeb, which places a $29 hold on a card. Relying on FastAPI's background tasks after the response, which Vercel does not document as running once the response has ended.

**Cost.** A failed CRM write is retried on the next chat turn or within 15 minutes, not after the worker's 10 seconds, and the chat stream stays open a second or two after the reply while the write finishes.

## 25. The pinned scene uses CSS sticky, not GSAP ScrollTrigger

**Decided.** "How it works" pins its record with `position: sticky` from 1024 px up. An IntersectionObserver watching a line across the middle of the screen picks the step, and the record shows that step's state with short transitions. The steps are an ordinary ordered list, and the record beside them is hidden from screen readers, since the steps already say what it shows.

**Rejected.** GSAP ScrollTrigger, which the skill names for pinned scenes. GSAP is free to use, but under its own "no charge" licence rather than an open-source one, and this repository is MIT throughout. Also rejected: scrubbing the record in step with the scroll position, which starts to feel like the scroll is being taken over.

**Cost.** The record moves from step to step rather than in proportion to the scroll, and below 1024 px there is no pinning: the record shows its finished state above the steps.
