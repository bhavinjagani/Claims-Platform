import { PageHeader } from "../../components/PageHeader";
import { ErrorMessage, Loading } from "../../components/Status";
import { plural } from "../../lib/format";
import { ClaimsTable } from "../claims/ClaimsTable";
import "../claims/claims.css";
import { useWorklist } from "./api";
import "./worklist.css";

/** Today's claims to work, most urgent first. The grouping and order come from the server. */
export default function WorklistPage() {
  const { data: worklist, isPending, error } = useWorklist();

  return (
    <>
      <PageHeader title="Today’s work" />
      <section className="content">
        {error && <ErrorMessage error={error} />}
        {isPending ? <Loading /> : worklist && (
          <div className="worklist">
            <Lead total={worklist.groups.reduce((n, g) => n + g.claims.length, 0)} waiting={worklist.waiting_count} />
            {worklist.groups.map((group) => (
              <section key={group.key} className={`group group-${group.key}`}>
                <h2>{group.title} <span className="count">{group.claims.length}</span></h2>
                <p className="group-description">{group.description}</p>
                {group.claims.length === 0 ? <p className="empty">None today.</p> : <ClaimsTable claims={group.claims} showReason />}
              </section>
            ))}
          </div>
        )}
      </section>
    </>
  );
}

function Lead({ total, waiting }: { total: number; waiting: number }) {
  return (
    <p className="lead">
      {total === 0 ? "Nothing to work today." : `${plural(total, "claim")} to work today, most urgent first.`}
      {waiting > 0 && ` ${plural(waiting, "appealed claim")} ${waiting === 1 ? "is" : "are"} waiting for a later follow-up (see All claims).`}
    </p>
  );
}
