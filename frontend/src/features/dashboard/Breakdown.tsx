import { money } from "../../lib/format";

/* A ranked list with a bar under each name; the exact figure stays in its own column. */

export type BreakdownRow = { key: string; name: string; recovered: string; owed: string; unmatched?: string };

export function Breakdown({ title, rows, note }: { title: string; rows: BreakdownRow[]; note: string }) {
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
