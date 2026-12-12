"use client";

import "@/styles/globals.css";

/** Replaces the root layout when it fails, so it brings its own html and body. */
export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <html lang="en">
      <body>
        <main className="px-5 py-14">
          <h1 className="text-2xl font-semibold">Parley did not load</h1>
          <p className="mt-4 text-ink-2">Try again in a moment.</p>
          <button type="button" onClick={reset} className="mt-6 h-11 rounded-sm bg-ink px-4 text-paper">
            Try again
          </button>
        </main>
      </body>
    </html>
  );
}
