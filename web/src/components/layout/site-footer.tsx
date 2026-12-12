import Link from "next/link";

import { publicEnv } from "@/config/env";

export function SiteFooter() {
  return (
    <footer className="border-t border-rule px-5 py-8 text-sm text-ink-2 md:px-8">
      <div className="mx-auto flex max-w-6xl flex-col gap-3 sm:flex-row sm:items-baseline sm:justify-between">
        <p>Parley is a portfolio project. Roshni Solar is fictional, and so are the leads in the demo.</p>
        <ul className="flex gap-5">
          <li>
            <Link href="/privacy" className="underline-offset-4 hover:text-ink hover:underline">
              Privacy
            </Link>
          </li>
          <li>
            <a href={publicEnv.repoUrl} className="underline-offset-4 hover:text-ink hover:underline" rel="noreferrer">
              Source, MIT licence
            </a>
          </li>
        </ul>
      </div>
    </footer>
  );
}
