# Architecture

Parley is a conversational intake agent for a service business. The demo business is Roshni Solar, a fictional rooftop solar installer in Islamabad. A visitor chats on the web page or in Telegram; Parley collects seven fields, estimates a system, scores the lead with rules and writes a contact, a deal and a transcript note to HubSpot.

The language model does two jobs: it reads the visitor's message and it writes the reply. Which fields are required, what the next question is, the estimate, the score, the handoff and every CRM write are code with tests.

## Context

| Actor or system | Talks to Parley through | What it wants |
|---|---|---|
| Visitor (web) | Next.js page on Vercel, then `POST /chat` (SSE) on the API | Answers about going solar, a callback |
| Visitor (Telegram) | Telegram Bot API, which calls `POST /telegram/webhook` | Same, in Telegram |
| Salesperson | HubSpot | A complete, scored record to call from |
| Owner | `/admin` page (Basic auth), Slack or Discord | Lead counts, stuck CRM writes, alerts |
| Groq, Gemini | HTTPS from the API (LangChain) | Extraction and reply text |
| HubSpot | HTTPS from the outbox worker | Contacts, deals, notes |
| Slack or Discord | Incoming webhook from the API | Handoff and dead-letter alerts |
| Postgres (Neon) | SQLAlchemy from the API | Conversations, messages, leads, outbox, handoffs |
| Upstash Redis | REST from the API | Per-IP and per-day rate limits |
| GitHub Actions | `POST /admin/outbox/drain` every 15 minutes | Keep writes moving while the free API sleeps |

## Components

```mermaid
flowchart LR
  V[Visitor browser] -->|HTTPS| W[Next.js on Vercel]
  V -->|POST /chat, SSE| A
  T[Telegram] -->|webhook| A
  W -->|server-side, admin token| A
  subgraph A[FastAPI on Vercel]
    CH[channels: web SSE, telegram] --> EN[dialogue engine]
    EN --> EX[extraction: LLM + rules]
    EN --> FSM[dialogue FSM, pure]
    FSM --> SC[scoring, pure]
    FSM --> TL[tools: estimate, service area]
    EN --> RW[reply writer: LLM or templates]
    EN --> DB[(Postgres)]
    OW[outbox worker] --> DB
    OW --> CRM[CRMClient: HubSpot or fake]
    OW --> AL[alerts: Slack, Discord, log]
  end
  EX --> LLM[Groq, then Gemini]
  RW --> LLM
  CRM --> HS[HubSpot API]
  GH[GitHub Actions cron] -->|POST /admin/outbox/drain| A
```

| Module (`api/app/`) | Responsibility |
|---|---|
| `channels/` | `web.py` (SSE) and `telegram.py` adapters. Both build the same `InboundMessage` and call the engine |
| `dialogue/` | `fsm.py`: the pure state machine (GREET, COLLECT, ESTIMATE, CONFIRM, HANDOFF, DONE). `engine.py`: one turn, end to end. `replies.py`: English and Roman Urdu templates |
| `extraction/` | `rules.py`: a deterministic extractor for English and Roman Urdu. `llm.py`: the model extractor with a strict Pydantic schema. `evidence.py`: checks every quote against the message and finds its offsets |
| `llm/` | `LLMProvider` interface, LangChain implementations for Groq and Gemini, a fallback chain and a fake |
| `tools/` | `estimate_system`, `lookup_service_area`, `request_callback`. Called by code, never by the model |
| `scoring/` | Pure function from lead fields to score (0 to 100), tier and the lines that produced it |
| `crm/` | `CRMClient` interface, `HubSpotClient`, `FakeCRM` (tests and local), `FaultyCRM` (admin fault switch) |
| `outbox/` | Durable queue of CRM writes and alerts: idempotency keys, backoff, dead-letter, drain |
| `alerts/` | Slack, Discord and log sinks |
| `admin/` | Outbox list, retry, drain, summary, recent leads and handoffs, fault switch, client-IP check |
| `db/` | SQLAlchemy models, session, repositories. Alembic migrations in `api/migrations/` |
| `core/` | Settings, logging, errors, rate limiting, conversation tokens |

| Path (`web/src/`) | Responsibility |
|---|---|
| `app/page.tsx` | The demo: conversation left, record right; how it works below |
| `app/admin/` | Owner view: counts, stuck writes, retry, fault switch |
| `features/console/` | Chat client, SSE parser, state reducer, record panel, mobile sheet |
| `features/admin/` | Admin components and server-only queries |
| `middleware.ts` | Basic auth in front of `/admin` |

## Data model

All ids are UUIDs. Every table has `created_at` and `updated_at` (UTC).

```mermaid
erDiagram
  conversations ||--o{ messages : has
  conversations ||--|| leads : has
  conversations ||--o{ outbox : queues
  conversations ||--o{ handoffs : has
  conversations {
    uuid id PK
    text channel "web | telegram"
    text external_id "telegram chat id, unique per channel"
    text phase "GREET..DONE"
    text language "en | roman_ur"
    int misunderstood
    text awaiting "field last asked"
    bool estimate_shown
  }
  messages {
    uuid id PK
    uuid conversation_id FK
    text role "visitor | agent"
    text body
    text external_id "telegram update id, unique per conversation"
    json meta "extractor, writer, tokens, latency, fsm step"
  }
  leads {
    uuid id PK
    uuid conversation_id FK "unique"
    int monthly_bill_pkr
    text roof_ownership
    text property_type
    text city
    text timeline
    text name
    text phone_e164
    json sources "field -> message id, quote, start, end"
    json estimate
    int score
    text tier
    json score_lines
    int version
    text status "collecting | confirmed | handed_off"
    text crm_contact_id
    text crm_deal_id
    text crm_note_id
  }
  outbox {
    uuid id PK
    uuid conversation_id FK
    text kind "crm_sync | handoff_alert"
    text idempotency_key "unique"
    json payload
    text status "pending | in_flight | done | dead"
    int attempts
    int max_attempts
    timestamptz next_attempt_at
    timestamptz locked_until
    text last_error
    json result "per-step results, so a retry resumes"
  }
  handoffs {
    uuid id PK
    uuid conversation_id FK
    text reason "requested | not_understood | hot_lead"
    text summary
  }
```

Constraints: check constraints on every enum column and on `score` (0 to 100) and `monthly_bill_pkr` (500 to 5,000,000); `unique(conversation_id)` on leads; `unique(idempotency_key)` on outbox; `unique(channel, external_id)` on conversations; `unique(conversation_id, external_id)` on messages. Indexes on every foreign key and on `outbox(status, next_attempt_at)`. Money is whole rupees in integers; PKR has no minor unit in use.

## API

| Route | Method | Auth | Input | Output |
|---|---|---|---|---|
| `/healthz` | GET | none | | `{status, version, llm, crm, crm_label, greeting, telegram}` |
| `/readyz` | GET | none | | `{status}` after a database round trip |
| `/chat` | POST | conversation token after the first turn | `{conversation_id?, message}` (1 to 1000 chars) | SSE: `meta`, `fields`, `estimate`, `score`, `token`, `notice`, `done`, `error` |
| `/conversations/{id}` | GET | conversation token | | messages and lead |
| `/conversations/{id}/lead` | GET | conversation token | | lead, sources, estimate, score, CRM status |
| `/telegram/webhook` | POST | `X-Telegram-Bot-Api-Secret-Token` | Telegram `Update` | `200` always after validation |
| `/admin/summary` | GET | admin bearer token | | counts for the last 14 days, tiers, outbox, handoffs, a per-day series in Pakistan time, and which CRM, model and alert sink are live |
| `/admin/outbox` | GET | admin bearer token | `status?`, `cursor?` (opaque), `limit<=50` | outbox rows, needing attention first, and `next_cursor` |
| `/admin/outbox/{id}/retry` | POST | admin bearer token | | the row after one immediate attempt (`done`, `pending` with the new error, or `in_flight` if it takes longer than 12 s) |
| `/admin/outbox/drain` | POST | admin bearer token | | processed, failed, dead, purged counts |
| `/admin/handoffs` | GET | admin bearer token | `limit<=50` | recent handoffs |
| `/admin/leads` | GET | admin bearer token | `limit<=50` | recent leads with score, tier and status |
| `/admin/faults/crm` | POST | admin bearer token | `{enabled}` | fault switch state |
| `/admin/client-ip` | GET | admin bearer token | | the socket peer, the `X-Forwarded-For` chain and the address the rate limiter would use, to set `TRUSTED_PROXY_HOPS` |

Errors use one shape: `{"error": {"code", "message", "details", "requestId"}}`.

The conversation token is an HMAC of the conversation id with `CONVERSATION_SECRET`, returned in the first `meta` event. Reads and later turns need it, so knowing a conversation id is not enough to read someone's phone number.

## Key flows

### One web turn

```mermaid
sequenceDiagram
  participant B as Browser
  participant E as Engine
  participant X as Extraction
  participant F as FSM (pure)
  participant D as Postgres
  participant R as Reply writer
  B->>E: POST /chat {message}
  E->>D: insert visitor message (tx 1)
  E-->>B: meta {conversation_id, token, message_id}
  E->>X: extract(message, awaiting field)
  X-->>E: fields with quotes (checked against the message)
  E->>F: step(state, fields, intent)
  F-->>E: next state, reply plan, actions
  E->>D: merge lead, run tools, score, outbox row if confirmed (tx 2)
  E-->>B: fields, estimate, score
  E->>R: write(reply plan)
  R-->>B: token, token, ...
  E->>D: insert agent message with trace (tx 3)
  E-->>B: done
  E->>E: wake outbox worker
```

### Confirm and write to HubSpot

```mermaid
sequenceDiagram
  participant E as Engine
  participant D as Postgres
  participant W as Outbox worker
  participant H as HubSpot
  participant A as Alerts
  E->>D: lead.status=confirmed, score, outbox(crm_sync, key=crm:{conversation}:v{version}) in ONE transaction
  W->>D: claim due rows (FOR UPDATE SKIP LOCKED), lease 60 s
  W->>H: search contact by phone, create or update
  W->>D: save contact id in row.result
  W->>H: find deal by name ref, create or update in the tier's stage
  W->>D: save deal id
  W->>H: create or update transcript note, associated to both
  W->>D: status=done, copy ids to lead
  alt any step fails
    W->>D: attempts+1, next_attempt_at = now + backoff, last_error
    W->>A: after the final attempt: dead-letter alert
  end
```

A retry reads `row.result` and skips the steps that already succeeded, so it never creates a second contact or deal.

The owner's Retry resets the row and tries it once before answering, holding the same lock as the drain, so the background loop cannot write it twice; if the loop got there first, the retry finds it done and says so. An attempt that outlasts the 12-second wait keeps running, and one cut off by a shutdown keeps its lease until a later drain picks it up.

### On Vercel: serverless mode

Vercel Functions run code only while a request is open, so there is no background worker there. Vercel sets `VERCEL=1`, which switches on `serverless`: the worker loop does not start, and the chat stream, after its `done` event, drains the outbox before it closes. The visitor already has the reply; the page polls the record and the stamp lands when the write finishes. A Telegram update is answered, and its writes made, before the webhook returns. A write that fails keeps its backoff and is retried by the next request that drains or by the 15-minute cron; a row whose drain was cut off keeps its lease until then.

### Handoff

A handoff starts when the visitor asks for a person, after two turns in a row the agent could not understand, or when a confirmed lead scores hot. The engine writes a `handoffs` row and an outbox row of kind `handoff_alert` in the same transaction; the worker posts the summary to Slack or Discord with the same retry rules as CRM writes. If the visitor asks for a person before giving a phone number, the agent asks for one first.

## Threat model

| Asset | Threat | Entry point | Mitigation |
|---|---|---|---|
| Visitors' phone numbers | Reading another visitor's conversation by guessing or changing an id | `GET /conversations/{id}` | UUIDs plus an HMAC conversation token checked with `compare_digest` |
| Free LLM quota | One visitor or a script draining it | `POST /chat`, Telegram | Per-IP and per-chat limits per minute and per day, a global daily LLM ceiling, rules fallback when it is reached |
| Agent behaviour | Prompt injection in a visitor message | `POST /chat` | The model has no tools. Its extraction is schema-validated and every quote must appear in the message. Replies are length-capped, may not contain numbers that are not in the facts, and fall back to templates |
| CRM data | Duplicate or lost contacts on retry | Outbox worker | Idempotency key per conversation version, step results saved per row, lead and outbox row in one transaction |
| HubSpot token | Leak | Config, logs | Env only, never logged, never sent to the browser. Private app with only contacts, deals and notes scopes |
| Admin actions | Anyone retrying or toggling faults | `/admin/*` | Bearer token on the API, Basic auth on the web page, tokens compared in constant time |
| Telegram webhook | Forged updates | `POST /telegram/webhook` | Secret token header, updates deduplicated by `update_id` |
| HubSpot note HTML | Stored XSS in the CRM | Transcript note | Message text HTML-escaped before it is written |
| API | Oversized or malformed input | Every route | Pydantic models, 16 KB body limit, 1000-character messages |
| Browser | XSS, clickjacking | Web page | No raw HTML from model or visitor, a per-request nonce CSP with `strict-dynamic`, `frame-ancestors 'none'`, `nosniff` |
| Rate limits | Dodging the per-IP limit with a forged `X-Forwarded-For` | Every rate-limited route | The header is ignored unless `TRUSTED_PROXY_HOPS` is set, and then read from the right, so entries a client adds on the left are never used |
| Owner page | Password guessing | `/admin` Basic auth | 12-character minimum (shorter disables the page), constant-time compare, Vercel's edge rate limits; accepted risk recorded in `docs/SECURITY.md` |

## Observability

| Signal | Where | What it holds |
|---|---|---|
| Request log | logger `app.request`, one JSON line per request | method, path, status, duration, request id. Never the IP, the body or a phone number. Health checks are skipped |
| Audit log | logger `app.audit` | Owner actions: `owner_retry` (row, kind, previous status), `owner_drain` (counts), `owner_fault_switch` (on or off), each with `actor` |
| Job runs | logger `app.outbox.worker` | `outbox_drained` with claimed, done, retrying and dead counts for every drain that did work; a dead-lettered write raises a Slack or Discord alert; the 15-minute GitHub Actions drain fails its run (and GitHub emails the owner) when a write has died |
| Agent turns | `messages.meta` on each agent message | which reader ran (model or rules), the intent, the fields it found, the reply writer, the FSM step and actions, token usage per model call, latency, and why a model reply was replaced by a template. Provider fallbacks are logged by `app.llm.fallback` |
| Health | `GET /healthz` (fast, no database), `GET /readyz` (database round trip) | The page pings `/healthz`; Render's health check, where Render hosts it, uses `/readyz` |

Logs are JSON on stdout, which Vercel keeps for its free-plan retention period. There is no error tracker yet (see `docs/DECISIONS.md`).

## Free-tier limits that shape the design

| Limit | Effect | What happens when it is hit |
|---|---|---|
| The API starts cold after idle | First request is slower (seconds on Vercel, up to a minute on Render's free plan) | The page pings `/healthz` on load and shows "Waking the server" with real elapsed time when it is slow |
| Vercel runs code only while a request is open | No background worker | Serverless mode: a request that queues CRM writes finishes them before its response ends, and a GitHub Actions cron calls `/admin/outbox/drain` every 15 minutes for retries (see below) |
| Groq free tier rate limits | Extraction or reply fails with 429 | Gemini is tried next, then the rules extractor and templates, with a visible notice |
| Neon scales to zero | First query after idle is slow | Pool pre-ping; the waking state covers it |
| HubSpot free CRM | Default pipeline only, no custom unique properties | Upsert by searching the normalised phone; stage per tier is configurable |
| Upstash free commands per day | Rate limiter unavailable | Falls back to an in-process limiter and logs it |

## Decisions

The three to write up are in `docs/DECISIONS.md` with the others: the outbox, rule-based scoring and upsert by normalised phone.
