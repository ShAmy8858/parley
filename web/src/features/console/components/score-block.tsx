import { useId } from "react";

import { TierMark } from "@/components/ui/tier-mark";
import type { Score } from "@/features/console/schema";

export function ScoreBlock({ score }: { score: Score | null }) {
  const titleId = useId();
  return (
    <section aria-labelledby={titleId} className="mt-6 border-t border-rule pt-5">
      <h3 id={titleId} className="text-h3">
        Score <span className="font-sans text-sm font-normal text-ink-2">from written rules</span>
      </h3>
      {score ? (
        <>
          <p className="mt-2 flex items-baseline gap-3">
            <span className="tabular font-mono text-h2 text-ink">{score.score}</span>
            <span className="text-sm text-ink-2">of 100</span>
            <TierMark tier={score.tier} className="ml-2" />
          </p>
          <table className="mt-3 w-full text-sm">
            <caption className="sr-only">How the score adds up</caption>
            <thead className="sr-only">
              <tr>
                <th scope="col">Rule</th>
                <th scope="col">Points</th>
              </tr>
            </thead>
            <tbody>
              {score.lines.map((line) => (
                <tr key={line.rule} className="border-t border-rule first:border-t-0">
                  <td className="py-1.5 pr-4 text-ink-2">{line.rule}</td>
                  <td className="tabular py-1.5 text-right font-mono text-mono whitespace-nowrap text-ink">
                    {line.points} of {line.max_points}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {score.caps.length > 0 && (
            <ul className="mt-2 text-sm text-ember-text">
              {score.caps.map((cap) => (
                <li key={cap}>{cap}</li>
              ))}
            </ul>
          )}
        </>
      ) : (
        <p className="mt-2 text-sm text-ink-2">Scored when the visitor confirms their details.</p>
      )}
    </section>
  );
}
