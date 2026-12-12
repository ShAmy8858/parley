import type { Crm, CrmStatus } from "@/features/console/schema";

/** CRM states that will change on their own, so the record keeps checking. */
export const WAITING_STATUSES: ReadonlySet<CrmStatus> = new Set(["pending", "writing", "retrying"]);

export const MAX_POLLS = 90;
const FAST_MS = 2000;
const SLOW_MS = 5000;
const FAST_POLLS = 15;
const MAX_WAIT_MS = 30_000;

/**
 * How long to wait before the next record check. Quick at first, slower after a while, and
 * when a retry is scheduled, just after it is due.
 */
export function nextPollDelay(crm: Crm, now: number, polls: number): number {
  if (crm.status === "retrying" && crm.next_attempt_at) {
    const due = new Date(crm.next_attempt_at).getTime() - now + 1000;
    return Math.min(MAX_WAIT_MS, Math.max(FAST_MS, due));
  }
  return polls < FAST_POLLS ? FAST_MS : SLOW_MS;
}
