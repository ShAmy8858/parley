import { useId } from "react";

import { cn } from "@/lib/cn";

/**
 * Two overlapping rounded squares; the overlap, where the two sides meet, is Ember.
 * Ink parts use currentColor so the mark follows the theme.
 */
export function LogoMark({ className }: { className?: string }) {
  const clipId = useId();
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true" className={cn("shrink-0", className)}>
      <defs>
        <clipPath id={clipId}>
          <rect x="6" y="6" width="34" height="34" rx="8" />
        </clipPath>
      </defs>
      <rect x="6" y="6" width="34" height="34" rx="8" fill="currentColor" />
      <rect x="24" y="24" width="34" height="34" rx="8" fill="var(--ember)" clipPath={`url(#${clipId})`} />
      <rect x="24" y="24" width="34" height="34" rx="8" fill="none" stroke="currentColor" strokeWidth="4" />
    </svg>
  );
}
