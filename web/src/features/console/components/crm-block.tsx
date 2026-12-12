"use client";

import { useEffect, useId, useState } from "react";

import type { Lead } from "@/features/console/schema";
import { cn } from "@/lib/cn";
import { formatDateTime, formatIn, formatTime } from "@/lib/format";

const HANDOFF_REASON = {
  hot_lead: "a hot lead",
  requested: "the visitor asked for a person",
  not_understood: "the agent did not understand twice",
} as const;

type CrmBlockProps = { lead: Lead | null; crmLabel: string | null };

export function CrmBlock({ lead, crmLabel }: CrmBlockProps) {
  const titleId = useId();
  const crm = lead?.crm ?? null;
  const label = crm?.label ?? crmLabel;
  return (
    <section aria-labelledby={titleId} className="mt-6 border-t border-rule pt-5">
      <h3 id={titleId} className="text-h3">
        CRM {label && <span className="font-sans text-sm font-normal text-ink-2">{label}</span>}
      </h3>
      <p className="mt-2 max-w-prose text-sm text-ink" aria-live="polite">
        <CrmStatusText lead={lead} />
      </p>
      {crm?.status === "written" && (crm.contact_id || crm.deal_id) && (
        <p className="mt-1 font-mono text-mono text-ink-2">
          {crm.contact_id && <>contact {crm.contact_id}</>}
          {crm.contact_id && crm.deal_id && ", "}
          {crm.deal_id && <>deal {crm.deal_id}</>}
        </p>
      )}
      {lead?.handoff && (
        <p className="mt-3 text-sm text-ink-2">
          Sales was alerted at {formatTime(lead.handoff.created_at)}: {HANDOFF_REASON[lead.handoff.reason]}.
        </p>
      )}
    </section>
  );
}

function CrmStatusText({ lead }: { lead: Lead | null }) {
  const now = useNow(lead?.crm.status === "retrying");
  if (!lead) return <>Nothing is written until the visitor confirms their details.</>;
  const { crm } = lead;
  switch (crm.status) {
    case "not_queued":
      return lead.phase === "CONFIRM" ? (
        <>Waiting for the visitor to confirm. Nothing is written before that.</>
      ) : (
        <>Not written yet. The record goes to the CRM after the visitor confirms their details.</>
      );
    case "pending":
      return <>Queued: contact, deal and transcript note.</>;
    case "writing":
      return <>Writing the contact, deal and transcript note.</>;
    case "retrying":
      return (
        <>
          The CRM did not answer. Retrying, attempt {crm.attempts + 1} of {crm.max_attempts}
          {crm.next_attempt_at ? `, ${formatIn(crm.next_attempt_at, now)}` : ""}.
        </>
      );
    case "written":
      return <>Contact, deal and transcript note written{crm.written_at ? ` at ${formatTime(crm.written_at)}` : ""}.</>;
    case "failed":
      return (
        <>
          The CRM write failed {crm.max_attempts} times. The owner has been alerted, and the lead is safe in
          Parley&apos;s database.
        </>
      );
    default: {
      const unreachable: never = crm.status;
      return unreachable;
    }
  }
}

/**
 * "Written to CRM", stamped on the record's header once the write is confirmed. It sits in the
 * header so it lands in view however far down the record is scrolled.
 */
export function Stamp({ lead, landed, className }: { lead: Lead | null; landed: boolean; className?: string }) {
  const writtenAt = lead?.crm.status === "written" ? lead.crm.written_at : null;
  if (!writtenAt) return null;
  return (
    <div
      className={cn(
        "stamp pointer-events-none shrink-0 rounded-sm border-2 border-moss px-3 py-1.5 text-center",
        landed && "stamp-land",
        className,
      )}
    >
      <p className="font-display text-sm font-semibold text-moss-text">Written to CRM</p>
      <p className="font-mono text-xs text-moss-text">{formatDateTime(writtenAt)}</p>
    </div>
  );
}

/** The current time, refreshed every few seconds while a countdown is on screen. */
function useNow(ticking: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!ticking) return;
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 5000);
    return () => clearInterval(timer);
  }, [ticking]);
  return now;
}
