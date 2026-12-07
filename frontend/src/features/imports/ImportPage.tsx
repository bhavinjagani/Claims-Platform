import { FormEvent, useState } from "react";
import { PageHeader } from "../../components/PageHeader";
import { ErrorMessage } from "../../components/Status";
import { formatDateTime, plural } from "../../lib/format";
import { FileReport, ImportMessage, useImportHistory, useUploadFiles } from "./api";
import "./imports.css";

const KIND_LABELS: Record<string, string> = { accounts: "Hospitals", claims: "Claims", payments: "Payments", activities: "Activities" };
const COUNT_LABELS: Record<string, string> = {
  created: "new",
  updated: "updated",
  unchanged: "already up to date",
  older_versions: "older versions kept as history",
  duplicates: "duplicates skipped",
  unmatched: "waiting for their claim",
  rejected: "rows not imported",
};

/** Upload the CSV files a hospital sent, and see what each import did. */
export default function ImportPage() {
  const upload = useUploadFiles();
  const history = useImportHistory();
  const [files, setFiles] = useState<File[]>([]);

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    upload.mutate(files, { onSuccess: () => { setFiles([]); form.reset(); } });
  }

  return (
    <>
      <PageHeader title="Import data" />
      <section className="content import">
        <form className="panel" onSubmit={submit}>
          <h2>Import hospital files</h2>
          <p>
            Choose the CSV files a hospital sent: hospitals, claims, payments and activities. You can pick them all at once,
            in any order. Importing the same file twice is safe.
          </p>
          <input type="file" accept=".csv,text/csv" multiple required onChange={(e) => setFiles(Array.from(e.target.files ?? []))} />
          <button disabled={upload.isPending || files.length === 0}>
            {upload.isPending ? "Importing…" : files.length ? `Import ${plural(files.length, "file")}` : "Import files"}
          </button>
          {upload.error && <ErrorMessage error={upload.error} />}
        </form>

        {upload.data?.files.map((report) => <ReportCard key={report.filename} report={report} />)}

        {history.data && history.data.length > 0 && (
          <div className="panel">
            <h3>Recent imports</h3>
            <table>
              <thead><tr><th>When</th><th>File</th><th>Type</th><th>Rows</th><th>By</th></tr></thead>
              <tbody>
                {history.data.map((b) => (
                  <tr key={b.id}>
                    <td>{formatDateTime(b.imported_at)}</td>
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
      </section>
    </>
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

function MessageList({ title, tone, messages, total }: { title: string; tone: "error" | "warning"; messages: ImportMessage[]; total: number }) {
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
