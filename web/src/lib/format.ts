const PKT = "Asia/Karachi";

/** Three-digit groups, as the API writes amounts ("PKR 1,250,000"), so page and record agree. */
const grouped = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

export function formatNumber(value: number): string {
  return grouped.format(value);
}

/** "PKR 45,000". */
export function formatPkr(amount: number): string {
  return `PKR ${grouped.format(amount)}`;
}

/** "PKR 0.98 million" from 980,000; plain figures below 100,000. */
export function formatPkrShort(amount: number): string {
  if (amount < 100_000) return formatPkr(amount);
  const millions = amount / 1_000_000;
  const digits = millions < 10 ? 2 : 1;
  return `PKR ${millions.toFixed(digits)} million`;
}

/** "2.3 years", "1 year". */
export function formatYears(years: number): string {
  if (!Number.isFinite(years)) return "no payback";
  const rounded = Math.round(years * 10) / 10;
  return `${rounded} ${rounded === 1 ? "year" : "years"}`;
}

const timeFormat = new Intl.DateTimeFormat("en-GB", {
  timeZone: PKT,
  hour: "2-digit",
  minute: "2-digit",
});

const dateTimeFormat = new Intl.DateTimeFormat("en-GB", {
  timeZone: PKT,
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

const dayFormat = new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", day: "numeric", month: "short" });

/** "14:05" in Pakistan time. */
export function formatTime(iso: string): string {
  return timeFormat.format(new Date(iso));
}

/** "1 Dec, 14:05" in Pakistan time. */
export function formatDateTime(iso: string): string {
  return dateTimeFormat.format(new Date(iso));
}

/** "1 Dec" from a calendar date such as "2026-12-01". */
export function formatDay(day: string): string {
  return dayFormat.format(new Date(`${day}T00:00:00Z`));
}

/** "in 3 min", "in 40 s", "now", relative to `now`. */
export function formatIn(iso: string, now: number): string {
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  if (seconds <= 0) return "now";
  if (seconds < 60) return `in ${seconds} s`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `in ${minutes} min`;
  return `in ${Math.round(minutes / 60)} h`;
}
