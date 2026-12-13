"use client";

import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

import { CountUp } from "@/components/motion/count-up";
import { TierMark, type Tier } from "@/components/ui/tier-mark";
import { SCENE_DEMO, SCENE_MESSAGES, SCENE_REPLIES, SCENE_ROWS, type SceneMessage } from "@/content/scene";
import { cn } from "@/lib/cn";

export type SceneStep = { title: string; body: ReactNode };

/**
 * The page's one pinned scene. On a wide screen the record on the right stays in view while
 * the steps scroll past on the left, and it replays the demo conversation up to the step in
 * the middle of the screen. Narrower screens, and a page without scripts, show the finished
 * record once above the steps. Every step's words are always in the page.
 */
export function Scene({ steps }: { steps: SceneStep[] }) {
  const last = steps.length - 1;
  const [step, setStep] = useState(last);
  const [live, setLive] = useState(false);
  const items = useRef<(HTMLLIElement | null)[]>([]);

  useEffect(() => {
    const wide = window.matchMedia("(min-width: 64rem)");
    let observer: IntersectionObserver | null = null;

    const atMiddle = () => {
      const middle = window.innerHeight / 2;
      const index = items.current.findIndex((item) => {
        const rect = item?.getBoundingClientRect();
        return rect ? rect.top <= middle && rect.bottom > middle : false;
      });
      if (index >= 0) return index;
      const first = items.current[0]?.getBoundingClientRect();
      return first && first.top > middle ? 0 : last;
    };

    const sync = () => {
      observer?.disconnect();
      observer = null;
      if (!wide.matches) {
        setLive(false);
        setStep(last);
        return;
      }
      setLive(true);
      setStep(atMiddle());
      observer = new IntersectionObserver(
        (entries) => {
          for (const entry of entries) {
            if (entry.isIntersecting) setStep(Number((entry.target as HTMLElement).dataset.step));
          }
        },
        { rootMargin: "-50% 0px -50% 0px" },
      );
      for (const item of items.current) if (item) observer.observe(item);
    };

    sync();
    wide.addEventListener("change", sync);
    return () => {
      wide.removeEventListener("change", sync);
      observer?.disconnect();
    };
  }, [last]);

  return (
    <div className="mt-10 grid gap-x-16 gap-y-10 lg:mt-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] 2xl:grid-cols-[minmax(0,1fr)_46rem]">
      <ol className="lg:pb-[20svh]">
        {steps.map((item, index) => (
          <li
            key={item.title}
            ref={(node) => {
              items.current[index] = node;
            }}
            data-step={index}
            aria-current={live && step === index ? "step" : undefined}
            className="border-t border-rule py-6 lg:flex lg:min-h-[72svh] lg:flex-col lg:justify-center lg:border-t-0 lg:py-0"
          >
            <p className="tabular font-mono text-mono text-ink-2">
              {index + 1} of {steps.length}
            </p>
            <h3
              className={cn(
                "mt-2 text-h2 transition-colors duration-(--dur-reveal) ease-out",
                live && step !== index ? "text-ink-2" : "text-ink",
              )}
            >
              {item.title}
            </h3>
            <p className="mt-3 max-w-prose text-lg text-ink-2">{item.body}</p>
          </li>
        ))}
      </ol>
      <div className="order-first lg:order-none">
        <div className="lg:sticky lg:top-[max(1.5rem,calc(50svh-19.5rem))]">
          <SceneRecord step={step} live={live} />
        </div>
      </div>
    </div>
  );
}

function Shown({ when, children, className }: { when: boolean; children: ReactNode; className?: string }) {
  return (
    <div className={cn("scene-part", className)} data-shown={when}>
      {children}
    </div>
  );
}

function Marked({ message, shown }: { message: SceneMessage; shown: boolean }) {
  const { text, quote } = message;
  if (!quote) return <>{text}</>;
  return (
    <>
      {text.slice(0, quote.start)}
      <span className="scene-mark" data-shown={shown}>
        {text.slice(quote.start, quote.end)}
      </span>
      {text.slice(quote.end)}
    </>
  );
}

function Line({ who, number, children }: { who: string; number?: number; children: ReactNode }) {
  return (
    <div className="scene-enter grid grid-cols-[3.5rem_minmax(0,1fr)] gap-x-3 py-1.5">
      <div>
        <p className="text-sm font-medium text-ink">{who}</p>
        {number !== undefined && <p className="font-mono text-mono text-ink-2">msg {number}</p>}
      </div>
      <p className="text-[0.9375rem] leading-normal text-ink">{children}</p>
    </div>
  );
}

/** The demo conversation and its record, as far as `step`. Decorative: the steps say it in words. */
function SceneRecord({ step, live }: { step: number; live: boolean }) {
  const visitor = step >= 4 ? SCENE_MESSAGES.confirm : step >= 3 ? SCENE_MESSAGES.city : SCENE_MESSAGES.bill;
  const reply = step >= 4 ? SCENE_REPLIES.confirm : step >= 3 ? SCENE_REPLIES.city : step >= 2 ? SCENE_REPLIES.bill : null;
  const { estimate, score } = SCENE_DEMO;
  const filled = SCENE_ROWS.filter((row) => step >= row.step).length;
  const play = live ? "mount" : "view";

  return (
    <div aria-hidden="true" className="border border-rule bg-sheet">
      <div className="min-h-[12rem] border-b border-rule bg-paper px-5 py-4">
        <Line key={`you-${visitor.number}`} who="You" number={visitor.number}>
          <Marked message={visitor} shown={step >= 1} />
        </Line>
        {reply && (
          <Line key={reply} who="Agent">
            {reply}
          </Line>
        )}
      </div>

      <div className="px-5 pt-4 pb-5">
        <div className="flex min-h-14 items-start justify-between gap-4">
          <div>
            <p className="font-display text-h3 font-semibold text-ink">Lead record</p>
            <p className="tabular text-sm text-ink-2">
              {filled} of {SCENE_ROWS.length} fields
            </p>
          </div>
          {step >= 5 && (
            <div className="stamp stamp-land shrink-0 rounded-sm border-2 border-moss px-3 py-1 text-center">
              <p className="font-display text-sm font-semibold text-moss-text">Written to CRM</p>
              <p className="font-mono text-xs text-moss-text">contact, deal, note</p>
            </div>
          )}
        </div>

        <dl className="mt-3">
          {SCENE_ROWS.map((row) => {
            const written = step >= row.step;
            const asking = step === 2 && row.field === "roof_ownership";
            return (
              <div
                key={row.field}
                className={cn(
                  "-mx-2 grid grid-cols-[8rem_minmax(0,1fr)_auto] items-baseline gap-x-3 rounded-sm px-2 py-1 sm:grid-cols-[9.5rem_minmax(0,1fr)_auto]",
                  "transition-[background-color] duration-(--dur-hover) ease-out",
                  asking && "bg-tint",
                )}
              >
                <dt className="truncate font-mono text-mono text-ink-2">{row.field}</dt>
                <dd className="min-w-0 font-mono text-mono whitespace-nowrap text-ink">
                  {written ? (
                    <span
                      key="value"
                      className="type-in inline-block"
                      style={{ "--chars": Array.from(row.display).length } as CSSProperties}
                    >
                      {row.display}
                    </span>
                  ) : (
                    <span className="text-ink-2">{asking ? "asking now" : "-"}</span>
                  )}
                </dd>
                <dd className="font-mono text-mono text-ink-2">{written ? `msg ${row.message}` : ""}</dd>
              </div>
            );
          })}
        </dl>

        {/* Space is kept for every part, so the record never changes height while it is pinned. */}
        <Shown when={step >= 3} className="mt-4 grid grid-cols-3 gap-4 border-t border-rule pt-4">
          <Figure label="System">
            <CountUp key={`kw-${step >= 3}`} value={estimate.system_kw} suffix=" kW" play={play} />
          </Figure>
          <Figure label="Cost">
            <CountUp
              key={`cost-${step >= 3}`}
              value={estimate.cost_pkr / 1_000_000}
              decimals={2}
              prefix="PKR "
              suffix=" million"
              play={play}
            />
          </Figure>
          <Figure label="Payback">
            <CountUp
              key={`payback-${step >= 3}`}
              value={estimate.payback_years}
              decimals={1}
              suffix=" years"
              play={play}
            />
          </Figure>
        </Shown>

        <Shown when={step >= 4} className="mt-4 flex items-baseline gap-3 border-t border-rule pt-4">
          <span className="text-sm text-ink-2">Score</span>
          <CountUp key={`score-${step >= 4}`} value={score.score} play={play} className="font-mono text-h2 text-ink" />
          <span className="text-sm text-ink-2">of 100</span>
          <TierMark tier={score.tier as Tier} className="ml-1" />
        </Shown>

        <Shown when={step >= 5} className="mt-4 border-t border-rule pt-4 text-sm text-ink">
          Contact, deal and transcript note written. Sales was alerted: a hot lead.
        </Shown>
      </div>
    </div>
  );
}

function Figure({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <p className="text-sm text-ink-2">{label}</p>
      <p className="mt-0.5 font-mono text-base leading-snug text-ink">{children}</p>
    </div>
  );
}
