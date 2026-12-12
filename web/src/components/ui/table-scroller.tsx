import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

type TableScrollerProps = { label: string; className?: string; children: ReactNode };

/**
 * A wide table that scrolls sideways inside its own box on narrow screens. `relative` keeps
 * screen-reader-only cells (absolutely positioned) inside the box, and the box takes focus
 * so the hidden columns can be reached with the keyboard.
 */
export function TableScroller({ label, className, children }: TableScrollerProps) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className={cn("relative overflow-x-auto", className)}>
      {children}
    </div>
  );
}
