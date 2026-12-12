import { ArrowUpRight } from "lucide-react";
import Link from "next/link";

import { LogoMark } from "@/components/ui/logo-mark";
import { publicEnv } from "@/config/env";

export function SiteHeader({ showSectionLink = true }: { showSectionLink?: boolean }) {
  return (
    <header className="flex h-(--header-h) items-center justify-between gap-4 border-b border-rule px-5 md:px-8">
      <Link href="/" className="flex items-center gap-2.5 rounded-sm text-ink">
        <LogoMark className="size-7" />
        <span className="font-display text-lg font-semibold">Parley</span>
        <span className="hidden text-sm text-ink-2 lg:inline">Lead intake for a solar installer</span>
      </Link>
      <nav aria-label="Site" className="flex items-center gap-5 text-sm">
        {showSectionLink && (
          <a href="#how-it-works" className="inline-flex min-h-11 items-center text-ink-2 hover:text-ink">
            How it works
          </a>
        )}
        <a
          href={publicEnv.repoUrl}
          className="inline-flex min-h-11 items-center gap-1 text-ink-2 hover:text-ink"
          rel="noreferrer"
        >
          Source
          <ArrowUpRight aria-hidden="true" className="size-4" strokeWidth={1.75} />
        </a>
      </nav>
    </header>
  );
}
