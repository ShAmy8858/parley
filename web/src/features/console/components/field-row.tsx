import type { CSSProperties } from "react";

import type { Field } from "@/features/console/schema";
import { cn } from "@/lib/cn";

type FieldRowProps = {
  field: Field;
  messageNumber: number | null;
  fresh: boolean;
  active: boolean;
  onActivate: (field: string | null) => void;
  onShowSource: (field: Field) => void;
};

/** One line of the record: the CRM field name, its value, and the message it came from. */
export function FieldRow({ field, messageNumber, fresh, active, onActivate, onShowSource }: FieldRowProps) {
  const display = field.display;
  return (
    <div
      className={cn(
        "-mx-2 grid grid-cols-[9.5rem_minmax(0,1fr)_auto] items-baseline gap-x-3 rounded-sm px-2 py-0.5 md:py-2",
        // Name column: wide on a phone's full-width sheet, narrower in the tablet's half split.
        "sm:grid-cols-[11rem_minmax(0,1fr)_auto] md:grid-cols-[8.75rem_minmax(0,1fr)_auto] lg:grid-cols-[11rem_minmax(0,1fr)_auto]",
        "transition-[background-color] duration-(--dur-hover) ease-out",
        active && "bg-tint",
      )}
      onMouseEnter={() => field.source && onActivate(field.name)}
      onMouseLeave={() => onActivate(null)}
    >
      <dt className="truncate font-mono text-mono text-ink-2" title={field.label}>
        {field.name}
      </dt>
      <dd className="min-w-0 font-mono text-mono break-words text-ink">
        {display ? (
          <span
            key={display}
            className={cn("inline-block", fresh && "type-in")}
            style={fresh ? ({ "--chars": Array.from(display).length } as CSSProperties) : undefined}
          >
            {display}
          </span>
        ) : (
          <>
            <span aria-hidden="true" className="text-ink-2">
              -
            </span>
            <span className="sr-only">not captured yet</span>
          </>
        )}
      </dd>
      <dd className="text-right">
        {field.source && messageNumber !== null && (
          <button
            type="button"
            className="inline-flex min-h-11 items-center font-mono text-mono text-ink-2 underline decoration-rule underline-offset-4 hover:text-ink hover:decoration-ember md:min-h-6"
            onFocus={() => onActivate(field.name)}
            onBlur={() => onActivate(null)}
            onClick={() => onShowSource(field)}
            aria-label={`msg ${messageNumber}: show where ${field.label} came from`}
          >
            msg {messageNumber}
          </button>
        )}
      </dd>
    </div>
  );
}
