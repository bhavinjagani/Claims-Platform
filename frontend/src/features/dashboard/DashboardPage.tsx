import { PageHeader } from "../../components/PageHeader";
import { ErrorMessage, Loading } from "../../components/Status";
import { compactMoney, longMonth, money, plural, shortMonth } from "../../lib/format";
import { AiPanel } from "../ai/AiPanel";
import { useDashboard, useDashboardNarrative, useWriteDashboardNarrative } from "./api";
import { Breakdown } from "./Breakdown";
import { MonthlyChart } from "./MonthlyChart";
import "./dashboard.css";

/** Money recovered: this month, by month, by hospital and by payer. */
export default function DashboardPage() {
  const { data, isPending, error } = useDashboard();
  if (isPending) return <><PageHeader title="Recovery dashboard" /><Loading /></>;
  if (error) return <><PageHeader title="Recovery dashboard" /><section className="content"><ErrorMessage error={error} /></section></>;

  const thisMonth = Number(data.this_month.recovered);
  const lastMonth = Number(data.last_month.recovered);

  return (
    <>
    <PageHeader title="Recovery dashboard" />
    <div className="content dashboard">
      <section className="tiles">
        <article className="tile hero">
          <span>Recovered in {longMonth(data.this_month.month)}</span>
          <strong>{money(thisMonth)}</strong>
          <small>
            {plural(data.this_month.payments, "payment")} so far ·{" "}
            {longMonth(data.last_month.month)}: {money(lastMonth)}
          </small>
        </article>
        <article className="tile">
          <span>Recovered, all time</span>
          <strong>{compactMoney(Number(data.total_recovered))}</strong>
          <small>Payments matched to a claim</small>
        </article>
        <article className="tile">
          <span>Unmatched payments</span>
          <strong>{compactMoney(Number(data.unmatched_total))}</strong>
          <small>
            {data.unmatched_count} waiting for their claim to be imported. Deposits total {money(data.deposits_total)}.
          </small>
        </article>
        <article className="tile">
          <span>Still owed on open claims</span>
          <strong>{compactMoney(Number(data.still_owed))}</strong>
          <small>Expected minus received, open claims only</small>
        </article>
      </section>

      <DashboardNarrative />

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
                  <td>{shortMonth(r.month, true)}</td>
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
    </>
  );
}

function DashboardNarrative() {
  return (
    <AiPanel
      title="What the numbers say"
      intro="Get a short explanation of this dashboard: how this month compares with last month, and where the money is coming from and still owed."
      changed="Payments or claims have changed"
      saved={useDashboardNarrative()}
      write={useWriteDashboardNarrative()}
    />
  );
}
