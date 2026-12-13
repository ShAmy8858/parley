import Link from "next/link";

import { publicEnv } from "@/config/env";

export function SiteFooter() {
  return (
    <footer className="border-t border-rule px-5 py-8 text-sm text-ink-2 md:px-8">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p>Parley is a portfolio project. Roshni Solar is fictional, and so are the leads in the demo.</p>
        <ul className="flex gap-5">
          <li>
            <Link href="/privacy" className="inline-flex min-h-11 items-center hover:text-ink">
              <span className="link-draw">Privacy</span>
            </Link>
          </li>
          <li>
            <a href={publicEnv.repoUrl} className="inline-flex min-h-11 items-center hover:text-ink" rel="noreferrer">
              <span className="link-draw">Source, MIT licence</span>
            </a>
          </li>
        </ul>
      </div>
    </footer>
  );
}
