import { useState } from "react";
import { compactMoney, money, plural, shortMonth } from "../../lib/format";
import type { MonthRow } from "./api";
import { columnPath, niceStep } from "./chartMath";

/* One series, so the panel title names it and there's no legend. Hover or focus a month for its
   tooltip; the table view below the chart lists every value. */

const W = 720, H = 240, PAD = { top: 24, right: 12, bottom: 28, left: 56 };

export function MonthlyChart({ rows }: { rows: MonthRow[] }) {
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
            <text x={PAD.left - 8} y={y(v)} dy="0.32em" textAnchor="end" className="tick">{compactMoney(v)}</text>
          </g>
        ))}
        {rows.map((r, i) => {
          const cx = PAD.left + band * i + band / 2;
          const v = values[i];
          return (
            <g key={r.month}>
              <path d={columnPath(cx - barW / 2, barW, y(0), y(v))} className={`column ${active === i ? "on" : ""}`} />
              {labelled.has(i) && (
                <text x={cx} y={v >= 0 ? y(v) - 6 : y(v) + 14} textAnchor="middle" className="value">{compactMoney(v)}</text>
              )}
              <text x={cx} y={H - 8} textAnchor="middle" className="tick">
                {shortMonth(r.month, i === 0 || r.month.endsWith("-01"))}
              </text>
              {/* Hit target: the whole band, taller and wider than the mark. */}
              <rect
                x={PAD.left + band * i} y={PAD.top} width={band} height={plotH} className="hit"
                tabIndex={0} aria-label={`${shortMonth(r.month, true)}: ${money(v)} recovered from ${r.payments} payments`}
                onMouseEnter={() => setActive(i)} onFocus={() => setActive(i)} onBlur={() => setActive(null)}
              />
            </g>
          );
        })}
      </svg>
      {tip && active !== null && (
        <div className="tooltip" style={{ left: `${((PAD.left + band * active + band / 2) / W) * 100}%` }}>
          <strong>{shortMonth(tip.month, true)}</strong>
          <div>{money(tip.recovered)} recovered</div>
          <div className="muted">{plural(tip.payments, "payment")}</div>
          {Number(tip.unmatched) !== 0 && <div className="muted">+ {money(tip.unmatched)} unmatched</div>}
        </div>
      )}
    </div>
  );
}
