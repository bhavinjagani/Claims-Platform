import { FormEvent, useEffect, useState } from "react";
import { api } from "./api";

type Message = { row: number | null; message: string };
type FileReport = {
  filename: string;
  kind: string | null;
  counts: Record<string, number>;
  errors: Message[];
  warnings: Message[];
  error_count: number;
  warning_count: number;
  failed: boolean;
};
type Batch = { id: number; kind: string; filename: string; imported_at: string; imported_by: string; row_count: number };

const KIND_LABELS: Record<string, string> = { accounts: "Hospitals", claims: "Claims", payments: "Payments", activities: "Activities" };
const COUNT_LABELS: Record<string, string> = {
  created: "new",
  updated: "updated",
  unchanged: "already up to date",
  older_versions: "older versions kept as history",
  duplicates: "duplicates skipped",
  unmatched: "waiting for their claim",
  rejected: "rows not imported"
};

export function ImportPanel({ onDone }: { onDone: () => void }) {
  const [files, setFiles] = useState<File[]>([]);
  const [reports, setReports] = useState<FileReport[] | null>(null);
  const [history, setHistory] = useState<Batch[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const loadHistory = () => api.importHistory().then(setHistory).catch(() => {});
  useEffect(() => { loadHistory(); }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await api.importFiles(files);
      setReports(result.files);
      setFiles([]);
      (e.target as HTMLFormElement).reset();
      onDone();
      loadHistory();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="import">
      <form className="panel" onSubmit={submit}>
        <h2>Import hospital files</h2>
        <p>
          Choose the CSV files a hospital sent: hospitals, claims, payments and activities. You can pick them all at once,
          in any order. Importing the same file twice is safe.
        </p>
        <input type="file" accept=".csv,text/csv" multiple required onChange={(e) => setFiles(Array.from(e.target.files ?? []))} />
        <button disabled={busy || files.length === 0}>{busy ? "Importing…" : `Import ${files.length || ""} file${files.length === 1 ? "" : "s"}`}</button>
        {error && <div className="alert">{error}</div>}
      </form>

      {reports?.map((report) => <ReportCard key={report.filename} report={report} />)}

      {history.length > 0 && (
        <div className="panel">
          <h3>Recent imports</h3>
          <table>
            <thead><tr><th>When</th><th>File</th><th>Type</th><th>Rows</th><th>By</th></tr></thead>
            <tbody>
              {history.map((b) => (
                <tr key={b.id}>
                  <td>{new Date(b.imported_at + "Z").toLocaleString()}</td>
                  <td>{b.filename}</td>
                  <td>{KIND_LABELS[b.kind] ?? b.kind}</td>
                  <td>{b.row_count}</td>
                  <td>{b.imported_by}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function ReportCard({ report }: { report: FileReport }) {
  const counts = Object.entries(report.counts).filter(([, n]) => n > 0);
  return (
    <article className={`panel report ${report.failed ? "report-failed" : ""}`}>
      <h3>
        {report.filename}
        {report.kind && <span className="status">{KIND_LABELS[report.kind]}</span>}
      </h3>
      {report.failed ? (
        <p>This file was not imported.</p>
      ) : (
        <p>{counts.length ? counts.map(([k, n]) => `${n} ${COUNT_LABELS[k] ?? k}`).join(" · ") : "Nothing new in this file."}</p>
      )}
      <MessageList title="Not imported" tone="error" messages={report.errors} total={report.error_count} />
      <MessageList title="Imported, worth a look" tone="warning" messages={report.warnings} total={report.warning_count} />
    </article>
  );
}

function MessageList({ title, tone, messages, total }: { title: string; tone: string; messages: Message[]; total: number }) {
  if (total === 0) return null;
  return (
    <details open={tone === "error"} className={`messages ${tone}`}>
      <summary>{title} ({total})</summary>
      <ul>
        {messages.map((m, i) => <li key={i}>{m.row ? <strong>Row {m.row}: </strong> : null}{m.message}</li>)}
      </ul>
      {total > messages.length && <p>…and {total - messages.length} more.</p>}
    </details>
  );
}
