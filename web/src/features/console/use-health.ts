"use client";

import { useEffect, useState } from "react";

import { fetchHealth } from "@/features/console/api";
import type { Health } from "@/features/console/schema";

export type HealthState =
  | { kind: "checking" }
  | { kind: "waking"; since: number }
  | { kind: "ready"; health: Health };

/** Show the waking state only when the server is slower than this to answer. */
const WAKE_AFTER_MS = 1500;
const RETRY_EVERY_MS = 3000;
const REQUEST_TIMEOUT_MS = 15_000;

/**
 * Ping /healthz on load. The free API host sleeps when idle; while it wakes, the page says
 * so with the real elapsed time instead of hiding the wait.
 */
export function useHealth(apiUrl: string): HealthState {
  const [state, setState] = useState<HealthState>({ kind: "checking" });

  useEffect(() => {
    let cancelled = false;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const since = Date.now();
    const wake = setTimeout(() => {
      if (!cancelled) setState((current) => (current.kind === "checking" ? { kind: "waking", since } : current));
    }, WAKE_AFTER_MS);

    const attempt = async () => {
      try {
        const health = await fetchHealth(apiUrl, AbortSignal.timeout(REQUEST_TIMEOUT_MS));
        if (cancelled) return;
        clearTimeout(wake);
        setState({ kind: "ready", health });
      } catch {
        if (cancelled) return;
        setState((current) => (current.kind === "ready" ? current : { kind: "waking", since }));
        retry = setTimeout(attempt, RETRY_EVERY_MS);
      }
    };
    void attempt();

    return () => {
      cancelled = true;
      clearTimeout(wake);
      clearTimeout(retry);
    };
  }, [apiUrl]);

  return state;
}

/** Whole seconds since `since`, updated once a second. */
export function useElapsedSeconds(since: number | null): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (since === null) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [since]);
  return since === null ? 0 : Math.max(0, Math.floor((now - since) / 1000));
}
