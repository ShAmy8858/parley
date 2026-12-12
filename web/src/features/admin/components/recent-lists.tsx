import { TableScroller } from "@/components/ui/table-scroller";
import { TierMark } from "@/components/ui/tier-mark";
import type { HandoffRow, LeadRow } from "@/features/admin/schema";
import { formatDateTime } from "@/lib/format";

const REASON: Record<string, string> = {
  hot_lead: "Hot lead",
  requested: "Asked for a person",
  not_understood: "Not understood twice",
};

export function HandoffList({ rows }: { rows: HandoffRow[] }) {
  if (rows.length === 0) {
    return <p className="mt-3 text-ink-2">No hand-offs yet. Hot leads and requests for a person appear here.</p>;
  }
  return (
    <ul className="mt-3 divide-y divide-rule border-y border-rule">
      {rows.map((row) => (
        <li key={row.id} className="py-3">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4">
            <p className="text-ink">
              <span className="font-medium">{REASON[row.reason] ?? row.reason}</span>
              {": "}
              {row.name ?? "no name"}, {row.phone ?? "no number"}
            </p>
            <p className="text-sm text-ink-2">
              <span className="font-mono text-mono">{row.ref}</span>, {formatDateTime(row.created_at)}
            </p>
          </div>
          <p className="mt-1 text-sm text-ink-2">{row.summary}</p>
        </li>
      ))}
    </ul>
  );
}

export function LeadsTable({ rows }: { rows: LeadRow[] }) {
  if (rows.length === 0) {
    return <p className="mt-3 text-ink-2">No conversations yet. Leads appear here as soon as someone writes.</p>;
  }
  return (
    <TableScroller label="Most recent leads" className="mt-3">
      <table className="w-full min-w-xl text-sm">
        <caption className="sr-only">Most recent leads</caption>
        <thead>
          <tr className="border-b border-ink text-left">
            <th scope="col" className="py-2 pr-4 font-medium">Lead</th>
            <th scope="col" className="py-2 pr-4 font-medium">City</th>
            <th scope="col" className="py-2 pr-4 text-right font-medium">Score</th>
            <th scope="col" className="py-2 pr-4 font-medium">Status</th>
            <th scope="col" className="py-2 font-medium">Updated</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.ref} className="border-b border-rule align-top">
              <td className="py-2.5 pr-4">
                <span className="text-ink">{row.name ?? "No name yet"}</span>
                <span className="block font-mono text-mono text-ink-2">
                  {row.ref}
                  {row.phone ? `, ${row.phone}` : ""}
                </span>
              </td>
              <td className="py-2.5 pr-4 text-ink-2">{row.city ?? "-"}</td>
              <td className="py-2.5 pr-4 text-right">
                {row.score !== null && row.tier ? (
                  <span className="inline-flex items-center gap-2">
                    <span className="tabular font-mono text-mono text-ink">{row.score}</span>
                    <TierMark tier={row.tier} />
                  </span>
                ) : (
                  <span className="text-ink-2">-</span>
                )}
              </td>
              <td className="py-2.5 pr-4 text-ink-2">
                {row.status.replace("_", " ")}, {row.channel}
              </td>
              <td className="py-2.5 whitespace-nowrap text-ink-2">{formatDateTime(row.updated_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableScroller>
  );
}
