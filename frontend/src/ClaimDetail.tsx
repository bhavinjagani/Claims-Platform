import { FormEvent, useState } from "react";
import { api } from "./api";
import { ClaimSummary, formatDate, money } from "./ClaimLists";

type StatusEvent = {
  id: number;
  from_status: string | null;
  to_status: string;
  reason: string | null;
  appeal_filed_on: string | null;
  changed_by: string;
  changed_at: string;
};
type Payment = { id: number; payment_date: string; amount: string; reference: string | null };
type Activity = { id: number; activity_date: string; author: string; type: string; text: string };
export type ClaimDetailData = {
  claim: { id: number; account_id: string; claim_number: string; patient_ref: string | null; status: string; denial_reason: string | null; date_of_service: string | null; denial_date: string | null; denial_received_date: string | null; appeal_filed_on: string | null };
  summary: ClaimSummary;
  hospital: { hospital_name: string } | null;
  payments: Payment[];
  activities: Activity[];
  status_history: StatusEvent[];
  allowed_statuses: string[];
};

/** Today's date as YYYY-MM-DD in the browser's time zone (an input's value format). */
function isoDate(offsetDays = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const ACTION_LABELS: Record<string, string> = {
  New: "Move back to New",
  Appealed: "Mark appealed",
  "In Review": "Payer is reviewing",
  "Denied - Final": "Close as Denied - Final"
};

export function ClaimDetail({ data, onChange }: { data: ClaimDetailData; onChange: () => void }) {
  const { claim, summary, hospital, payments, activities } = data;
  const [note, setNote] = useState("");

  async function submitNote(e: FormEvent) {
    e.preventDefault();
    await api.addActivity(claim.id, { activity_date: isoDate(), type: "Note", text: note });
    setNote("");
    onChange();
  }

  return (
    <div className="detail-grid">
      <div className="detail-main">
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

        <StatusPanel data={data} onChange={onChange} />

        <article className="panel">
          <h3>Payments</h3>
          {payments.length === 0 ? <p className="muted">No payments received yet.</p> : (
            <table>
              <thead><tr><th>Date</th><th>Reference</th><th className="num">Amount</th></tr></thead>
              <tbody>
                {payments.map((p) => (
                  <tr key={p.id} className="static">
                    <td>{formatDate(p.payment_date)}</td>
                    <td>{p.reference ?? <span className="muted">No reference</span>}</td>
                    <td className="num">{money(p.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </article>
      </div>

      <aside className="panel">
        <h3>Activity</h3>
        <form onSubmit={submitNote}>
          <textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add a call, email, chat or note…" required />
          <button>Add entry</button>
        </form>
        <div className="timeline">
          {activities.map((item) => (
            <article key={item.id}>
              <span>{formatDate(item.activity_date)} · {item.author}</span>
              <strong>{item.type}</strong>
              <p>{item.text}</p>
            </article>
          ))}
        </div>
      </aside>
    </div>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note?: string }) {
  return <article className="card"><span>{label}</span><strong>{value}</strong>{note && <small>{note}</small>}</article>;
}

function StatusPanel({ data, onChange }: { data: ClaimDetailData; onChange: () => void }) {
  const { claim, status_history, allowed_statuses } = data;
  const [target, setTarget] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [filedOn, setFiledOn] = useState(isoDate());
  const [followUp, setFollowUp] = useState(isoDate(14));
  const [error, setError] = useState("");
  const [warnings, setWarnings] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  const closed = claim.status === "Denied - Final";
  const reasonRequired = target === "Denied - Final" || closed;
  const asksFollowUp = target === "Appealed" || target === "In Review";

  function choose(status: string) {
    setTarget(status);
    setReason("");
    setError("");
    setWarnings([]);
    setFiledOn(isoDate());
    setFollowUp(isoDate(14));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!target) return;
    setBusy(true);
    setError("");
    try {
      const result = await api.changeStatus(claim.id, {
        status: target,
        expected_status: claim.status,
        reason: reason.trim() || undefined,
        appeal_filed_on: target === "Appealed" ? filedOn : undefined,
        next_follow_up: asksFollowUp && followUp ? followUp : undefined
      });
      setWarnings(result.warnings);
      setTarget(null);
      onChange();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="panel">
      <h3>Status: <span className="status">{claim.status}</span></h3>
      {closed && <p className="muted">This claim is closed. You can still log work on it, or reopen it with a reason.</p>}
      {warnings.map((w) => <div className="alert" key={w}>{w}</div>)}

      <div className="status-actions">
        {allowed_statuses.map((status) => (
          <button
            key={status}
            type="button"
            className={`${status === "Denied - Final" ? "danger" : ""} ${target === status ? "selected" : ""}`}
            onClick={() => choose(status)}
          >
            {closed ? `Reopen as ${status}` : ACTION_LABELS[status]}
          </button>
        ))}
      </div>

      {target && (
        <form className="status-form" onSubmit={submit}>
          {target === "Appealed" && (
            <label>Date the appeal was filed
              <input type="date" value={filedOn} max={isoDate()} required onChange={(e) => setFiledOn(e.target.value)} />
            </label>
          )}
          {asksFollowUp && (
            <label>Next follow-up
              <input type="date" value={followUp} min={isoDate()} onChange={(e) => setFollowUp(e.target.value)} />
            </label>
          )}
          <label>
            {reasonRequired ? (closed ? "Why are you reopening this claim?" : "Why is this denial final?") : "Note (optional)"}
            <textarea value={reason} required={reasonRequired} maxLength={2000} onChange={(e) => setReason(e.target.value)} />
          </label>
          {error && <div className="alert">{error}</div>}
          <div className="form-actions">
            <button disabled={busy}>{busy ? "Saving…" : `Confirm: ${closed ? "reopen as " : ""}${target}`}</button>
            <button type="button" className="secondary" onClick={() => setTarget(null)}>Cancel</button>
          </div>
        </form>
      )}

      <h4>History</h4>
      <ol className="history">
        {status_history.map((event) => (
          <li key={event.id}>
            <strong>{event.from_status ? `${event.from_status} → ${event.to_status}` : `Started as ${event.to_status}`}</strong>
            <span className="muted"> · {new Date(event.changed_at + "Z").toLocaleString()} · {event.changed_by}</span>
            {event.appeal_filed_on && <div>Appeal filed {formatDate(event.appeal_filed_on)}</div>}
            {event.reason && <div className="history-reason">“{event.reason}”</div>}
          </li>
        ))}
      </ol>
    </article>
  );
}
