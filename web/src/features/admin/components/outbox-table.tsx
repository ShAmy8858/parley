import Link from "next/link";

import { TableScroller } from "@/components/ui/table-scroller";
import { retryWrite } from "@/features/admin/actions";
import { SubmitButton } from "@/features/admin/components/submit-button";
import type { OutboxRow } from "@/features/admin/schema";
import { cn } from "@/lib/cn";
import { formatDateTime, formatIn } from "@/lib/format";

type RowState = { label: string; dot: string; needsAttention: boolean; canRetry: boolean };

function rowState(row: OutboxRow): RowState {
  switch (row.status) {
    case "dead":
      return { label: "Failed", dot: "bg-ember", needsAttention: true, canRetry: true };
    case "pending":
      return row.attempts > 0
        ? { label: "Retrying", dot: "bg-ember", needsAttention: true, canRetry: true }
        : { label: "Queued", dot: "bg-dust", needsAttention: false, canRetry: false };
    case "in_flight":
      return { label: "Running", dot: "bg-ink-2", needsAttention: false, canRetry: false };
    case "done":
      return {
        label: row.kind === "crm_sync" ? "Written" : "Sent",
        dot: "bg-moss",
        needsAttention: false,
        canRetry: false,
      };
    default: {
      const unreachable: never = row.status;
      return unreachable;
    }
  }
}

const KIND_LABEL: Record<OutboxRow["kind"], string> = { crm_sync: "CRM write", handoff_alert: "Sales alert" };
const KIND_OBJECT: Record<OutboxRow["kind"], string> = { crm_sync: "the CRM write", handoff_alert: "the sales alert" };

function when(row: OutboxRow, now: number): string {
  if (row.status === "done" && row.completed_at) return formatDateTime(row.completed_at);
  if (row.status === "pending" && row.next_attempt_at) return `next try ${formatIn(row.next_attempt_at, now)}`;
  return formatDateTime(row.updated_at);
}

/** Queued CRM writes and sales alerts, the ones needing attention first. */
export function OutboxTable({ rows, nextCursor, now }: { rows: OutboxRow[]; nextCursor: string | null; now: number }) {
  if (rows.length === 0) {
    return <p className="mt-3 text-ink-2">No writes waiting. Everything has reached the CRM.</p>;
  }
  const sorted = [...rows].sort(
    (a, b) => Number(rowState(b).needsAttention) - Number(rowState(a).needsAttention),
  );
  return (
    <>
      <TableScroller label="CRM writes and sales alerts" className="mt-3">
        <table className="w-full min-w-3xl text-sm">
          <caption className="sr-only">CRM writes and sales alerts, the ones needing attention first</caption>
          <thead>
            <tr className="border-b border-ink text-left">
              <th scope="col" className="py-2 pr-4 font-medium">Lead</th>
              <th scope="col" className="py-2 pr-4 font-medium">What</th>
              <th scope="col" className="py-2 pr-4 font-medium">Status</th>
              <th scope="col" className="py-2 pr-4 text-right font-medium">Attempts</th>
              <th scope="col" className="py-2 pr-4 font-medium">When</th>
              <th scope="col" className="py-2 pr-4 font-medium">Last error</th>
              <th scope="col" className="py-2 font-medium">
                <span className="sr-only">Action</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((row) => {
              const state = rowState(row);
              return (
                <tr key={row.id} className={cn("border-b border-rule align-top", state.needsAttention && "bg-tint")}>
                  <td className="py-2.5 pr-4">
                    <span className="font-mono text-mono text-ink">{row.ref}</span>
                    <span className="block text-ink-2">{row.lead_name ?? "No name yet"}</span>
                  </td>
                  <td className="py-2.5 pr-4 text-ink">{KIND_LABEL[row.kind]}</td>
                  <td className="py-2.5 pr-4">
                    <span className="inline-flex items-center gap-1.5 text-ink">
                      <span aria-hidden="true" className={cn("size-2 rounded-full", state.dot)} />
                      {state.label}
                    </span>
                  </td>
                  <td className="tabular py-2.5 pr-4 text-right font-mono text-mono text-ink">
                    {row.attempts} of {row.max_attempts}
                  </td>
                  <td className="py-2.5 pr-4 whitespace-nowrap text-ink-2">{when(row, now)}</td>
                  <td className="max-w-xs py-2.5 pr-4 text-ink-2">
                    {row.last_error ? (
                      <span className="line-clamp-2 break-words" title={row.last_error}>
                        {row.last_error}
                      </span>
                    ) : (
                      <span className="sr-only">none</span>
                    )}
                  </td>
                  <td className="py-2 text-right">
                    {state.canRetry && (
                      <form action={retryWrite}>
                        <input type="hidden" name="id" value={row.id} />
                        <SubmitButton
                          variant="secondary"
                          size="sm"
                          pendingLabel="Retrying"
                          aria-label={`Retry ${KIND_OBJECT[row.kind]} for ${row.ref}`}
                        >
                          Retry
                        </SubmitButton>
                      </form>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </TableScroller>
      {nextCursor && (
        <p className="mt-3 text-sm">
          <Link href={`/admin?cursor=${encodeURIComponent(nextCursor)}`} className="text-ink underline underline-offset-4">
            Show older writes
          </Link>
        </p>
      )}
    </>
  );
}
