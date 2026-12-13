import { VisitorText } from "@/features/console/components/visitor-text";
import type { Line } from "@/features/console/reducer";
import type { SourceSpan } from "@/features/console/segments";
import { cn } from "@/lib/cn";

type TranscriptLineProps = {
  line: Line;
  number: number | null;
  spans: SourceSpan[];
  waitingForReply: boolean;
  isSourceOfActive: boolean;
  activeField: string | null;
  onActivate: (field: string | null) => void;
};

export function TranscriptLine({
  line,
  number,
  spans,
  waitingForReply,
  isSourceOfActive,
  activeField,
  onActivate,
}: TranscriptLineProps) {
  const isVisitor = line.role === "visitor";
  return (
    <li
      id={line.id ? `msg-${line.id}` : undefined}
      // The record's source links move focus here.
      tabIndex={line.id ? -1 : undefined}
      className={cn(
        "-mx-3 grid gap-x-4 gap-y-1 rounded-sm px-3 py-2 sm:grid-cols-[4.5rem_minmax(0,1fr)]",
        "transition-[background-color] duration-(--dur-hover) ease-out",
        isSourceOfActive && "bg-tint",
      )}
    >
      <div className="flex items-baseline gap-2 sm:flex-col sm:gap-0">
        <span className={cn("text-sm font-medium", isVisitor ? "text-ink" : "text-ink-2")}>
          {isVisitor ? "You" : "Agent"}
        </span>
        {number !== null && <span className="font-mono text-mono text-ink-2">msg {number}</span>}
      </div>
      <p className="text-chat break-words whitespace-pre-wrap text-ink">
        {isVisitor ? (
          <VisitorText text={line.body} spans={spans} activeField={activeField} onActivate={onActivate} />
        ) : line.body ? (
          line.body
        ) : waitingForReply ? (
          <span className="text-ink-2">Reading your message</span>
        ) : null}
      </p>
    </li>
  );
}
