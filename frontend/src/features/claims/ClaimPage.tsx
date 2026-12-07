import { Link, useParams } from "react-router";
import { PageHeader } from "../../components/PageHeader";
import { ErrorMessage, Loading } from "../../components/Status";
import { formatDate, money } from "../../lib/format";
import { ActivityPanel } from "../activities/ActivityPanel";
import { AiPanel } from "../ai/AiPanel";
import { useClaim, useClaimAiSummary, useWriteClaimAiSummary } from "./api";
import { StatusPanel } from "./StatusPanel";
import type { ClaimDetail } from "./types";
import "./claims.css";

/** /claims/:claimId: one claim, its money, status, payments and work log. */
export default function ClaimPage() {
  const claimId = Number(useParams().claimId);
  const query = useClaim(claimId);

  if (!Number.isInteger(claimId)) return <ErrorMessage error={new Error("That isn't a claim link.")} />;
  if (query.isPending) return <Loading />;
  if (query.error) {
    return (
      <>
        <PageHeader title="Claim" />
        <section className="content"><ErrorMessage error={query.error} /><Link to="/claims">Back to all claims</Link></section>
      </>
    );
  }

  const data = query.data;
  const { claim } = data;
  return (
    <>
      <PageHeader title={`${claim.account_id}/${claim.claim_number}`} eyebrow={<Link to="/claims">All claims</Link>} />
      <section className="content">
        <div className="detail-grid">
          <div className="detail-main">
            <ClaimFacts data={data} />
            <ClaimAiSummary claimId={claim.id} />
            <StatusPanel data={data} />
            <Payments data={data} />
          </div>
          <ActivityPanel claimId={claim.id} activities={data.activities} />
        </div>
      </section>
    </>
  );
}

function ClaimAiSummary({ claimId }: { claimId: number }) {
  return (
    <AiPanel
      title="Summary"
      intro="Get a few sentences on what has happened with this claim, where the money stands and what to do next, written from its records and work log."
      changed="The claim has changed"
      saved={useClaimAiSummary(claimId)}
      write={useWriteClaimAiSummary(claimId)}
    />
  );
}

function ClaimFacts({ data }: { data: ClaimDetail }) {
  const { claim, summary, hospital } = data;
  return (
    <article className="panel">
      <span className="eyebrow">{hospital?.hospital_name ?? claim.account_id}</span>
      <h2>{claim.account_id}/{claim.claim_number}</h2>
      <p className="muted">
        Patient {claim.patient_ref ?? "unknown"} · {summary.payer_name ?? "Unknown payer"} · {claim.denial_reason ?? "No denial reason"}
      </p>
      <div className="detail-stats">
        <Stat label="Expected" value={money(summary.expected_amount)} />
        <Stat label="Received" value={money(summary.received_amount)} note={summary.payment_state} />
        <Stat label="Still owed" value={money(summary.balance)} />
      </div>
      <dl className="facts">
        <dt>Service</dt><dd>{formatDate(claim.date_of_service)}</dd>
        <dt>Denied</dt><dd>{formatDate(claim.denial_date)}</dd>
        <dt>Denial received</dt><dd>{formatDate(claim.denial_received_date)}</dd>
        <dt>Appeal deadline</dt>
        <dd>
          {formatDate(summary.appeal_deadline)}{summary.deadline_estimated && " (estimated)"}
          {claim.status === "New" && summary.days_left !== null && (
            <span className={summary.days_left < 0 ? "late" : ""}>
              {" · "}{summary.days_left < 0 ? `passed ${-summary.days_left} days ago` : `${summary.days_left} days left`}
            </span>
          )}
        </dd>
        {claim.appeal_filed_on && <><dt>Appeal filed</dt><dd>{formatDate(claim.appeal_filed_on)}</dd></>}
        <dt>Next follow-up</dt><dd>{formatDate(summary.next_follow_up)}</dd>
      </dl>
      {summary.issues.map((issue) => <div className="alert" key={issue}>{issue}</div>)}
    </article>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note?: string }) {
  return <article className="card"><span>{label}</span><strong>{value}</strong>{note && <small>{note}</small>}</article>;
}

function Payments({ data }: { data: ClaimDetail }) {
  return (
    <article className="panel">
      <h3>Payments</h3>
      {data.payments.length === 0 ? <p className="muted">No payments received yet.</p> : (
        <table>
          <thead><tr><th>Date</th><th>Reference</th><th className="num">Amount</th></tr></thead>
          <tbody>
            {data.payments.map((p) => (
              <tr key={p.id}>
                <td>{formatDate(p.payment_date)}</td>
                <td>{p.reference ?? <span className="muted">No reference</span>}</td>
                <td className="num">{money(p.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </article>
  );
}
