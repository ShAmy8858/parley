"use client";

import Link from "next/link";
import { useEffect, useId, useRef, type FormEvent, type KeyboardEvent } from "react";

import { Button } from "@/components/ui/button";

export const MAX_MESSAGE_CHARS = 1000;
const SHOW_COUNT_FROM = 800;

type ComposerProps = {
  value: string;
  onChange: (value: string) => void;
  onSend: (text: string) => void;
  busy: boolean;
  canStartOver: boolean;
  onStartOver: () => void;
};

export function Composer({ value, onChange, onSend, busy, canStartOver, onStartOver }: ComposerProps) {
  const inputId = useId();
  const countId = useId();
  const textarea = useRef<HTMLTextAreaElement>(null);

  // Grow with the text up to about five lines, then scroll.
  useEffect(() => {
    const element = textarea.current;
    if (!element) return;
    element.style.height = "auto";
    element.style.height = `${Math.min(element.scrollHeight, 160)}px`;
  }, [value]);

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (!busy && value.trim()) onSend(value);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) submit(event);
  };

  return (
    <form onSubmit={submit} className="border-t border-rule bg-paper px-5 py-4 md:px-8">
      <label htmlFor={inputId} className="sr-only">
        Your message
      </label>
      <div className="flex items-end gap-3">
        <textarea
          ref={textarea}
          id={inputId}
          rows={1}
          value={value}
          maxLength={MAX_MESSAGE_CHARS}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Type your message"
          autoComplete="off"
          aria-describedby={value.length >= SHOW_COUNT_FROM ? countId : undefined}
          className="text-chat min-h-11 flex-1 resize-none rounded-sm border border-dust bg-sheet px-3 py-2 text-ink placeholder:text-ink-2"
        />
        <Button type="submit" disabled={busy || !value.trim()}>
          Send
        </Button>
      </div>
      <div className="mt-2 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 text-sm text-ink-2">
        <p>
          Demo: use made-up details, not your real number.{" "}
          <Link href="/privacy" className="underline underline-offset-4 hover:text-ink">
            Privacy
          </Link>
        </p>
        <div className="flex items-baseline gap-4">
          {value.length >= SHOW_COUNT_FROM && (
            <span id={countId} className="tabular">
              {value.length} of {MAX_MESSAGE_CHARS} characters
            </span>
          )}
          {canStartOver && (
            <Button variant="quiet" size="inline" onClick={onStartOver}>
              Start over
            </Button>
          )}
        </div>
      </div>
    </form>
  );
}
