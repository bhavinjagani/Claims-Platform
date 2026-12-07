import { useEffect, useState } from "react";
import { api } from "./api";

export type ClaimSummary = {
  id: number;
  account_id: string;
  hospital_name: string | null;
  claim_number: string;
  payer_name: string | null;
  status: string;
  payment_state: string;
  expected_amount: string;
  received_amount: string;
  balance: string;
  appeal_deadline: string | null;
  deadline_estimated: boolean;
  days_left: number | null;
  next_follow_up: string | null;
  issues: string[];
  reason: string | null;
};
type WorklistGroup = { key: string; title: string; description: string; claims: ClaimSummary[] };
type Worklist = { today: string; groups: WorklistGroup[]; waiting_count: number };

const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
export const money = (value: string | number) => usd.format(Number(value));

/** "2026-12-26" -> "Dec 26, 2026". Built from parts so the date never shifts with the browser's time zone. */
export function formatDate(value: string | null) {
  if (!value) return "—";
  const [y, m, d] = value.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export function WorklistView({ onOpen }: { onOpen: (id: number) => void }) {
  const [worklist, setWorklist] = useState<Worklist | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api.worklist().then(setWorklist).catch((e) => setError(e.message)); }, []);

  if (error) return <div className="alert">{error}</div>;
  if (!worklist) return <p>Loading…</p>;
  const total = worklist.groups.reduce((n, g) => n + g.claims.length, 0);

  return (
    <div className="worklist">
      <p className="lead">
        {total === 0 ? "Nothing to work today." : `${total} claim${total === 1 ? "" : "s"} to work today, most urgent first.`}
        {worklist.waiting_count > 0 && ` ${worklist.waiting_count} appealed claim${worklist.waiting_count === 1 ? " is" : "s are"} waiting for a later follow-up (see All claims).`}
      </p>
      {worklist.groups.map((group) => (
        <section key={group.key} className={`group group-${group.key}`}>
          <h2>{group.title} <span className="count">{group.claims.length}</span></h2>
          <p className="group-description">{group.description}</p>
          {group.claims.length === 0
            ? <p className="empty">None today.</p>
            : <ClaimsTable claims={group.claims} onOpen={onOpen} showReason />}
        </section>
      ))}
    </div>
  );
}

export function AllClaimsView({ onOpen }: { onOpen: (id: number) => void }) {
  const [claims, setClaims] = useState<ClaimSummary[] | null>(null);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    // Wait for typing to pause before asking the server.
    const timer = setTimeout(() => {
      api.claims({ q: search || undefined, status: status || undefined }).then(setClaims).catch((e) => setError(e.message));
    }, 250);
    return () => clearTimeout(timer);
  }, [search, status]);

  return (
    <div className="all-claims">
      <div className="filters">
        <input type="search" placeholder="Search claim number, hospital or payer" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
          <option value="">All statuses</option>
          {["New", "Appealed", "In Review", "Denied - Final", "Paid in full"].map((s) => <option key={s}>{s}</option>)}
        </select>
      </div>
      {error && <div className="alert">{error}</div>}
      {claims === null ? <p>Loading…</p> : claims.length === 0 ? <p className="empty">No claims match.</p> : <ClaimsTable claims={claims} onOpen={onOpen} />}
    </div>
  );
}

function ClaimsTable({ claims, onOpen, showReason = false }: { claims: ClaimSummary[]; onOpen: (id: number) => void; showReason?: boolean }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Claim</th><th>Hospital</th><th>Payer</th><th>Status</th>
            <th className="num">Still owed</th><th>{showReason ? "Why today" : "Deadline"}</th>
          </tr>
        </thead>
        <tbody>
          {claims.map((c) => (
            <tr key={c.id} onClick={() => onOpen(c.id)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && onOpen(c.id)}>
              <td><strong>{c.account_id}/{c.claim_number}</strong></td>
              <td>{c.hospital_name ?? c.account_id}</td>
              <td>{c.payer_name ?? <span className="muted">Unknown payer</span>}</td>
              <td>
                <span className="status">{c.status}</span>
                {c.payment_state !== "Unpaid" && <small>{c.payment_state}</small>}
              </td>
              <td className="num">
                {money(c.balance)}
                {c.payment_state === "Partially paid" && <small>of {money(c.expected_amount)}</small>}
              </td>
              <td>
                {showReason ? c.reason : <Deadline claim={c} />}
                {showReason && c.status === "New" && c.appeal_deadline && <small>Deadline {formatDate(c.appeal_deadline)}{c.deadline_estimated && " (estimated)"}</small>}
                {c.issues.length > 0 && <small className="warning" title={c.issues.join("\n")}>⚠ {c.issues.length === 1 ? c.issues[0] : `${c.issues.length} things to check`}</small>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Deadline({ claim }: { claim: ClaimSummary }) {
  if (!claim.appeal_deadline) return <span className="muted">No deadline</span>;
  // Days left only matter until the appeal is filed.
  const left = claim.status === "New" && claim.days_left !== null
    ? claim.days_left < 0 ? `passed ${-claim.days_left} days ago` : `${claim.days_left} days left`
    : null;
  return (
    <>
      {formatDate(claim.appeal_deadline)}{claim.deadline_estimated && " (estimated)"}
      {left && <small>{left}</small>}
    </>
  );
}
