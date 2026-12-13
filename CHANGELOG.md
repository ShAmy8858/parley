# Changelog

All notable changes to Parley. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed

- The language models answer again. Groq retired the two Llama models Parley used, and the Gemini API now refuses a client deadline under 10 seconds, so every model call failed and the rules and templates answered alone. The defaults are now `openai/gpt-oss-120b` (reading), `openai/gpt-oss-20b` (replies) and `gemini-3.5-flash-lite` (fallback), with low reasoning effort for the gpt-oss models, a 1024-token output cap (reasoning counts against it) and a 10-second floor on Gemini's client deadline.
- Streamed replies from Gemini 3, which arrive as lists of content blocks, were dropped; they are now read.

### Added

- A home page around the demo, following the PRD's design and the design skill's section 8. The first screen says what Parley does, beside a canvas drawing of real test-set messages turning into a lead record, their source words underlined in Ember. Below it: a band of test-set messages with the words Parley quotes and the field each fills, the console, a "How it works" scene that pins a record beside six steps, screenshots of the record and the owner view, and the scoring rules with the test-set result.
- Motion on the home page: smooth scrolling (Lenis), a hero entrance, fill buttons, heading and block reveals, count-ups of real figures, a pausable marquee and tilted product shots. The console keeps exactly the PRD's motion, the owner view gets only functional motion, and reduced motion turns all of it off (decision 18). The pinned scene uses CSS sticky rather than GSAP, whose licence is not open source (decision 25).
- `app.cli export-content` also writes `showcase.json`: the drawing's and the band's messages with the spans the rule-based reader finds in them, so the page shows what the reader really does.
- Accessibility checks of every home-page section in both themes, and end-to-end tests for the pause controls, reduced motion and the pinned scene.
- Live at https://parley-ebon-mu.vercel.app, with the API at https://parley-uza6.vercel.app, both on Vercel's free plan.
- The API runs on Vercel Functions, so the whole project deploys without a payment method. `pyproject.toml` names the entrypoint and a build step that applies the migrations on production deploys, and `vercel.json` places the function in Singapore. Serverless mode, switched on by Vercel's `VERCEL=1`, skips the background worker: the chat turn that queues CRM writes finishes them after its reply, and Telegram updates are answered before the webhook returns.

### Changed

- The console is the home page's "Try it" section and still fills the screen; its title is now an h2 under the page's h1.
- On a phone, a record field's source link closes the sheet, shows the message with the whole console on screen and moves focus to it, instead of returning focus to the record button.
- Every page shares one content edge with the header and the console, including the privacy, error and owner pages.
- The owner view's chart uses ECharts themes built from the shared palette, and its bars grow once on load.
- The README screenshots were retaken.
- The eval publishes a model score only when the model answered every case itself, and its result names any case the rules answered instead. The model with the rules scores 40 of 40.
- The runbook deploys the API to Vercel (Render asks for a payment method first; it stays documented) and uses a HubSpot service key, which replaced private apps.
- The privacy page names Vercel as the host of the site and the API.

## [0.1.0] - 2026-12-12

First complete build of the PRD. Not deployed yet.

### Added

- Web demo: the conversation on the left and the lead record on the right, filling in as the visitor writes. Each field shows the message it came from, and the words are underlined in Ember in that message. On phones the record is a sheet docked under the composer.
- Agent: English and Roman Urdu. The model (Groq, with Gemini as the fallback) reads each message and phrases the reply; a state machine in code decides the next question. A rule-based reader and written templates take over when no model is available.
- Estimate (system size, cost, payback) from a calculator, and a 0 to 100 score from written rules, both shown on the page with their inputs.
- CRM writes through an outbox: contact upserted by phone, deal in the tier's stage and a transcript note in HubSpot, with retries, dead-lettering and a Slack or Discord alert. An in-memory demo CRM is used when no HubSpot token is set.
- Handoff to a person for hot leads, on request, or after two misunderstood messages.
- Telegram channel on the same engine, with Telegram's share-my-number button.
- Owner view at `/admin`: counts, conversations by day, tier share, the outbox with a retry that runs at once and reports how it went, recent handoffs and leads, a "process the queue now" button and a simulated CRM outage switch.
- A 40-message Roman Urdu eval set with a runner, and its result on the page.
- Request, audit and job-run logs as JSON; `/healthz` and `/readyz`.
- `GET /admin/client-ip` to set `TRUSTED_PROXY_HOPS` after a deploy.
- Dockerfile, Render blueprint, CI (lint, types, tests on SQLite and Postgres, build, end-to-end, audits, secret scan), a 15-minute outbox cron and Dependabot.
- Docs: architecture, design, decisions, runbook and security.

### Security

- PostCSS pinned by Next.js 15 overridden to 8.5.35 for four advisories (build-time only).
- The rate limiter reads `X-Forwarded-For` from the right by a configured hop count, so a forged header cannot dodge it.
