import { FormEvent, useState } from "react";
import { ErrorMessage } from "../../components/Status";
import { formatDate, formatDateTime, isoDate } from "../../lib/format";
import { useCorrectEntry, useLogWork } from "./api";
import { ACTIVITY_TYPES, type Activity } from "./types";
import "./activities.css";

/** The claim's work log: log a call, email, chat or note, and correct entries without losing the original. */
export function ActivityPanel({ claimId, activities }: { claimId: number; activities: Activity[] }) {
  return (
    <aside className="panel activity-panel">
      <h3>Work log</h3>
      <NewEntryForm claimId={claimId} />
      <div className="timeline">
        {activities.length === 0 && <p className="muted">Nothing logged yet.</p>}
        {activities.map((a) => <Entry key={a.id} claimId={claimId} activity={a} />)}
      </div>
    </aside>
  );
}

function TypePicker({ value, onChange }: { value: string; onChange: (t: string) => void }) {
  return (
    <div className="type-picker" role="radiogroup" aria-label="Type">
      {ACTIVITY_TYPES.map((t) => (
        <button key={t} type="button" role="radio" aria-checked={value === t} className={value === t ? "on" : ""} onClick={() => onChange(t)}>
          {t}
        </button>
      ))}
    </div>
  );
}

function NewEntryForm({ claimId }: { claimId: number }) {
  const logWork = useLogWork(claimId);
  const [type, setType] = useState("Call");
  const [date, setDate] = useState(isoDate());
  const [text, setText] = useState("");
  const [setsFollowUp, setSetsFollowUp] = useState(false);
  const [followUp, setFollowUp] = useState(isoDate(14));

  function submit(e: FormEvent) {
    e.preventDefault();
    logWork.mutate(
      { type, activity_date: date, text, next_follow_up: setsFollowUp ? followUp : undefined },
      { onSuccess: () => { setText(""); setSetsFollowUp(false); setDate(isoDate()); } },
    );
  }

  return (
    <form className="entry-form" onSubmit={submit}>
      <TypePicker value={type} onChange={setType} />
      <textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={5000} required
        placeholder={type === "Call" ? "Who did you speak to, and what did they say?" : "What happened?"} />
      <div className="entry-options">
        <label>Date <input type="date" value={date} max={isoDate()} onChange={(e) => setDate(e.target.value)} required /></label>
        <label className="check">
          <input type="checkbox" checked={setsFollowUp} onChange={(e) => setSetsFollowUp(e.target.checked)} /> Set next follow-up
        </label>
        {setsFollowUp && <input type="date" aria-label="Next follow-up" value={followUp} min={isoDate()} onChange={(e) => setFollowUp(e.target.value)} required />}
      </div>
      {logWork.error && <ErrorMessage error={logWork.error} />}
      <button disabled={logWork.isPending}>{logWork.isPending ? "Saving…" : `Log ${type.toLowerCase()}`}</button>
    </form>
  );
}

function Entry({ claimId, activity: a }: { claimId: number; activity: Activity }) {
  const correct = useCorrectEntry(claimId, a.id);
  const [editing, setEditing] = useState(false);
  const [type, setType] = useState(a.type);
  const [date, setDate] = useState(a.activity_date);
  const [text, setText] = useState(a.text);

  function startEditing() {
    setType(a.type);
    setDate(a.activity_date);
    setText(a.text);
    correct.reset();
    setEditing(true);
  }

  function save(e: FormEvent) {
    e.preventDefault();
    correct.mutate({ type, activity_date: date, text, expected_revision: a.revision }, { onSuccess: () => setEditing(false) });
  }

  if (editing) {
    return (
      <article>
        <form className="entry-form" onSubmit={save}>
          <TypePicker value={type} onChange={setType} />
          <textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={5000} required />
          <label>Date <input type="date" value={date} max={isoDate()} onChange={(e) => setDate(e.target.value)} required /></label>
          <p className="muted small">The current version will be kept in this entry's history.</p>
          {correct.error && <ErrorMessage error={correct.error} />}
          <div className="form-actions">
            <button disabled={correct.isPending}>{correct.isPending ? "Saving…" : "Save correction"}</button>
            <button type="button" className="secondary" onClick={() => setEditing(false)}>Cancel</button>
          </div>
        </form>
      </article>
    );
  }

  return (
    <article>
      <span>
        {formatDate(a.activity_date)} · {a.author}
        {a.imported && <em className="tag">imported</em>}
        {a.edited_by && a.edited_at && <em className="tag" title={`Edited by ${a.edited_by} on ${formatDateTime(a.edited_at)}`}>edited</em>}
      </span>
      <strong>{a.type}</strong>
      <p>{a.text}</p>
      {a.follow_up_set_to && <p className="muted small">Next follow-up set to {formatDate(a.follow_up_set_to)}</p>}
      {a.can_edit && <button type="button" className="link" onClick={startEditing}>Correct</button>}
      {a.earlier_versions.length > 0 && (
        <details className="versions">
          <summary>Earlier versions ({a.earlier_versions.length})</summary>
          {a.earlier_versions.map((v) => (
            <div key={v.revision} className="version">
              <span className="muted small">
                {v.revision === 1 ? "Original" : `Version ${v.revision}`} by {v.written_by} · replaced by {v.replaced_by}, {formatDateTime(v.replaced_at)}
              </span>
              <div><strong>{v.type}</strong> · {formatDate(v.activity_date)}</div>
              <p>{v.text}</p>
            </div>
          ))}
        </details>
      )}
    </article>
  );
}
