import { cn } from "@/lib/cn";

export type Tier = "hot" | "warm" | "cold";

const TIER_LABEL: Record<Tier, string> = { hot: "Hot", warm: "Warm", cold: "Cold" };
const TIER_SWATCH: Record<Tier, string> = { hot: "bg-ember", warm: "bg-ink-2", cold: "bg-dust" };

/** A tier as a word with a small swatch; the word carries the meaning, not the colour. */
export function TierMark({ tier, className }: { tier: Tier; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-sm font-medium text-ink", className)}>
      <span aria-hidden="true" className={cn("size-2.5 rounded-xs", TIER_SWATCH[tier])} />
      {TIER_LABEL[tier]}
    </span>
  );
}

export function tierLabel(tier: Tier): string {
  return TIER_LABEL[tier];
}
