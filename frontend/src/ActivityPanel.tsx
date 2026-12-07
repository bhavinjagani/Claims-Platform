import { FormEvent, useState } from "react";
import { api } from "./api";
import { formatDate } from "./ClaimLists";

type Version = { revision: number; type: string; activity_date: string; text: string; written_by: string; written_at: string; replaced_by: string; replaced_at: string };
export type Activity = {
  id: number;
  type: string;
  activity_date: string;
  text: string;
  author: string;
  imported: boolean;
  revision: number;
  edited_at: string | null;
  edited_by: string | null;
  follow_up_set_to: string | null;
  can_edit: boolean;
  earlier_versions: Version[];
};

const TYPES = ["Call", "Email", "Chat", "Note"];

/** YYYY-MM-DD in the browser's time zone, offset by some days. */
function isoDate(offsetDays = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const when = (utc: string) => new Date(utc + "Z").toLocaleString();

export function ActivityPanel({ claimId, activities, onChange }: { claimId: number; activities: Activity[]; onChange: () => void }) {
  return (
    <aside className="panel activity-panel">
      <h3>Work log</h3>
      <NewEntryForm claimId={claimId} onSaved={onChange} />
      <div className="timeline">
        {activities.length === 0 && <p className="muted">Nothing logged yet.</p>}
        {activities.map((a) => <Entry key={a.id} claimId={claimId} activity={a} onSaved={onChange} />)}
      </div>
    </aside>
  );
}

function TypePicker({ value, onChange }: { value: string; onChange: (t: string) => void }) {
  return (
    <div className="type-picker" role="radiogroup" aria-label="Type">
      {TYPES.map((t) => (
        <button key={t} type="button" role="radio" aria-checked={value === t} className={value === t ? "on" : ""} onClick={() => onChange(t)}>
          {t}
        </button>
      ))}
    </div>
  );
}

function NewEntryForm({ claimId, onSaved }: { claimId: number; onSaved: () => void }) {
  const [type, setType] = useState("Call");
  const [date, setDate] = useState(isoDate());
  const [text, setText] = useState("");
  const [setFollowUp, setSetFollowUp] = useState(false);
  const [followUp, setFollowUpDate] = useState(isoDate(14));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.addActivity(claimId, { type, activity_date: date, text, next_follow_up: setFollowUp ? followUp : undefined });
      setText("");
      setSetFollowUp(false);
      setDate(isoDate());
      onSaved();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="entry-form" onSubmit={submit}>
      <TypePicker value={type} onChange={setType} />
      <textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={5000} required
        placeholder={type === "Call" ? "Who did you speak to, and what did they say?" : "What happened?"} />
      <div className="entry-options">
        <label>Date <input type="date" value={date} max={isoDate()} onChange={(e) => setDate(e.target.value)} required /></label>
        <label className="check">
          <input type="checkbox" checked={setFollowUp} onChange={(e) => setSetFollowUp(e.target.checked)} /> Set next follow-up
        </label>
        {setFollowUp && <input type="date" aria-label="Next follow-up" value={followUp} min={isoDate()} onChange={(e) => setFollowUpDate(e.target.value)} required />}
      </div>
      {error && <div className="alert">{error}</div>}
      <button disabled={busy}>{busy ? "Saving…" : `Log ${type.toLowerCase()}`}</button>
    </form>
  );
}

function Entry({ claimId, activity: a, onSaved }: { claimId: number; activity: Activity; onSaved: () => void }) {
  const [editing, setEditing] = useState(false);
  const [type, setType] = useState(a.type);
  const [date, setDate] = useState(a.activity_date);
  const [text, setText] = useState(a.text);
  const [error, setError] = useState("");

  function startEditing() {
    setType(a.type);
    setDate(a.activity_date);
    setText(a.text);
    setError("");
    setEditing(true);
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    try {
      await api.correctActivity(claimId, a.id, { type, activity_date: date, text, expected_revision: a.revision });
      setEditing(false);
      onSaved();
    } catch (err: any) {
      setError(err.message);
    }
  }

  if (editing) {
    return (
      <article>
        <form className="entry-form" onSubmit={save}>
          <TypePicker value={type} onChange={setType} />
          <textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={5000} required />
          <label>Date <input type="date" value={date} max={isoDate()} onChange={(e) => setDate(e.target.value)} required /></label>
          <p className="muted small">The current version will be kept in this entry's history.</p>
          {error && <div className="alert">{error}</div>}
          <div className="form-actions">
            <button>Save correction</button>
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
        {a.edited_by && <em className="tag" title={`Edited by ${a.edited_by} on ${when(a.edited_at!)}`}>edited</em>}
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
                {v.revision === 1 ? "Original" : `Version ${v.revision}`} by {v.written_by} · replaced by {v.replaced_by}, {when(v.replaced_at)}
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
