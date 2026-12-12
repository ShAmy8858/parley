import type { OutboxRow } from "@/features/admin/schema";

/** What the owner reads after pressing Retry. The API tried the row once and sent back its state. */
export function retryNotice(row: Pick<OutboxRow, "kind" | "ref" | "status" | "attempts">): string {
  const what = row.kind === "crm_sync" ? "CRM write" : "sales alert";
  switch (row.status) {
    case "done":
      return `Retried ${row.ref}: ${row.kind === "crm_sync" ? "written" : "sent"}.`;
    case "in_flight":
      return `Retried ${row.ref}: the ${what} is still running. Reload in a minute to see how it went.`;
    case "dead":
      return `Retried ${row.ref}: the ${what} failed again. Its error is in the table.`;
    case "pending":
      return row.attempts === 0
        ? `Retried ${row.ref}: the ${what} is queued and runs within a minute.`
        : `Retried ${row.ref}: the ${what} failed again and will try again on its own. Its error is in the table.`;
  }
}
