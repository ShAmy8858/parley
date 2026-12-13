"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { ChevronUp, X } from "lucide-react";
import type { ReactNode } from "react";

import { tierLabel } from "@/components/ui/tier-mark";
import type { Lead } from "@/features/console/schema";

type MobileRecordProps = {
  lead: Lead | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Called as the sheet closes, before focus goes back to the button; may prevent that. */
  onCloseAutoFocus?: (event: Event) => void;
  stamp: ReactNode;
  children: ReactNode;
};

function dockSummary(lead: Lead | null): string {
  const parts = [`${lead?.captured ?? 0} of ${lead?.total ?? 7} fields`];
  if (lead?.score) parts.push(tierLabel(lead.score.tier));
  if (lead?.crm.status === "written") parts.push("in the CRM");
  return parts.join(", ");
}

/** On phones the record is a sheet docked under the composer; tapping it slides it up. */
export function MobileRecord({ lead, open, onOpenChange, onCloseAutoFocus, stamp, children }: MobileRecordProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Trigger asChild>
        <button
          type="button"
          className="flex min-h-14 w-full items-center gap-3 border-t border-rule bg-sheet px-5 text-left shadow-sheet md:hidden"
        >
          <span className="font-display font-semibold text-ink">Lead record</span>
          <span className="flex-1 truncate text-sm text-ink-2">{dockSummary(lead)}</span>
          <ChevronUp aria-hidden="true" className="size-4 text-ink-2" strokeWidth={1.75} />
        </button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="sheet-overlay fixed inset-0 z-40 bg-ink/30 md:hidden" />
        <Dialog.Content
          aria-describedby={undefined}
          onCloseAutoFocus={onCloseAutoFocus}
          className="sheet-content fixed inset-x-0 bottom-0 z-50 flex max-h-[88dvh] flex-col rounded-t-md bg-sheet shadow-sheet md:hidden"
        >
          <div className="flex items-start justify-between gap-4 border-b border-rule px-5 pt-5 pb-4">
            <div className="flex flex-col">
              <Dialog.Title className="text-h3">Lead record</Dialog.Title>
              <p className="text-sm text-ink-2">
                {lead ? (
                  <>
                    <span className="font-mono text-mono">{lead.ref}</span>, {dockSummary(lead)}
                  </>
                ) : (
                  "Nothing captured yet"
                )}
              </p>
              {stamp}
            </div>
            <Dialog.Close
              className="-mr-2 inline-flex size-11 items-center justify-center rounded-sm text-ink-2 hover:bg-tint hover:text-ink"
              aria-label="Close the record"
            >
              <X aria-hidden="true" className="size-5" strokeWidth={1.75} />
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
