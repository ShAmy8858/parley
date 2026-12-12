import { describe, expect, it } from "vitest";

import { consoleReducer, initialState, visitorNumbers, type ConsoleState } from "@/features/console/reducer";
import type { Crm, Lead } from "@/features/console/schema";

const KEY = { id: "c1", token: "t1" };

function lead(crm: Partial<Crm> = {}, version = 1): Lead {
  return {
    conversation_id: "c1",
    ref: "P-ABC123",
    phase: "COLLECT",
    status: "collecting",
    fields: [],
    captured: 0,
    total: 7,
    service_area: null,
    estimate: null,
    score: null,
    crm: {
      provider: "demo",
      label: "Demo CRM (in memory)",
      status: "not_queued",
      attempts: 0,
      max_attempts: 5,
      next_attempt_at: null,
      written_at: null,
      contact_id: null,
      deal_id: null,
      ...crm,
    },
    handoff: null,
    version,
  };
}

function run(state: ConsoleState, ...actions: Parameters<typeof consoleReducer>[1][]): ConsoleState {
  return actions.reduce(consoleReducer, state);
}

describe("consoleReducer", () => {
  it("streams a reply into the pending agent line and settles it", () => {
    const state = run(
      initialState("Salaam."),
      { type: "send", text: "bill 45k", key: "v1" },
      { type: "meta", conversation: KEY, visitorMessageId: "m1" },
      { type: "token", text: "45,000 " },
      { type: "token", text: "rupay." },
    );
    expect(state.request).toEqual({ kind: "streaming" });
    expect(state.lines.map((line) => [line.role, line.body])).toEqual([
      ["agent", "Salaam."],
      ["visitor", "bill 45k"],
      ["agent", "45,000 rupay."],
    ]);

    const done = consoleReducer(state, { type: "done", agentMessageId: "m2", reply: "45,000 rupay.", lead: lead() });
    expect(done.request).toEqual({ kind: "idle" });
    expect(done.lines.at(-1)).toEqual({ key: "m2", id: "m2", role: "agent", body: "45,000 rupay." });
    expect(done.lines[1]?.id).toBe("m1");
    expect(done.conversation).toEqual(KEY);
  });

  it("a replace swaps the streamed text for the checked reply", () => {
    const state = run(
      initialState("Salaam."),
      { type: "send", text: "hi", key: "v1" },
      { type: "token", text: "It costs PKR 1 lakh" },
      { type: "replace", text: "What is your monthly bill?" },
    );
    expect(state.lines.at(-1)?.body).toBe("What is your monthly bill?");
  });

  it("a failure before the message was stored removes it and keeps the draft", () => {
    const state = run(
      initialState("Salaam."),
      { type: "send", text: "bill 45k", key: "v1" },
      { type: "fail", message: "Could not reach the server.", draft: "bill 45k" },
    );
    expect(state.lines).toHaveLength(1);
    expect(state.request).toEqual({ kind: "failed", message: "Could not reach the server.", draft: "bill 45k" });
  });

  it("a failure after the message was stored keeps the visitor's line", () => {
    const state = run(
      initialState("Salaam."),
      { type: "send", text: "bill 45k", key: "v1" },
      { type: "meta", conversation: KEY, visitorMessageId: "m1" },
      { type: "fail", message: "The reply failed part way.", draft: "bill 45k" },
    );
    expect(state.lines.map((line) => line.role)).toEqual(["agent", "visitor"]);
  });

  it("lands the stamp only when the write is seen to finish during the visit", () => {
    const pending = run(initialState("Salaam."), { type: "lead", lead: lead({ status: "pending" }), newFields: [] });
    const written = consoleReducer(pending, { type: "poll", lead: lead({ status: "written" }) });
    expect(written.stampLanded).toBe(true);

    const restored = consoleReducer(initialState("Salaam."), {
      type: "restore",
      conversation: KEY,
      messages: [],
      lead: lead({ status: "written" }),
    });
    expect(restored.stampLanded).toBe(false);
  });

  it("ignores a poll that is older than the record on screen", () => {
    const current = run(initialState("Salaam."), { type: "lead", lead: lead({}, 5), newFields: [] });
    expect(consoleReducer(current, { type: "poll", lead: lead({}, 4) })).toBe(current);
  });

  it("numbers stored visitor messages from 1", () => {
    const state = run(
      initialState("Salaam."),
      { type: "send", text: "one", key: "v1" },
      { type: "meta", conversation: KEY, visitorMessageId: "m1" },
      { type: "done", agentMessageId: "a1", reply: "ok", lead: lead() },
      { type: "send", text: "two", key: "v2" },
      { type: "meta", conversation: KEY, visitorMessageId: "m3" },
    );
    expect([...visitorNumbers(state.lines)]).toEqual([
      ["m1", 1],
      ["m3", 2],
    ]);
  });
});
