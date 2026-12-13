import type { CSSProperties } from "react";

import { SplitHeading } from "@/components/motion/split-heading";
import { buttonVariants } from "@/components/ui/button";
import evalResults from "@/content/eval-results.json";
import { HeroField } from "@/features/landing/hero-field";

const enter = (index: number) => ({ "--enter": index }) as CSSProperties;

export function Hero() {
  const { passed, cases } = evalResults.rules;
  return (
    <section
      aria-labelledby="hero-title"
      className="grid border-b border-rule lg:min-h-[calc(100svh-var(--header-h))] lg:grid-cols-2"
    >
      <div className="flex flex-col justify-center px-5 pt-12 pb-12 md:px-8 md:pt-16 lg:py-16">
        <SplitHeading
          as="h1"
          id="hero-title"
          hero
          text="Solar enquiries, written into the CRM while the visitor types"
          className="text-hero max-w-[17ch]"
        />
        <p className="enter mt-6 max-w-xl text-lg text-ink-2" style={enter(3)}>
          Parley answers a homeowner in English or Roman Urdu, asks only for what a salesperson still needs,
          works out a rough system size, scores the lead from written rules and files the contact, deal and
          transcript note. The demo is Roshni Solar, a made-up installer in Islamabad.
        </p>
        <div className="enter mt-8 flex flex-wrap gap-3" style={enter(4)}>
          <a href="#try" className={buttonVariants()}>
            Talk to Roshni Solar
          </a>
          <a href="#how-it-works" className={buttonVariants({ variant: "secondary" })}>
            See how it works
          </a>
        </div>
        <p className="enter mt-10 max-w-md border-t border-rule pt-4 text-sm text-ink-2" style={enter(5)}>
          It reads{" "}
          <span className="tabular font-mono text-ink">
            {passed} of {cases}
          </span>{" "}
          messages in its Roman Urdu test set correctly, from &ldquo;derh lakh&rdquo; to &ldquo;main Usman bol
          raha hoon&rdquo;.
        </p>
      </div>
      <div className="enter-scale relative h-[27rem] border-t border-rule sm:h-[29rem] lg:h-auto lg:border-t-0 lg:border-l">
        <HeroField />
      </div>
    </section>
  );
}
