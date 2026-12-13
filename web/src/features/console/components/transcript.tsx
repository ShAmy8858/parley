"use client";

import { Info } from "lucide-react";
import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/button";
import { STARTERS } from "@/content/starters";
import { TranscriptLine } from "@/features/console/components/transcript-line";
import type { Line } from "@/features/console/reducer";
import type { Lead } from "@/features/console/schema";
import type { SourceSpan } from "@/features/console/segments";
import { useElapsedSeconds, type HealthState } from "@/features/console/use-health";

type TranscriptProps = {
  lines: Line[];
  lead: Lead | null;
  messageNumbers: Map<string, number>;
  waitingForReply: boolean;
  health: HealthState;
  notice: string | null;
  showStarters: boolean;
  onStarter: (text: string) => void;
  activeField: string | null;
  onActivate: (field: string | null) => void;
};

/** Source spans of the record's fields, grouped by the message they came from. */
function spansByMessage(lead: Lead | null): Map<string, SourceSpan[]> {
  const byMessage = new Map<string, SourceSpan[]>();
  for (const field of lead?.fields ?? []) {
    if (!field.source) continue;
    const { message_id, start, end, quote } = field.source;
    byMessage.set(message_id, [...(byMessage.get(message_id) ?? []), { field: field.name, start, end, quote }]);
  }
  return byMessage;
}

export function Transcript({
  lines,
  lead,
  messageNumbers,
  waitingForReply,
  health,
  notice,
  showStarters,
  onStarter,
  activeField,
  onActivate,
}: TranscriptProps) {
  const scroller = useRef<HTMLDivElement>(null);
  const spans = spansByMessage(lead);
  const activeSource = activeField ? lead?.fields.find((field) => field.name === activeField)?.source : null;
  const lastBody = lines.at(-1)?.body;

  // Follow the conversation as it grows, unless the visitor has scrolled up to read.
  const pinned = useRef(true);
  useEffect(() => {
    const element = scroller.current;
    if (element && pinned.current) element.scrollTop = element.scrollHeight;
  }, [lines.length, lastBody, notice]);

  return (
    <div
      ref={scroller}
      onScroll={(event) => {
        const element = event.currentTarget;
        pinned.current = element.scrollHeight - element.scrollTop - element.clientHeight < 48;
      }}
      data-lenis-prevent
      className="min-h-0 flex-1 overflow-y-auto px-5 py-5 md:px-8"
    >
      {health.kind === "waking" && <WakingLine since={health.since} />}
      <ol aria-label="Conversation" className="flex flex-col gap-3">
        {lines.map((line) => (
          <TranscriptLine
            key={line.key}
            line={line}
            number={line.role === "visitor" && line.id ? (messageNumbers.get(line.id) ?? null) : null}
            spans={line.id ? (spans.get(line.id) ?? []) : []}
            waitingForReply={waitingForReply}
            isSourceOfActive={Boolean(activeSource && line.id === activeSource.message_id)}
            activeField={activeField}
            onActivate={onActivate}
          />
        ))}
      </ol>
      {showStarters && (
        <div className="mt-6 sm:pl-22">
          <p className="text-sm text-ink-2">Or start with one of these:</p>
          <ul className="mt-2 flex flex-col items-start gap-2">
            {STARTERS.map((starter) => (
              <li key={starter}>
                <Button
                  variant="secondary"
                  className="h-auto min-h-11 py-2 text-left font-normal whitespace-normal [--fill-scale:28]"
                  onClick={() => onStarter(starter)}
                >
                  {starter}
                </Button>
              </li>
            ))}
          </ul>
        </div>
      )}
      {notice && (
        <p role="status" className="mt-4 flex gap-2 rounded-sm bg-tint px-3 py-2 text-sm text-ink-2">
          <Info aria-hidden="true" className="mt-0.5 size-4 shrink-0" strokeWidth={1.75} />
          {notice}
        </p>
      )}
    </div>
  );
}

/** A cold start takes up to a minute; past this, say plainly that the server may be down. */
const DOWN_AFTER_SECONDS = 90;

function WakingLine({ since }: { since: number }) {
  const seconds = useElapsedSeconds(since);
  const down = seconds >= DOWN_AFTER_SECONDS;
  const minutes = Math.floor(seconds / 60);
  return (
    <p role="status" className="mb-4 flex gap-2 rounded-sm bg-tint px-3 py-2 text-sm text-ink-2">
      <Info aria-hidden="true" className="mt-0.5 size-4 shrink-0" strokeWidth={1.75} />
      {down ? (
        <span>
          The server has not answered for {minutes < 2 ? "over a minute" : `${minutes} minutes`} and may be down.
          The page keeps trying, so you can leave it open or come back later.
        </span>
      ) : (
        <span>
          Waking the server. The free host sleeps when nobody is using it, so the first answer can take up to
          a minute.{" "}
          <span aria-hidden="true" className="tabular">
            {seconds} s so far.
          </span>
        </span>
      )}
    </p>
  );
}
