# Parley

Parley is a lead-qualifying agent for a service business: it talks to a visitor in English or Roman Urdu, collects what a salesperson needs, estimates a system, scores the lead with written rules and writes a contact, a deal and the transcript into HubSpot. The demo business is Roshni Solar, a made-up rooftop solar installer in Islamabad, and the page shows the record filling in beside the conversation.

![The Parley demo: a Roman Urdu conversation on the left and the lead record on the right, every field marked with the message it came from, scored 100 and hot, stamped Written to CRM](docs/media/console.png)

## Live demo

**[parley-ebon-mu.vercel.app](https://parley-ebon-mu.vercel.app)**

Press "Talk to Roshni Solar", pick the first suggested message, then answer the agent's questions with made-up details: the record fills in beside the chat, the lead is scored, and the contact, deal and transcript are written to HubSpot. Both the site and the API ([health check](https://parley-uza6.vercel.app/healthz)) run on Vercel's free plan, so after a quiet spell the first answer takes a few seconds longer. The owner view at `/admin` is password-protected. A recording of a lead arriving in HubSpot will follow.

## Features

- **The record writes itself.** Each field appears with the message it came from, and the words are underlined in that message. Hover or focus either side to see the other.
- **English and Roman Urdu.** "bijli ka bill 45 hazar ata hai" becomes `monthly_bill_pkr: 45,000`. Fraction words ("derh lakh"), local city names ("Isloo") and mixed sentences are handled.
- **Code decides, the model reads and phrases.** A state machine picks the next question. The estimate comes from a calculator, the score from rules anyone can read on the page, and every CRM write from the outbox worker. The model has no tools.
- **Works without a model.** A rule-based reader and written templates answer when there is no key or the free quota runs out, and the page says so.
- **CRM writes that survive outages.** Writes are queued in the same transaction as the lead, retried with backoff, never duplicated, dead-lettered with an alert after five failures and retried from the owner view.
- **Handoff to a person** for a hot lead, when the visitor asks, or after two messages the agent could not understand, with a Slack or Discord alert.
- **Telegram** on the same engine, with Telegram's share-my-number button.
- **Owner view** at `/admin`: conversations by day, tier share, every CRM write with its status and last error, retry, "process the queue now", and a switch that simulates a CRM outage for the demo.

<img src="docs/media/phone-record.png" alt="On a phone the record is a sheet that slides up over the conversation, with the Written to CRM stamp under its title" width="300">

![The owner view: eleven demo conversations by day and tier, one CRM write retrying during a simulated outage with its error, the hand-offs to sales and the recent leads](docs/media/owner-view.png)

## Architecture and stack

```mermaid
flowchart LR
  V[Visitor] -->|page| W[Next.js on Vercel]
  V -->|POST /chat, streamed| A[FastAPI on Vercel]
  T[Telegram] -->|webhook| A
  W -->|owner view, server-side| A
  A --> P[(Postgres on Neon)]
  A -->|read and phrase| L[Groq, then Gemini]
  A -->|outbox worker| H[HubSpot]
  A -->|alerts| S[Slack or Discord]
  G[GitHub Actions, every 15 min] -->|drain the outbox| A
```

| Layer | Choice |
|---|---|
| Web | Next.js 15 (App Router), React 19, TypeScript (strict), Tailwind CSS 4, Radix Dialog, ECharts on the owner view only |
| API | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 (async), Alembic, LangChain behind Parley's own `LLMProvider` |
| Models | Groq (gpt-oss-120b to read, gpt-oss-20b to phrase), Gemini 3.5 Flash-Lite as the fallback |
| Data | Postgres on Neon in production, SQLite locally |
| Integrations | HubSpot CRM v3 (service key), Slack or Discord incoming webhooks, Telegram Bot API, Upstash Redis for rate limits |
| Tests | pytest, Vitest, Playwright with axe |

More in `docs/ARCHITECTURE.md` (components, data model, API, flows, threat model) and `docs/DESIGN.md` (the design direction and tokens).

## Run it locally

You need [uv](https://docs.astral.sh/uv/), Node.js 22 or newer and pnpm 10 (`corepack enable`). No keys are needed: without them Parley uses its rule-based reader, an in-memory CRM and log alerts.

```bash
cd api
uv run python -m app.cli setup                          # installs, writes api/.env and web/.env.local, migrates
uv run python -m uvicorn app.asgi:app --reload --port 8000
# in a second terminal, from the repository root:
cd web && pnpm install
pnpm dev                                                # http://localhost:3000
```

The owner view is at http://localhost:3000/admin; its user name and password are in `web/.env.local`.

**On Windows with Smart App Control on**, the launchers that `uv` writes for some tools (such as `pip-audit.exe` or `mypy`'s compiled modules) can be blocked with "An Application Control policy has blocked this file". Run tools as modules instead (`uv run python -m uvicorn`, `uv run python -m pip_audit`), which is why the commands above do.

The same policy blocks the Chromium that Playwright downloads (`browserType.launch: spawn UNKNOWN`). Run the end-to-end tests in installed Google Chrome instead: `PW_CHANNEL=chrome pnpm test:e2e`. CI runs on Linux with Playwright's own Chromium.

## Environment variables

`api/.env.example` and `web/.env.example` list every setting with a comment. `app.cli setup` fills in the local ones. Only URLs go into `NEXT_PUBLIC_` variables.

## Tests

```bash
cd api
uv run python -m pytest                 # unit and integration tests (236), SQLite
uv run ruff check . && uv run ruff format --check .
uv run python -m pyright                 # strict
uv run python -m evals.run               # the Roman Urdu eval set

cd ../web
pnpm lint && pnpm typecheck && pnpm test # ESLint, TypeScript, Vitest (35)
pnpm test:e2e                            # Playwright: builds the site, starts the API, desktop and phone
```

CI runs all of this on every pull request, the API tests a second time on Postgres 17, plus a Docker build with a smoke test, `pip-audit`, `pnpm audit` and gitleaks.

**About the eval number.** The Roman Urdu set is 40 messages written by the developer, not collected from users. The rule-based reader scored 34 of 40 on its first run; its rules were then extended for what the set found, and it now scores 40 of 40. That makes the set a regression test, not an accuracy measure on unseen messages, and the page says so. The model with the rules also scored 40 of 40 (Groq's gpt-oss-120b answered every case). Because the rules alone already pass the set, that score shows the model adds no wrong fields; it does not show what the model adds on longer messages. The runner publishes a model score only when the model answered every case itself (`uv run python -m evals.run --model --publish`).

## Deployment

The web app and the API deploy to Vercel as two projects, from `web/` and `api/`, with no payment method needed. The database is Neon, and a GitHub Actions cron drains the outbox every 15 minutes, because the API on Vercel has no background worker. The API's Dockerfile also runs it on Render (`render.yaml`), which asks for a card first. `docs/RUNBOOK.md` has the first deployment step by step, the smoke test, rollback, secret rotation and what to check when something breaks.

## Three decisions

1. **An outbox table instead of calling HubSpot inside the request.** The reply stays fast and a CRM outage loses nothing; the cost is a moment of "Queued" before "Written".
2. **Rule-based scoring instead of asking the model for a score.** The owner can read and change every rule and the same lead always gets the same score; the cost is blunter scoring.
3. **Upsert by normalised phone number instead of by email.** It is the one identifier a Pakistani lead always gives; two people sharing a number become one contact.

The rest, each with the alternative that was rejected, are in `docs/DECISIONS.md`.

## Known limits

- There is no recording of a lead arriving in HubSpot yet, and no Lighthouse score from the live site.
- Without a model key the rule-based reader handles short, plain answers well and longer free-form messages less well.
- The agent asks a fixed set of questions. Off-script questions get "our salesperson will answer that on the call", not an answer.
- Free tiers set the pace: the API starts cold after idle, and the free model quotas cap a busy day (the page falls back to rules and says so). On Vercel, a CRM write that fails is retried on the next chat turn or by the 15-minute cron, not after seconds.
- Phone numbers must be Pakistani mobiles (`03xx`); others are not accepted.
- There is no error tracker yet; errors are in the Vercel logs.

## Licence and credits

MIT, see `LICENSE`.

- Fonts: Bricolage Grotesque, Instrument Sans and Spline Sans Mono from Google Fonts, under the SIL Open Font License 1.1.
- Icons: Lucide (ISC).
- Components: Radix UI Dialog (MIT). Charts: Apache ECharts (Apache 2.0).
- Roshni Solar, its leads and every name and number in the demo are made up.
