import type { Metadata } from "next";
import Link from "next/link";

import { SiteHeader } from "@/components/layout/site-header";
import { CountUp } from "@/components/motion/count-up";
import { TableScroller } from "@/components/ui/table-scroller";
import { drainQueue, setCrmFault } from "@/features/admin/actions";
import { adminApi } from "@/features/admin/api";
import { DailyChart } from "@/features/admin/components/daily-chart";
import { OutboxTable } from "@/features/admin/components/outbox-table";
import { HandoffList, LeadsTable } from "@/features/admin/components/recent-lists";
import { SubmitButton } from "@/features/admin/components/submit-button";
import { TierShare } from "@/features/admin/components/tier-share";
import type { Day, Summary } from "@/features/admin/schema";
import { formatDay } from "@/lib/format";

export const metadata: Metadata = {
  title: "Owner view",
  robots: { index: false, follow: false },
};

const WINDOW_DAYS = 14;

type PageProps = { searchParams: Promise<Record<string, string | string[] | undefined>> };

function firstParam(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function chartLabel(summary: Summary): string {
  const { tiers } = summary;
  return (
    `Conversations per day over the last ${summary.window_days} days, stacked by the tier each reached. ` +
    `${summary.conversations} in total: ${tiers.hot} hot, ${tiers.warm} warm, ${tiers.cold} cold, ` +
    `the rest not scored.`
  );
}

export default async function AdminPage({ searchParams }: PageProps) {
  const params = await searchParams;
  const notice = firstParam(params.notice)?.slice(0, 300);
  const cursor = firstParam(params.cursor);

  const [summary, outbox, handoffs, leads] = await Promise.all([
    adminApi.summary(WINDOW_DAYS),
    adminApi.outbox({ limit: 25, cursor }),
    adminApi.handoffs(8),
    adminApi.leads(12),
  ]);
  const now = Date.now();

  return (
    <>
      <SiteHeader sections="none" />
      <main id="main" className="px-5 py-8 md:px-8 md:py-10">
        <div>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-h2">Owner view</h1>
              <p className="mt-1 text-ink-2">Roshni Solar demo, last {WINDOW_DAYS} days, Pakistan time.</p>
            </div>
            {summary.ok && (
              <p className="text-sm text-ink-2">
                CRM: {summary.data.crm_label}. Model: {summary.data.llm}. Alerts: {summary.data.alerts}.
              </p>
            )}
          </div>

          {notice && (
            <p role="status" className="mt-5 rounded-sm bg-tint px-4 py-3 text-ink">
              {notice}
            </p>
          )}

          {!summary.ok ? (
            <ApiProblem message={summary.message} status={summary.status} />
          ) : (
            <>
              <dl className="mt-8 grid grid-cols-2 gap-x-8 gap-y-6 border-y border-rule py-6 sm:grid-cols-4">
                <Figure label="Conversations" value={summary.data.conversations} />
                <Figure label="Gave a phone number" value={summary.data.leads_with_phone} />
                <Figure label="Confirmed" value={summary.data.confirmed} />
                <Figure label="Handed to sales" value={summary.data.handoffs} />
              </dl>

              <div className="mt-10 grid grid-cols-1 gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
                <section aria-labelledby="daily-title">
                  <h2 id="daily-title" className="text-h3">
                    Conversations by day
                  </h2>
                  <p className="mt-1 text-sm text-ink-2">Stacked by the tier each reached. Hollow means not scored.</p>
                  <div className="mt-4">
                    <DailyChart days={summary.data.daily} label={chartLabel(summary.data)} />
                  </div>
                  <DailyTable days={summary.data.daily} />
                </section>

                <div className="flex flex-col gap-10">
                  <section aria-labelledby="tiers-title">
                    <h2 id="tiers-title" className="text-h3">
                      Tier share
                    </h2>
                    <TierShare tiers={summary.data.tiers} />
                  </section>

                  <section aria-labelledby="controls-title" className="border-t border-rule pt-6">
                    <h2 id="controls-title" className="text-h3">
                      Queue and demo controls
                    </h2>
                    <p className="mt-2 text-sm text-ink-2">
                      {summary.data.outbox.pending ?? 0} queued, {summary.data.outbox.dead ?? 0} failed for good.
                    </p>
                    <form action={drainQueue} className="mt-3">
                      <SubmitButton variant="secondary" pendingLabel="Processing">
                        Process the queue now
                      </SubmitButton>
                    </form>
                    <p className="mt-2 text-sm text-ink-2">
                      Runs every due write now instead of waiting for the worker or the 15-minute schedule.
                    </p>

                    <div className="mt-6">
                      <p className="font-medium text-ink">
                        Simulated CRM outage:{" "}
                        <span className={summary.data.crm_fault ? "text-ember-text" : "text-ink-2"}>
                          {summary.data.crm_fault ? "on" : "off"}
                        </span>
                      </p>
                      <p className="mt-1 text-sm text-ink-2">
                        While it is on, every CRM write fails with a simulated error, so you can watch the retries,
                        the alert after the last attempt, and a manual retry.
                      </p>
                      <form action={setCrmFault} className="mt-3">
                        <input type="hidden" name="enabled" value={summary.data.crm_fault ? "false" : "true"} />
                        <SubmitButton variant="secondary" pendingLabel="Switching">
                          {summary.data.crm_fault ? "Turn the outage off" : "Turn the outage on"}
                        </SubmitButton>
                      </form>
                    </div>
                  </section>
                </div>
              </div>
            </>
          )}

          <section aria-labelledby="outbox-title" className="mt-14">
            <h2 id="outbox-title" className="text-h3">
              CRM writes and sales alerts
            </h2>
            {outbox.ok ? (
              <OutboxTable rows={outbox.data.items} nextCursor={outbox.data.next_cursor} now={now} />
            ) : (
              <ApiProblem message={outbox.message} status={outbox.status} />
            )}
          </section>

          <div className="mt-14 grid grid-cols-1 gap-x-12 gap-y-14 lg:grid-cols-2">
            <section aria-labelledby="handoffs-title">
              <h2 id="handoffs-title" className="text-h3">
                Hand-offs to sales
              </h2>
              {handoffs.ok ? (
                <HandoffList rows={handoffs.data} />
              ) : (
                <ApiProblem message={handoffs.message} status={handoffs.status} />
              )}
            </section>
            <section aria-labelledby="leads-title">
              <h2 id="leads-title" className="text-h3">
                Recent leads
              </h2>
              {leads.ok ? <LeadsTable rows={leads.data} /> : <ApiProblem message={leads.message} status={leads.status} />}
            </section>
          </div>
        </div>
      </main>
    </>
  );
}

function Figure({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <dt className="text-sm text-ink-2">{label}</dt>
      <dd className="mt-1 font-mono text-h2 text-ink">
        <CountUp value={value} />
      </dd>
    </div>
  );
}

function DailyTable({ days }: { days: Day[] }) {
  return (
    <details className="mt-3 text-sm">
      <summary className="inline-flex min-h-11 cursor-pointer items-center text-ink-2 hover:text-ink">
        Show the numbers
      </summary>
      <TableScroller label="Conversations per day by tier">
        <table className="mt-2 w-full min-w-md">
          <caption className="sr-only">Conversations per day by tier</caption>
          <thead>
            <tr className="border-b border-ink text-left">
              <th scope="col" className="py-1.5 pr-4 font-medium">Day</th>
              <th scope="col" className="py-1.5 pr-4 text-right font-medium">Conversations</th>
              <th scope="col" className="py-1.5 pr-4 text-right font-medium">Hot</th>
              <th scope="col" className="py-1.5 pr-4 text-right font-medium">Warm</th>
              <th scope="col" className="py-1.5 text-right font-medium">Cold</th>
            </tr>
          </thead>
          <tbody className="tabular font-mono text-mono">
            {days.map((day) => (
              <tr key={day.day} className="border-b border-rule">
                <th scope="row" className="py-1.5 pr-4 text-left font-sans font-normal text-ink-2">
                  {formatDay(day.day)}
                </th>
                <td className="py-1.5 pr-4 text-right">{day.conversations}</td>
                <td className="py-1.5 pr-4 text-right">{day.hot}</td>
                <td className="py-1.5 pr-4 text-right">{day.warm}</td>
                <td className="py-1.5 text-right">{day.cold}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableScroller>
    </details>
  );
}

function ApiProblem({ message, status }: { message: string; status: number | null }) {
  return (
    <p role="alert" className="mt-4 rounded-sm bg-tint px-4 py-3 text-ink">
      {message}
      {status !== null && <span className="ml-2 font-mono text-mono text-ink-2">HTTP {status}</span>}{" "}
      <Link href="/admin" className="ml-2 underline decoration-rule underline-offset-4 hover:decoration-ember">
        Reload
      </Link>
    </p>
  );
}
