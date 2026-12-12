import { randomBytes } from "node:crypto";

import { defineConfig, devices } from "@playwright/test";

import { E2E_ADMIN } from "./tests/e2e/helpers";

/**
 * End-to-end runs build the site and start the real API with the rule-based reader, the
 * in-memory CRM and a fresh SQLite file: no network, no keys. Ports differ from `pnpm dev`
 * so a running dev setup is not disturbed.
 */
const API_PORT = 8010;
const WEB_PORT = 3010;
const API_URL = `http://localhost:${API_PORT}`;
const WEB_URL = `http://localhost:${WEB_PORT}`;

// Fresh for every run: only the two servers started below use them, so nothing that
// looks like a credential is written into the repository.
const ADMIN_TOKEN = randomBytes(32).toString("base64url");
const CONVERSATION_SECRET = randomBytes(32).toString("base64url");

const next = "node ./node_modules/next/dist/bin/next";

// Locally, PW_CHANNEL=chrome runs the suite in an installed Google Chrome instead of
// Playwright's own Chromium build. CI leaves it unset.
const channel = process.env.PW_CHANNEL ? { channel: process.env.PW_CHANNEL } : {};

export default defineConfig({
  testDir: "tests/e2e",
  fullyParallel: false,
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  timeout: 60_000,
  expect: { timeout: 15_000 },
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : "list",
  use: { baseURL: WEB_URL, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], ...channel, viewport: { width: 1440, height: 900 } } },
    { name: "mobile", use: { ...devices["Pixel 7"], ...channel }, testIgnore: /admin\.spec/ },
  ],
  webServer: [
    {
      command: "node tests/e2e/start-api.mjs",
      url: `${API_URL}/readyz`,
      timeout: 120_000,
      reuseExistingServer: false,
      env: {
        E2E_API_PORT: String(API_PORT),
        ENVIRONMENT: "test",
        DATABASE_URL: "sqlite+aiosqlite:///./e2e.db",
        WEB_ORIGINS: WEB_URL,
        PUBLIC_WEB_URL: WEB_URL,
        CONVERSATION_SECRET,
        ADMIN_TOKEN,
        GROQ_API_KEY: "",
        GEMINI_API_KEY: "",
        HUBSPOT_TOKEN: "",
        ALERT_WEBHOOK_URL: "",
        RATE_LIMIT_PER_MINUTE: "600",
        RATE_LIMIT_PER_DAY: "10000",
        OUTBOX_POLL_SECONDS: "1",
      },
    },
    {
      command: `${next} build && ${next} start --port ${WEB_PORT}`,
      url: WEB_URL,
      timeout: 300_000,
      reuseExistingServer: false,
      env: {
        NEXT_DIST_DIR: ".next-e2e",
        NEXT_TELEMETRY_DISABLED: "1",
        NEXT_PUBLIC_API_URL: API_URL,
        NEXT_PUBLIC_SITE_URL: WEB_URL,
        PARLEY_API_URL: API_URL,
        ADMIN_TOKEN,
        ADMIN_USER: E2E_ADMIN.username,
        ADMIN_PASSWORD: E2E_ADMIN.password,
      },
    },
  ],
});
