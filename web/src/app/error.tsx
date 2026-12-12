"use client";

import { useEffect } from "react";

import { Button } from "@/components/ui/button";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <main id="main" className="px-5 py-14 md:px-8 md:py-20">
      <div className="mx-auto max-w-2xl">
        <h1 className="text-display">This page did not load</h1>
        <p className="mt-6 text-lg text-ink-2">
          Something failed while building it. Try again, and if it keeps happening, come back in a few minutes.
        </p>
        {error.digest && <p className="mt-2 font-mono text-mono text-ink-2">Reference {error.digest}</p>}
        <Button className="mt-8" onClick={reset}>
          Try again
        </Button>
      </div>
    </main>
  );
}
