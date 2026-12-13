"use client";

import { useEffect, useRef, useState } from "react";

import { cn } from "@/lib/cn";

type CountUpProps = {
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  /** "view": count up the first time it scrolls into view. "mount": count up as soon as it appears. */
  play?: "view" | "mount";
  className?: string;
};

const DURATION = 1100;

function useFormat(decimals: number) {
  const formatter = useRef(
    new Intl.NumberFormat("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }),
  );
  return (value: number) => formatter.current.format(value);
}

/**
 * A real figure that tweens when it comes into view, and from its old value when it changes.
 * The server renders the final figure, so it is right without scripts; a figure already on
 * screen when the page loads is left alone rather than reset to zero in front of the reader.
 * Screen readers get the final figure only.
 */
export function CountUp({ value, decimals = 0, prefix = "", suffix = "", play = "view", className }: CountUpProps) {
  const format = useFormat(decimals);
  const [shown, setShown] = useState(value);
  const element = useRef<HTMLSpanElement>(null);
  const current = useRef(value);
  const started = useRef(false);

  useEffect(() => {
    const node = element.current;
    if (!node || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      current.current = value;
      setShown(value);
      return;
    }
    let frame = 0;
    const tween = (from: number) => {
      const begin = performance.now();
      const tick = (now: number) => {
        const progress = Math.min(1, (now - begin) / DURATION);
        const next = from + (value - from) * (1 - (1 - progress) ** 4);
        current.current = next;
        setShown(next);
        if (progress < 1) frame = requestAnimationFrame(tick);
      };
      frame = requestAnimationFrame(tick);
    };

    if (started.current) {
      tween(current.current);
      return () => cancelAnimationFrame(frame);
    }
    const rect = node.getBoundingClientRect();
    const onScreen = rect.top < window.innerHeight && rect.bottom > 0;
    if (play === "view" && onScreen) {
      started.current = true;
      return;
    }
    if (play === "mount") {
      started.current = true;
      tween(0);
      return () => cancelAnimationFrame(frame);
    }
    current.current = 0;
    setShown(0);
    const observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return;
        observer.disconnect();
        started.current = true;
        tween(0);
      },
      { rootMargin: "0px 0px -10% 0px" },
    );
    observer.observe(node);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [value, play]);

  return (
    <span className={cn("tabular", className)}>
      <span ref={element} aria-hidden="true">
        {prefix}
        {format(shown)}
        {suffix}
      </span>
      <span className="sr-only">
        {prefix}
        {format(value)}
        {suffix}
      </span>
    </span>
  );
}
