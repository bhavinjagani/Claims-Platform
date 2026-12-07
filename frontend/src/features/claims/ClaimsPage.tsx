import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";
import { PageHeader } from "../../components/PageHeader";
import { ErrorMessage, Loading } from "../../components/Status";
import { useClaims } from "./api";
import { ClaimsTable } from "./ClaimsTable";
import "./claims.css";

const STATUS_FILTERS = ["New", "Appealed", "In Review", "Denied - Final", "Paid in full"];

/** All claims. Search and filter live in the URL, so a search can be shared and survives Back. */
export default function ClaimsPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const status = params.get("status") ?? "";
  const [search, setSearch] = useState(q);

  // Wait for typing to pause before updating the URL (and so the query).
  useEffect(() => {
    const timer = setTimeout(() => update("q", search), 250);
    return () => clearTimeout(timer);
  }, [search]); // eslint-disable-line react-hooks/exhaustive-deps

  function update(key: string, value: string) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (value) next.set(key, value);
      else next.delete(key);
      return next;
    }, { replace: true });
  }

  const claims = useClaims({ q: q || undefined, status: status || undefined });

  return (
    <>
      <PageHeader title="All claims" />
      <section className="content">
        <div className="filters">
          <input type="search" placeholder="Search claim number, hospital or payer" value={search} onChange={(e) => setSearch(e.target.value)} />
          <select value={status} onChange={(e) => update("status", e.target.value)} aria-label="Status">
            <option value="">All statuses</option>
            {STATUS_FILTERS.map((s) => <option key={s}>{s}</option>)}
          </select>
        </div>
        {claims.error && <ErrorMessage error={claims.error} />}
        {claims.isPending ? <Loading /> : claims.data?.length === 0 ? <p className="empty">No claims match.</p> : claims.data && <ClaimsTable claims={claims.data} />}
      </section>
    </>
  );
}
