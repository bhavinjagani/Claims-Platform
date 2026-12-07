/** Formatting shared by every feature. Money arrives from the API as exact strings ("6588.13"). */

const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });

export const money = (value: string | number) => usd.format(Number(value));

/** $1,284 / $12.9K / $105K / $4.2M, for tiles and chart axes. */
export function compactMoney(value: number) {
  const abs = Math.abs(value);
  if (abs >= 1_000_000) return `$${(value / 1_000_000).toFixed(1).replace(/\.0$/, "")}M`;
  if (abs >= 10_000) return `$${(value / 1_000).toFixed(abs >= 100_000 ? 0 : 1).replace(/\.0$/, "")}K`;
  return money(value).replace(/\.00$/, "");
}

/** "2026-12-26" -> "Dec 26, 2026". Built from parts so it never shifts with the browser's time zone. */
export function formatDate(value: string | null | undefined) {
  if (!value) return "—";
  const [y, m, d] = value.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

/** A UTC timestamp from the API (naive, no zone) in the reader's local time. */
export const formatDateTime = (utc: string) => new Date(`${utc}Z`).toLocaleString();

/** Today (plus some days) as YYYY-MM-DD in the browser's time zone: the format date inputs use. */
export function isoDate(offsetDays = 0, from: Date = new Date()) {
  const d = new Date(from);
  d.setDate(d.getDate() + offsetDays);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2026-11" -> "Nov" or "Nov 2026". */
export function shortMonth(key: string, withYear = false) {
  const [y, m] = key.split("-").map(Number);
  return withYear ? `${MONTHS[m - 1]} ${y}` : MONTHS[m - 1];
}

/** "2026-11" -> "November 2026". */
export function longMonth(key: string) {
  const [y, m] = key.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString("en-US", { month: "long", year: "numeric" });
}

export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
