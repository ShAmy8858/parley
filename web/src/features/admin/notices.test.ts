import { describe, expect, it } from "vitest";

import { retryNotice } from "@/features/admin/notices";

const crm = { kind: "crm_sync", ref: "P-7KQ2", attempts: 1 } as const;

describe("retryNotice", () => {
  it("says written only when the write reached the CRM", () => {
    expect(retryNotice({ ...crm, status: "done" })).toBe("Retried P-7KQ2: written.");
    expect(retryNotice({ ...crm, kind: "handoff_alert", status: "done" })).toBe("Retried P-7KQ2: sent.");
  });

  it("tells a fresh failure apart from a write still waiting its turn", () => {
    expect(retryNotice({ ...crm, status: "pending" })).toContain("failed again and will try again on its own");
    expect(retryNotice({ ...crm, status: "pending", attempts: 0 })).toContain("is queued");
    expect(retryNotice({ ...crm, status: "dead" })).toContain("failed again");
  });

  it("does not claim a result for a write still running", () => {
    const notice = retryNotice({ ...crm, status: "in_flight" });
    expect(notice).toContain("still running");
    expect(notice).not.toMatch(/written|failed/);
  });
});
