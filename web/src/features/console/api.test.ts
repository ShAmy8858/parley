import { describe, expect, it } from "vitest";

import { parseChatEvent } from "@/features/console/api";
import { nextPollDelay } from "@/features/console/polling";
import type { Crm } from "@/features/console/schema";

describe("parseChatEvent", () => {
  it("validates each event against its shape", () => {
    expect(parseChatEvent("token", '{"text":"Hi"}')).toEqual({ type: "token", text: "Hi" });
    expect(parseChatEvent("notice", '{"code":"model_unavailable","message":"Fallback."}')).toEqual({
      type: "notice",
      code: "model_unavailable",
      message: "Fallback.",
    });
  });

  it("drops unknown events, bad JSON and wrong shapes instead of throwing", () => {
    expect(parseChatEvent("ping", "{}")).toBeNull();
    expect(parseChatEvent("token", "{not json")).toBeNull();
    expect(parseChatEvent("token", '{"text":3}')).toBeNull();
  });
});

const CRM: Crm = {
  provider: "demo",
  label: "Demo CRM",
  status: "pending",
  attempts: 0,
  max_attempts: 5,
  next_attempt_at: null,
  written_at: null,
  contact_id: null,
  deal_id: null,
};

describe("nextPollDelay", () => {
  it("checks often at first, then less often", () => {
    expect(nextPollDelay(CRM, 0, 0)).toBe(2000);
    expect(nextPollDelay(CRM, 0, 40)).toBe(5000);
  });

  it("waits for a scheduled retry, within bounds", () => {
    const now = Date.parse("2026-12-01T09:00:00Z");
    const retrying = (seconds: number): Crm => ({
      ...CRM,
      status: "retrying",
      next_attempt_at: new Date(now + seconds * 1000).toISOString(),
    });
    expect(nextPollDelay(retrying(10), now, 0)).toBe(11_000);
    expect(nextPollDelay(retrying(3600), now, 0)).toBe(30_000);
    expect(nextPollDelay(retrying(-5), now, 0)).toBe(2000);
  });
});
