import type { CSSProperties } from "react";

import { CountUp } from "@/components/motion/count-up";
import { SplitHeading } from "@/components/motion/split-heading";
import evalResults from "@/content/eval-results.json";
import rules from "@/content/scoring-rules.json";

type EvalRun = { passed: number; cases: number; model?: string | null; run_on: string };

function evalRun(key: string): EvalRun | null {
  const run = (evalResults as Record<string, unknown>)[key];
  return run && typeof run === "object" ? (run as EvalRun) : null;
}

const delay = (index: number) => ({ "--i": index }) as CSSProperties;

/** The scoring rules in full, and the Roman Urdu test set's results. */
export function RulesSection() {
  const rulesRun = evalRun("rules");
  const firstRun = evalRun("rules_first_run");
  const modelRun = evalRun("model");
  return (
    <section aria-labelledby="rules-title" className="px-5 py-16 md:px-8 md:py-24">
      <div>
        <SplitHeading id="rules-title" text="The rules are written down, and tested" className="max-w-3xl text-display" />

        <div className="mt-10 grid gap-x-16 gap-y-14 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
          <div data-reveal>
            <h3 className="text-h3">How a lead is scored</h3>
            <p className="mt-2 max-w-prose text-ink-2">
              Points for each rule a lead meets, out of {rules.max_score}. Hot from {rules.tiers.hot_from}, warm from{" "}
              {rules.tiers.warm_from}, cold below that.
            </p>
            <table className="mt-4 w-full text-sm">
              <caption className="sr-only">Scoring rules and their points</caption>
              <thead>
                <tr className="border-b border-ink text-left">
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Rule
                  </th>
                  <th scope="col" className="py-2 text-right font-medium">
                    Points
                  </th>
                </tr>
              </thead>
              {rules.groups.map((group) => (
                <tbody key={group.name}>
                  <tr>
                    <th scope="rowgroup" colSpan={2} className="pt-4 pb-1 text-left font-medium text-ink">
                      {group.name}
                    </th>
                  </tr>
                  {group.rules.map((rule) => (
                    <tr key={rule.rule} className="border-t border-rule">
                      <td className="py-1.5 pr-4 text-ink-2">{rule.rule}</td>
                      <td className="tabular py-1.5 text-right font-mono text-mono text-ink">{rule.points}</td>
                    </tr>
                  ))}
                </tbody>
              ))}
            </table>
            <ul className="mt-4 text-sm text-ink-2">
              {rules.caps.map((cap) => (
                <li key={cap}>{cap}.</li>
              ))}
            </ul>
          </div>

          <div>
            <div data-reveal style={delay(1)}>
              <h3 className="text-h3">The Roman Urdu test set</h3>
              <p className="mt-2 text-ink-2">
                Forty messages written the way visitors in Pakistan type, from &ldquo;derh lakh&rdquo; to &ldquo;main
                Usman bol raha hoon&rdquo;. They were written by the developer, not collected from real users. A
                message passes only when every expected field comes out with the right value and nothing extra
                does.
              </p>
            </div>
            <dl className="mt-6 border-t border-rule">
              {rulesRun && (
                <Result
                  index={2}
                  label="Rule-based reader"
                  passed={rulesRun.passed}
                  cases={rulesRun.cases}
                  note={
                    firstRun
                      ? `${firstRun.passed} of ${firstRun.cases} on its first run. Its rules were then extended for what the set found, so the set now guards against regressions.`
                      : undefined
                  }
                />
              )}
              <Result
                index={3}
                label="Model with rules"
                passed={modelRun?.passed ?? null}
                cases={modelRun?.cases ?? null}
                note={
                  modelRun
                    ? `${modelRun.model ?? "Model"}, run on ${modelRun.run_on}.`
                    : "Needs a Groq or Gemini key. The README says how to run it."
                }
              />
            </dl>
          </div>
        </div>
      </div>
    </section>
  );
}

type ResultProps = { index: number; label: string; passed: number | null; cases: number | null; note?: string };

function Result({ index, label, passed, cases, note }: ResultProps) {
  return (
    <div data-reveal style={delay(index)} className="border-b border-rule py-5">
      <dt className="text-ink">{label}</dt>
      <dd className="mt-1 font-mono text-h2 text-ink">
        {passed !== null && cases !== null ? (
          <>
            <CountUp value={passed} /> <span className="text-ink-2">of {cases}</span>
          </>
        ) : (
          <span className="text-base text-ink-2">Not measured yet</span>
        )}
      </dd>
      {note && <dd className="mt-1 text-sm text-ink-2">{note}</dd>}
    </div>
  );
}
