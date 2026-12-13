import { ArrowUpRight } from "lucide-react";
import Link from "next/link";

import { LogoMark } from "@/components/ui/logo-mark";
import { publicEnv } from "@/config/env";

const NAV_LINK = "inline-flex min-h-11 items-center gap-1 text-ink-2 transition-colors duration-(--dur-hover) hover:text-ink";

type SiteHeaderProps = {
  /** "home": links to the home page's sections scroll in place; "page": they lead back to it. */
  sections?: "home" | "page" | "none";
};

export function SiteHeader({ sections = "page" }: SiteHeaderProps) {
  return (
    <header className="flex h-(--header-h) items-center justify-between gap-4 border-b border-rule px-5 md:px-8">
      <Link href="/" className="flex items-center gap-2.5 rounded-sm text-ink">
        <LogoMark className="size-7" />
        <span className="font-display text-lg font-semibold">Parley</span>
        <span className="hidden text-sm text-ink-2 lg:inline">Lead intake for a solar installer</span>
      </Link>
      <nav aria-label="Site" className="flex items-center gap-5 text-sm">
        {sections === "home" && (
          <>
            <a href="#try" className={`${NAV_LINK} max-sm:hidden`}>
              <span className="link-draw">Try it</span>
            </a>
            <a href="#how-it-works" className={NAV_LINK}>
              <span className="link-draw">How it works</span>
            </a>
          </>
        )}
        {sections === "page" && (
          <>
            <Link href="/#try" className={`${NAV_LINK} max-sm:hidden`}>
              <span className="link-draw">Try it</span>
            </Link>
            <Link href="/#how-it-works" className={NAV_LINK}>
              <span className="link-draw">How it works</span>
            </Link>
          </>
        )}
        <a href={publicEnv.repoUrl} className={NAV_LINK} rel="noreferrer">
          <span className="link-draw">Source</span>
          <ArrowUpRight aria-hidden="true" className="size-4" strokeWidth={1.75} />
        </a>
      </nav>
    </header>
  );
}
