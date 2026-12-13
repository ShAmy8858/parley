"use client";

import { Pause, Play } from "lucide-react";
import { useState, type ReactNode } from "react";

type MarqueeBandProps = { label: string; heading: ReactNode; children: ReactNode };

/**
 * A row of items that loops sideways. It pauses while the pointer or keyboard focus is in it,
 * and stays paused from its button. Under reduced motion it stops and the row scrolls by hand.
 */
export function MarqueeBand({ label, heading, children }: MarqueeBandProps) {
  const [paused, setPaused] = useState(false);
  return (
    <>
      <div className="flex items-center justify-between gap-4 px-5 md:px-8">
        {heading}
        <button
          type="button"
          onClick={() => setPaused((value) => !value)}
          className="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-sm px-3 text-sm text-ink-2 transition-colors duration-(--dur-hover) hover:bg-tint hover:text-ink motion-reduce:hidden"
        >
          {paused ? (
            <Play aria-hidden="true" className="size-4" strokeWidth={1.75} />
          ) : (
            <Pause aria-hidden="true" className="size-4" strokeWidth={1.75} />
          )}
          {paused ? "Play" : "Pause"}
          <span className="sr-only"> the moving messages</span>
        </button>
      </div>
      <div role="region" aria-label={label} tabIndex={0} className="marquee mt-2" data-paused={paused}>
        <div className="marquee-track">
          <ul className="flex">{children}</ul>
          <ul className="marquee-copy flex" aria-hidden="true" inert>
            {children}
          </ul>
        </div>
      </div>
    </>
  );
}
