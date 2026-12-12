import { useId } from "react";

import type { Estimate } from "@/features/console/schema";
import { formatNumber, formatPkr, formatPkrShort, formatYears } from "@/lib/format";

export function EstimateBlock({ estimate }: { estimate: Estimate | null }) {
  const titleId = useId();
  return (
    <section aria-labelledby={titleId} className="mt-6 border-t border-rule pt-5">
      <h3 id={titleId} className="text-h3">
        Estimate <span className="font-sans text-sm font-normal text-ink-2">rough, from the bill</span>
      </h3>
      {estimate ? (
        <>
          <dl className="mt-3 grid grid-cols-3 gap-4">
            <Figure label="System" value={`${estimate.system_kw} kW`} />
            <Figure label="Cost" value={formatPkrShort(estimate.cost_pkr)} />
            <Figure label="Payback" value={formatYears(estimate.payback_years)} />
          </dl>
          <p className="mt-3 text-sm text-ink-2">
            About {formatNumber(estimate.monthly_units)} units a month on the bill. Saves about{" "}
            {formatPkr(estimate.monthly_saving_pkr)} a month.
          </p>
          <p className="mt-1 text-sm text-ink-2">{estimate.assumptions}</p>
        </>
      ) : (
        <p className="mt-2 text-sm text-ink-2">
          Worked out by a calculator, not the model, once the bill, roof, property and city are known.
        </p>
      )}
    </section>
  );
}

function Figure({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-ink-2">{label}</dt>
      <dd className="tabular mt-0.5 font-mono text-lg leading-snug text-ink">{value}</dd>
    </div>
  );
}
