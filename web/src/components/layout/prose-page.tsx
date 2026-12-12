import type { ReactNode } from "react";

import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";

/** A plain reading page: privacy, not found. */
export function ProsePage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <SiteHeader showSectionLink={false} />
      <main id="main" className="px-5 py-14 md:px-8 md:py-20">
        <article className="mx-auto max-w-2xl">
          <h1 className="text-display">{title}</h1>
          <div className="mt-6 space-y-4 text-lg text-ink-2 [&_a]:text-ink [&_a]:underline [&_a]:underline-offset-4 [&_h2]:mt-10 [&_h2]:text-h3 [&_h2]:text-ink [&_strong]:font-medium [&_strong]:text-ink">
            {children}
          </div>
        </article>
      </main>
      <SiteFooter />
    </>
  );
}
