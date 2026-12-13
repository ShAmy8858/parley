import { SplitHeading } from "@/components/motion/split-heading";
import agent from "@/content/agent.json";
import rules from "@/content/scoring-rules.json";
import { Scene, type SceneStep } from "@/features/how-it-works/scene";
import { formatPkr } from "@/lib/format";

const { estimate } = agent;

const STEPS: SceneStep[] = [
  {
    title: "A visitor writes the way they talk",
    body: (
      <>
        A bill in hazar or lakh, a city called Pindi or Isloo, a number with or without dashes, English and Roman
        Urdu in one message. The agent answers straight away and asks for one thing at a time.
      </>
    ),
  },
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
    title: "The score",
    body: (
      <>
        Written rules add up the points, so the same lead always gets the same score and the owner can read and
        change every rule. Hot from {rules.tiers.hot_from}, warm from {rules.tiers.warm_from}, cold below that.{" "}
        {rules.caps.join(". ")}.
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
];

export function HowItWorks() {
  return (
    <section
      id="how-it-works"
      aria-labelledby="how-title"
      className="scroll-mt-4 border-b border-rule px-5 py-16 md:px-8 md:py-24"
    >
      <div>
        <div className="max-w-3xl">
          <SplitHeading id="how-title" text="One message, from the chat to the CRM" className="text-display" />
          <p data-reveal className="mt-4 text-lg text-ink-2">
            The language model does two jobs: it reads what the visitor wrote and it phrases the reply. Everything a
            salesperson relies on, from the questions to the score to the CRM write, is ordinary code with tests.
          </p>
        </div>
        <Scene steps={STEPS} />
        <p data-reveal className="mt-10 max-w-3xl border-t border-rule pt-6 text-ink-2 lg:mt-0">
          The same engine answers on Telegram, with Telegram&apos;s own share-my-number button for the phone
          question.
        </p>
      </div>
    </section>
  );
}
