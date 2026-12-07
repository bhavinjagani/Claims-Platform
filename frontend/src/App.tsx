import { FormEvent, useEffect, useState } from "react";
import { api, setUnauthorizedHandler } from "./api";
import { AllClaimsView, WorklistView } from "./ClaimLists";
import { ImportPanel } from "./ImportPanel";

export default function App() {
  const [user, setUser] = useState<any>(null);
  const [page, setPage] = useState("worklist");
  const [selected, setSelected] = useState<any>(null);
  const [dashboard, setDashboard] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => setUnauthorizedHandler(() => { setUser(null); setPage("worklist"); setError("Your session has ended. Please sign in again."); }), []);
  useEffect(() => { api.me().then(setUser).catch(() => setUser(null)).finally(() => setLoading(false)); }, []);
  useEffect(() => { if (user) api.dashboard().then(setDashboard).catch(() => {}); }, [user]);

  async function login(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    try { setError(""); setUser(await api.login(String(data.get("username")), String(data.get("password")))); }
    catch (e: any) { setError(e.message); }
  }

  async function openClaim(id: number) {
    setSelected(await api.claim(id));
    setPage("claim");
  }

  if (loading) return <div className="loading">Loading…</div>;
  if (!user) return <main className="login-page"><section className="login-card"><div className="brand-mark">ER</div><h1>Claims Platform</h1><p>Sign in to your analyst workspace.</p>{error && <div className="alert">{error}</div>}<form onSubmit={login}><label>Username<input name="username" autoComplete="username" required /></label><label>Password<input name="password" type="password" autoComplete="current-password" required /></label><button>Sign in</button></form></section></main>;

  return <div className="shell"><aside><div className="brand"><div className="brand-mark">ER</div><strong>Claims</strong></div><nav><button className={page === "worklist" ? "active" : ""} onClick={() => setPage("worklist")}>Today’s work</button><button className={page === "all" ? "active" : ""} onClick={() => setPage("all")}>All claims</button><button className={page === "dashboard" ? "active" : ""} onClick={() => setPage("dashboard")}>Recovered</button><button className={page === "import" ? "active" : ""} onClick={() => setPage("import")}>Import data</button></nav><button className="logout" onClick={async () => { await api.logout(); setUser(null); }}>Sign out</button></aside><main><header><div><span className="eyebrow">Claims workspace</span><h1>{page === "worklist" ? "Today’s work" : page === "dashboard" ? "Recovery dashboard" : page === "import" ? "Import data" : page === "claim" ? "Claim detail" : "All claims"}</h1></div><div className="avatar">{user.display_name?.slice(0, 2).toUpperCase()}</div></header>{error && <div className="alert">{error}</div>}<section className="content">
  {page === "worklist" && <WorklistView onOpen={openClaim} />}
  {page === "all" && <AllClaimsView onOpen={openClaim} />}
  {page === "dashboard" && <div className="cards"><Card label="Matched recovered" value={`$${Number(dashboard?.matched_recovered || 0).toLocaleString()}`} /><Card label="Unmatched payments" value={`$${Number(dashboard?.unmatched_payments || 0).toLocaleString()}`} /><Card label="Payments" value={String(dashboard?.payment_count || 0)} /></div>}
  {page === "import" && <ImportPanel onDone={() => { api.dashboard().then(setDashboard); }} />}
  {page === "claim" && selected && <ClaimDetail selected={selected} onChange={async () => setSelected(await api.claim(selected.claim.id))} />}
  </section></main></div>;
}

function Card({ label, value }: { label: string; value: string }) { return <article className="card"><span>{label}</span><strong>{value}</strong></article>; }

function ClaimDetail({ selected, onChange }: { selected: any; onChange: () => void }) {
  const { claim, hospital, payer, received, balance, activities, payments } = selected;
  const [note, setNote] = useState("");
  async function submitNote(e: FormEvent) { e.preventDefault(); await api.addActivity(claim.id, { activity_date: new Date().toISOString().slice(0, 10), type: "Note", text: note }); setNote(""); onChange(); }
  async function setStatus(status: string) { await api.changeStatus(claim.id, { status, reason: status === "Denied - Final" ? prompt("Reason for final denial") : undefined }); onChange(); }
  return <div className="detail-grid"><article className="panel detail-main"><span className="eyebrow">{hospital?.hospital_name}</span><h2>{claim.account_id}/{claim.claim_number}</h2><div className="detail-stats"><Card label="Expected" value={`$${Number(claim.expected_amount).toLocaleString()}`} /><Card label="Received" value={`$${Number(received).toLocaleString()}`} /><Card label="Balance" value={`$${Number(balance).toLocaleString()}`} /></div><p><strong>Payer:</strong> {payer?.name || "Unknown payer"}</p><p><strong>Status:</strong> {claim.status}</p>{claim.data_issues?.map((issue: string) => <div className="alert" key={issue}>{issue}</div>)}<div className="status-actions"><button onClick={() => setStatus("Appealed")}>Mark appealed</button><button onClick={() => setStatus("In Review")}>Move to review</button><button className="danger" onClick={() => setStatus("Denied - Final")}>Final deny</button></div></article><aside className="panel"><h3>Activity</h3><form onSubmit={submitNote}><textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add a call, email, chat or note…" required /><button>Add entry</button></form><div className="timeline">{activities.map((item: any) => <article key={item.id}><span>{item.activity_date} · {item.author}</span><strong>{item.type}</strong><p>{item.text}</p></article>)}</div></aside></div>;
}
