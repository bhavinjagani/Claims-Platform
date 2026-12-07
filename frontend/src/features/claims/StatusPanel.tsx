import { FormEvent, useState } from "react";
import { ErrorMessage } from "../../components/Status";
import { formatDate, formatDateTime, isoDate } from "../../lib/format";
import { useChangeStatus } from "./api";
import type { ClaimDetail } from "./types";

const ACTION_LABELS: Record<string, string> = {
  New: "Move back to New",
  Appealed: "Mark appealed",
  "In Review": "Payer is reviewing",
  "Denied - Final": "Close as Denied - Final",
};

/** Current status, the moves the server allows from here, and the history of changes. */
export function StatusPanel({ data }: { data: ClaimDetail }) {
  const { claim, status_history, allowed_statuses } = data;
  const changeStatus = useChangeStatus(claim.id);
  const [target, setTarget] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [filedOn, setFiledOn] = useState(isoDate());
  const [followUp, setFollowUp] = useState(isoDate(14));
  const [warnings, setWarnings] = useState<string[]>([]);

  const closed = claim.status === "Denied - Final";
  const reasonRequired = target === "Denied - Final" || closed;
  const asksFollowUp = target === "Appealed" || target === "In Review";

  function choose(status: string) {
    setTarget(status);
    setReason("");
    setWarnings([]);
    setFiledOn(isoDate());
    setFollowUp(isoDate(14));
    changeStatus.reset();
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!target) return;
    changeStatus.mutate(
      {
        status: target,
        expected_status: claim.status,
        reason: reason.trim() || undefined,
        appeal_filed_on: target === "Appealed" ? filedOn : undefined,
        next_follow_up: asksFollowUp && followUp ? followUp : undefined,
      },
      { onSuccess: (result) => { setWarnings(result.warnings); setTarget(null); } },
    );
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
          {changeStatus.error && <ErrorMessage error={changeStatus.error} />}
          <div className="form-actions">
            <button disabled={changeStatus.isPending}>
              {changeStatus.isPending ? "Saving…" : `Confirm: ${closed ? "reopen as " : ""}${target}`}
            </button>
            <button type="button" className="secondary" onClick={() => setTarget(null)}>Cancel</button>
          </div>
        </form>
      )}

      <h4>History</h4>
      <ol className="history">
        {status_history.map((event) => (
          <li key={event.id}>
            <strong>{event.from_status ? `${event.from_status} → ${event.to_status}` : `Started as ${event.to_status}`}</strong>
            <span className="muted"> · {formatDateTime(event.changed_at)} · {event.changed_by}</span>
            {event.appeal_filed_on && <div>Appeal filed {formatDate(event.appeal_filed_on)}</div>}
            {event.reason && <div className="history-reason">“{event.reason}”</div>}
          </li>
        ))}
      </ol>
    </article>
  );
}
