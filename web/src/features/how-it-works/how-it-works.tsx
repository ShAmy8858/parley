import agent from "@/content/agent.json";
import evalResults from "@/content/eval-results.json";
import rules from "@/content/scoring-rules.json";
import { formatPkr } from "@/lib/format";

const { estimate } = agent;

type EvalRun = { passed: number; cases: number; model?: string | null; run_on: string };

function evalRun(key: string): EvalRun | null {
  const run = (evalResults as Record<string, unknown>)[key];
  return run && typeof run === "object" ? (run as EvalRun) : null;
}

const STEPS = [
  {
    title: "Reading the message",
    body: (
      <>
        Each message goes to a model on Groq, with Gemini as the fallback, under a strict schema. A field counts
        only if the model quotes the words it came from and those words are really in the message: that quote is
        the Ember underline. A rule-based reader runs beside it, so plain answers in English or Roman Urdu still
        work when the free model quota runs out.
      </>
    ),
  },
  {
    title: "Deciding what to ask",
    body: (
      <>
        Code, not the model, picks the next question: bill, roof, property and city, then the estimate, then
        timeline, name and phone. The agent reads the details back before anything is saved as confirmed. It
        hands the conversation to a person when asked, after two messages it cannot understand, or for a hot
        lead.
      </>
    ),
  },
  {
    title: "The estimate",
    body: (
      <>
        A calculator works it out from the bill: {formatPkr(estimate.tariff_pkr_per_kwh.house)} a unit for a
        house, {estimate.yield_kwh_per_kw_per_day} units per installed kW a day,{" "}
        {formatPkr(estimate.cost_pkr_per_kw)} per kW, and {Math.round(estimate.saving_ratio * 100)}% of the bill
        removed. Systems run from {estimate.min_system_kw} to {estimate.max_system_kw} kW. The model may only
        repeat these figures: a reply with any other number is replaced by a written template.
      </>
    ),
  },
  {
    title: "Writing to the CRM",
    body: (
      <>
        A confirmed lead is queued in the same database transaction that saves it. A worker writes the HubSpot
        contact, matched on the phone number, then the deal and the transcript note. A retry updates the same
        records instead of creating new ones. Failed writes are retried with growing waits, and after the last
        attempt the owner gets a Slack or Discord alert while the lead stays safe in Parley&apos;s database.
      </>
    ),
  },
  {
    title: "Telegram too",
    body: (
      <>
        The same engine answers on Telegram, with Telegram&apos;s own share-my-number button for the phone
        question.
      </>
    ),
  },
];

export function HowItWorks() {
  const rulesRun = evalRun("rules");
  const firstRun = evalRun("rules_first_run");
  const modelRun = evalRun("model");
  return (
    <section id="how-it-works" aria-labelledby="how-title" className="scroll-mt-4 px-5 py-14 md:px-8 md:py-20">
      <div className="mx-auto max-w-6xl">
        <h2 id="how-title" className="text-h2">
          How it works
        </h2>
        <p className="mt-3 max-w-2xl text-lg text-ink-2">
          The language model does two jobs: it reads what the visitor wrote and it phrases the reply. Everything a
          salesperson relies on, from the questions to the score to the CRM write, is ordinary code with tests.
        </p>

        <div className="mt-10 grid gap-x-12 md:grid-cols-2">
          {STEPS.map((step) => (
            <div key={step.title} className="border-t border-rule py-5">
              <h3 className="text-h3">{step.title}</h3>
              <p className="mt-2 max-w-prose text-ink-2">{step.body}</p>
            </div>
          ))}
        </div>

        <div className="mt-12 grid gap-x-12 gap-y-12 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <div>
            <h3 className="text-h3">How a lead is scored</h3>
            <p className="mt-2 max-w-prose text-ink-2">
              The same lead always gets the same score, and the owner can read and change every rule. Hot from{" "}
              {rules.tiers.hot_from}, warm from {rules.tiers.warm_from}, cold below that.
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
            <h3 className="text-h3">Roman Urdu test set</h3>
            <p className="mt-2 text-ink-2">
              Forty messages written the way visitors in Pakistan type, from &ldquo;derh lakh&rdquo; to
              &ldquo;main Usman bol raha hoon&rdquo;. They were written by the developer, not collected from real
              users. A message passes only when every expected field comes out with the right value and nothing
              extra does.
            </p>
            <dl className="mt-5 divide-y divide-rule border-y border-rule">
              {rulesRun && (
                <Result
                  label="Rule-based reader"
                  value={`${rulesRun.passed} of ${rulesRun.cases}`}
                  note={
                    firstRun
                      ? `${firstRun.passed} of ${firstRun.cases} on its first run. Its rules were then extended for what the set found, so the set now guards against regressions.`
                      : undefined
                  }
                />
              )}
              <Result
                label="Model with rules"
                value={modelRun ? `${modelRun.passed} of ${modelRun.cases}` : "Not measured yet"}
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

function Result({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-4 py-3">
      <dt className="text-ink">{label}</dt>
      <dd className="tabular font-mono text-ink">{value}</dd>
      {note && <dd className="col-span-2 mt-1 text-sm text-ink-2">{note}</dd>}
    </div>
  );
}
