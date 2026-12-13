import { ArrowUpRight } from "lucide-react";
import { getImageProps } from "next/image";
import type { CSSProperties } from "react";

import { SplitHeading } from "@/components/motion/split-heading";
import { publicEnv } from "@/config/env";

type ShotProps = { name: string; alt: string; width: number; height: number; sizes: string };

/** A screenshot of the product, light or dark to match the page. Files are in public/media. */
function Shot({ name, alt, width, height, sizes }: ShotProps) {
  const common = { alt, width, height, sizes, quality: 85 };
  const dark = getImageProps({ ...common, src: `/media/${name}-dark.png` }).props.srcSet;
  const { srcSet: light, ...image } = getImageProps({ ...common, src: `/media/${name}-light.png` }).props;
  return (
    <picture>
      <source media="(prefers-color-scheme: dark)" srcSet={dark} />
      <source media="(prefers-color-scheme: light)" srcSet={light} />
      {/* eslint-disable-next-line jsx-a11y/alt-text -- alt is in `image`, from getImageProps */}
      <img {...image} loading="lazy" className="block h-auto w-full" />
    </picture>
  );
}

type CardProps = {
  index: number;
  title: string;
  body: string;
  action: string;
  href: string;
  external?: boolean;
  shot: ShotProps;
};

function Card({ index, title, body, action, href, external = false, shot }: CardProps) {
  return (
    <article
      data-reveal
      style={{ "--i": index } as CSSProperties}
      className="card relative flex flex-col border border-rule bg-sheet"
    >
      <div className="shot-tilt px-5 pt-5 md:px-8 md:pt-8">
        <div className="shot-frame rounded-t-md border border-b-0 border-rule shadow-shot">
          <Shot {...shot} />
        </div>
      </div>
      <div className="flex flex-1 flex-col border-t border-rule p-5 md:p-8">
        <h3 className="text-h3">{title}</h3>
        <p className="mt-2 max-w-prose text-ink-2">{body}</p>
        <a
          href={href}
          rel={external ? "noreferrer" : undefined}
          className="mt-auto inline-flex min-h-11 items-center gap-1.5 self-start pt-4 font-medium text-ink after:absolute after:inset-0"
        >
          <span className="link-draw">{action}</span>
          {external && <ArrowUpRight aria-hidden="true" className="nudge size-4" strokeWidth={1.75} />}
        </a>
      </div>
    </article>
  );
}

export function Audiences() {
  return (
    <section aria-labelledby="audiences-title" className="border-b border-rule px-5 py-16 md:px-8 md:py-24">
      <div>
        <SplitHeading id="audiences-title" text="What sales and the owner get" className="max-w-3xl text-display" />
        <p data-reveal className="mt-4 max-w-2xl text-lg text-ink-2">
          The visitor gets an answer straight away. The people behind Roshni Solar get the rest.
        </p>
        <div className="mt-12 grid gap-8 lg:grid-cols-2">
          <Card
            index={0}
            title="A record a salesperson can call from"
            body="Name, number, city, bill, roof and timeline, each linked to the words it came from, with a rough system size and a score from written rules. Once the visitor confirms, the contact, deal and transcript note go to the CRM."
            action="Fill one in"
            href="#try"
            shot={{
              name: "record",
              alt: "A finished lead record: seven fields each marked with the message it came from, a 7 kW estimate and the Written to CRM stamp",
              width: 1440,
              height: 1200,
              sizes: "(min-width: 80rem) 36rem, (min-width: 64rem) 45vw, 100vw",
            }}
          />
          <Card
            index={1}
            title="An owner view that shows what came in and what broke"
            body="Conversations by day and tier, every CRM write and sales alert with its attempts and last error, and Retry beside anything stuck. A switch simulates a CRM outage for the demo."
            action="Read the runbook"
            href={`${publicEnv.repoUrl}/blob/main/docs/RUNBOOK.md`}
            external
            shot={{
              name: "owner",
              alt: "The owner view: 11 demo conversations, 9 with a phone number, 7 handed to sales, and the chart of conversations by day stacked by tier",
              width: 1440,
              height: 1200,
              sizes: "(min-width: 80rem) 36rem, (min-width: 64rem) 45vw, 100vw",
            }}
          />
        </div>
      </div>
    </section>
  );
}
