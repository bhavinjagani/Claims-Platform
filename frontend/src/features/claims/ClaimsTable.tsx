import { Link, useNavigate } from "react-router";
import { formatDate, money } from "../../lib/format";
import type { ClaimSummary } from "./types";

/** The claim table used by the worklist and All claims. Rows open the claim page. */
export function ClaimsTable({ claims, showReason = false }: { claims: ClaimSummary[]; showReason?: boolean }) {
  const navigate = useNavigate();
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
            <tr key={c.id} className="clickable" onClick={() => navigate(`/claims/${c.id}`)}>
              {/* A real link: keyboard users can tab to it, and it opens in a new tab. */}
              <td><Link className="claim-link" to={`/claims/${c.id}`} onClick={(e) => e.stopPropagation()}><strong>{c.account_id}/{c.claim_number}</strong></Link></td>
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
                {showReason && c.status === "New" && c.appeal_deadline && (
                  <small>Deadline {formatDate(c.appeal_deadline)}{c.deadline_estimated && " (estimated)"}</small>
                )}
                {c.issues.length > 0 && (
                  <small className="warning" title={c.issues.join("\n")}>
                    ⚠ {c.issues.length === 1 ? c.issues[0] : `${c.issues.length} things to check`}
                  </small>
                )}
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
