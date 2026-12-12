import type { Summary } from "@/features/admin/schema";
import { cn } from "@/lib/cn";

const TIERS = [
  { key: "hot", label: "Hot", swatch: "bg-ember" },
  { key: "warm", label: "Warm", swatch: "bg-ink-2" },
  { key: "cold", label: "Cold", swatch: "bg-dust" },
] as const;

/** The share of scored leads in each tier, as one stacked bar with the numbers beside it. */
export function TierShare({ tiers }: { tiers: Summary["tiers"] }) {
  const total = tiers.hot + tiers.warm + tiers.cold;
  if (total === 0) {
    return <p className="mt-3 text-sm text-ink-2">No lead has been scored in this window yet.</p>;
  }
  return (
    <>
      <div aria-hidden="true" className="mt-3 flex h-3 overflow-hidden rounded-xs bg-tint">
        {TIERS.map((tier) =>
          tiers[tier.key] > 0 ? (
            <span
              key={tier.key}
              className={cn("h-full", tier.swatch)}
              style={{ width: `${(tiers[tier.key] / total) * 100}%` }}
            />
          ) : null,
        )}
      </div>
      <dl className="mt-3 grid grid-cols-3 gap-3 text-sm">
        {TIERS.map((tier) => (
          <div key={tier.key}>
            <dt className="flex items-center gap-1.5 text-ink-2">
              <span aria-hidden="true" className={cn("size-2.5 rounded-xs", tier.swatch)} />
              {tier.label}
            </dt>
            <dd className="tabular mt-0.5 font-mono text-ink">
              {tiers[tier.key]}{" "}
              <span className="text-ink-2">({Math.round((tiers[tier.key] / total) * 100)}%)</span>
            </dd>
          </div>
        ))}
      </dl>
    </>
  );
}
