import { useEffect, useState } from "react";
import { api } from "./api";
import { money } from "./ClaimLists";

type MonthTotal = { month: string; recovered: string; payments: number };
type MonthRow = MonthTotal & { unmatched: string };
type HospitalRow = { account_id: string; name: string; recovered: string; unmatched: string; still_owed: string };
type PayerRow = { payer_id: number | null; name: string; recovered: string; still_owed: string };
type DashboardData = {
  today: string;
  this_month: MonthTotal;
  last_month: MonthTotal;
  total_recovered: string;
  unmatched_total: string;
  unmatched_count: number;
  deposits_total: string;
  still_owed: string;
  by_month: MonthRow[];
  by_hospital: HospitalRow[];
  by_payer: PayerRow[];
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const monthName = (key: string, withYear = false) => {
  const [y, m] = key.split("-").map(Number);
  return withYear ? `${MONTHS[m - 1]} ${y}` : MONTHS[m - 1];
};
const longMonth = (key: string) => {
  const [y, m] = key.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString("en-US", { month: "long", year: "numeric" });
};

/** $1,284 / $12.9K / $4.2M: compact for tiles and axis ticks. */
function compact(value: number) {
  const abs = Math.abs(value);
  if (abs >= 1_000_000) return `$${(value / 1_000_000).toFixed(1).replace(/\.0$/, "")}M`;
  if (abs >= 10_000) return `$${(value / 1_000).toFixed(abs >= 100_000 ? 0 : 1).replace(/\.0$/, "")}K`;
  return money(value).replace(/\.00$/, "");
}

export function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api.dashboard().then(setData).catch((e) => setError(e.message)); }, []);

  if (error) return <div className="alert">{error}</div>;
  if (!data) return <p>Loading…</p>;

  const thisMonth = Number(data.this_month.recovered);
  const lastMonth = Number(data.last_month.recovered);

  return (
    <div className="dashboard">
      <section className="tiles">
        <article className="tile hero">
          <span>Recovered in {longMonth(data.this_month.month)}</span>
          <strong>{money(thisMonth)}</strong>
          <small>
            {data.this_month.payments} payment{data.this_month.payments === 1 ? "" : "s"} so far ·{" "}
            {longMonth(data.last_month.month)}: {money(lastMonth)}
          </small>
        </article>
        <article className="tile">
          <span>Recovered, all time</span>
          <strong>{compact(Number(data.total_recovered))}</strong>
          <small>Payments matched to a claim</small>
        </article>
        <article className="tile">
          <span>Unmatched payments</span>
          <strong>{compact(Number(data.unmatched_total))}</strong>
          <small>
            {data.unmatched_count} waiting for their claim to be imported. Deposits total {money(data.deposits_total)}.
          </small>
        </article>
        <article className="tile">
          <span>Still owed on open claims</span>
          <strong>{compact(Number(data.still_owed))}</strong>
          <small>Expected minus received, open claims only</small>
        </article>
      </section>

      <section className="panel">
        <h2>Recovered by month</h2>
        <p className="muted small">Payments received in each month, last 12 months. Reversals count as negative.</p>
        <MonthlyChart rows={data.by_month} />
        <details className="table-view">
          <summary>Show as table</summary>
          <table>
            <thead><tr><th>Month</th><th className="num">Recovered</th><th className="num">Payments</th><th className="num">Unmatched</th></tr></thead>
            <tbody>
              {data.by_month.map((r) => (
                <tr key={r.month} className="static">
                  <td>{monthName(r.month, true)}</td>
                  <td className="num">{money(r.recovered)}</td>
                  <td className="num">{r.payments}</td>
                  <td className="num">{money(r.unmatched)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </section>

      <div className="breakdowns">
        <Breakdown
          title="By hospital"
          rows={data.by_hospital.map((h) => ({ key: h.account_id, name: h.name, recovered: h.recovered, owed: h.still_owed, unmatched: h.unmatched }))}
          note="Unmatched payments are listed under their hospital but not in its recovered total."
        />
        <Breakdown
          title="By payer"
          rows={data.by_payer.map((p) => ({ key: String(p.payer_id), name: p.name, recovered: p.recovered, owed: p.still_owed }))}
          note="Unmatched payments can't be assigned to a payer until their claim arrives."
        />
      </div>
    </div>
  );
}

/* ---- Monthly column chart: one series, so the title names it and there's no legend. ---- */

const W = 720, H = 240, PAD = { top: 24, right: 12, bottom: 28, left: 56 };

function niceStep(range: number, ticks = 4) {
  const raw = range / ticks || 1;
  const pow = 10 ** Math.floor(Math.log10(raw));
  return ([1, 2, 2.5, 5, 10].find((m) => m * pow >= raw) ?? 10) * pow;
}

/** A column from the baseline with a 4px rounded data-end and a square base. */
function columnPath(x: number, w: number, y0: number, y1: number) {
  const up = y1 < y0;
  const h = Math.abs(y0 - y1);
  if (h < 0.5) return "";
  const r = Math.min(4, h, w / 2);
  const end = up ? y1 + r : y1 - r;
  const tip = y1;
  return `M${x},${y0} V${end} Q${x},${tip} ${x + r},${tip} H${x + w - r} Q${x + w},${tip} ${x + w},${end} V${y0} Z`;
}

function MonthlyChart({ rows }: { rows: MonthRow[] }) {
  const [active, setActive] = useState<number | null>(null);
  const values = rows.map((r) => Number(r.recovered));
  const step = niceStep(Math.max(...values, 0) - Math.min(...values, 0));
  const top = Math.max(step, Math.ceil(Math.max(...values, 0) / step) * step);
  const bottom = Math.floor(Math.min(...values, 0) / step) * step;
  const plotH = H - PAD.top - PAD.bottom;
  const y = (v: number) => PAD.top + ((top - v) / (top - bottom)) * plotH;
  const band = (W - PAD.left - PAD.right) / rows.length;
  const barW = Math.min(24, band * 0.6);
  const ticks: number[] = [];
  for (let v = bottom; v <= top + step / 2; v += step) ticks.push(v);

  // Label sparingly: the current month and the peak.
  const peak = values.indexOf(Math.max(...values));
  const labelled = new Set([rows.length - 1, peak].filter((i) => values[i] !== 0));
  const tip = active !== null ? rows[active] : null;

  return (
    <div className="chart" onMouseLeave={() => setActive(null)}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Amount recovered per month for the last 12 months; the table below lists every value">
        {ticks.map((v) => (
          <g key={v}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(v)} y2={y(v)} className={v === 0 ? "baseline" : "grid"} />
            <text x={PAD.left - 8} y={y(v)} dy="0.32em" textAnchor="end" className="tick">{compact(v)}</text>
          </g>
        ))}
        {rows.map((r, i) => {
          const cx = PAD.left + band * i + band / 2;
          const v = values[i];
          return (
            <g key={r.month}>
              <path d={columnPath(cx - barW / 2, barW, y(0), y(v))} className={`column ${active === i ? "on" : ""}`} />
              {labelled.has(i) && (
                <text x={cx} y={v >= 0 ? y(v) - 6 : y(v) + 14} textAnchor="middle" className="value">{compact(v)}</text>
              )}
              <text x={cx} y={H - 8} textAnchor="middle" className="tick">
                {monthName(r.month, i === 0 || r.month.endsWith("-01"))}
              </text>
              {/* Hit target: the whole band, taller and wider than the mark. */}
              <rect
                x={PAD.left + band * i} y={PAD.top} width={band} height={plotH} className="hit"
                tabIndex={0} aria-label={`${monthName(r.month, true)}: ${money(v)} recovered from ${r.payments} payments`}
                onMouseEnter={() => setActive(i)} onFocus={() => setActive(i)} onBlur={() => setActive(null)}
              />
            </g>
          );
        })}
      </svg>
      {tip && active !== null && (
        <div className="tooltip" style={{ left: `${((PAD.left + band * active + band / 2) / W) * 100}%` }}>
          <strong>{monthName(tip.month, true)}</strong>
          <div>{money(tip.recovered)} recovered</div>
          <div className="muted">{tip.payments} payment{tip.payments === 1 ? "" : "s"}</div>
          {Number(tip.unmatched) !== 0 && <div className="muted">+ {money(tip.unmatched)} unmatched</div>}
        </div>
      )}
    </div>
  );
}

/* ---- Breakdown tables: a ranked list with a bar under each name; the exact figure stays in its own column. ---- */

type BreakdownRow = { key: string; name: string; recovered: string; owed: string; unmatched?: string };

function Breakdown({ title, rows, note }: { title: string; rows: BreakdownRow[]; note: string }) {
  const max = Math.max(...rows.map((r) => Number(r.recovered)), 0);
  const showUnmatched = rows.some((r) => r.unmatched !== undefined && Number(r.unmatched) !== 0);
  return (
    <section className="panel">
      <h2>{title}</h2>
      <table className="breakdown">
        <thead>
          <tr>
            <th>Name</th><th className="num">Recovered</th>
            {showUnmatched && <th className="num">Unmatched</th>}
            <th className="num">Still owed</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const value = Number(r.recovered);
            return (
              <tr key={r.key} className="static">
                <td className="name-cell">
                  {r.name}
                  {/* The bar sits under the name so names get the full width; its figure is in the next column. */}
                  <span className="bar-track" aria-hidden="true">
                    {value > 0 && <span className="inline-bar" style={{ width: `${(value / max) * 100}%` }} />}
                  </span>
                </td>
                <td className={`num ${value === 0 ? "muted" : ""}`}>{money(value)}</td>
                {showUnmatched && <td className="num muted">{Number(r.unmatched) ? money(r.unmatched!) : "—"}</td>}
                <td className="num">{money(r.owed)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="muted small">{note}</p>
    </section>
  );
}
