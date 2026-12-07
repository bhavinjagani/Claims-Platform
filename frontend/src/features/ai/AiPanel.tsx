import type { UseMutationResult, UseQueryResult } from "@tanstack/react-query";
import { ErrorMessage } from "../../components/Status";
import { formatDateTime } from "../../lib/format";
import type { AiText } from "./types";
import "./ai.css";

type Props = {
  title: string;
  /** Shown before anything has been written: what the AI will do. */
  intro: string;
  /** What changed if the text is out of date, e.g. "The claim has changed". */
  changed: string;
  saved: UseQueryResult<AiText>;
  write: UseMutationResult<AiText, Error, void>;
};

/**
 * AI-written text for any screen. The text is written only when someone asks (models can be slow),
 * then saved and shown to everyone until the records change.
 */
export function AiPanel({ title, intro, changed, saved, write }: Props) {
  // The write hook puts its answer into the saved query, so a later refetch can mark it stale.
  const data = saved.data;
  const writing = write.isPending;
  const button = (label: string, className = "") => (
    <button type="button" className={className} disabled={writing} onClick={() => write.mutate()}>
      {writing ? "Writing… (can take a minute)" : label}
    </button>
  );

  return (
    <article className="panel ai-panel" aria-busy={writing}>
      <header>
        <h3>{title}</h3>
        <span className="ai-badge">AI</span>
      </header>

      {!data?.text ? (
        <>
          <p className="muted">{intro}</p>
          {saved.isPending ? null : button("Write it")}
        </>
      ) : (
        <>
          {data.stale && (
            <div className="ai-stale">
              {changed} since this was written.
              {button("Update it", "link")}
            </div>
          )}
          {data.warnings.length > 0 && (
            <div className="ai-warnings" role="note">
              <strong>Check before relying on this:</strong>
              <ul>{data.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
            </div>
          )}
          <p className="ai-text">{data.text}</p>
          <p className="ai-footer">
            Written by AI{data.model && ` (${data.model})`}
            {data.generated_at && ` on ${formatDateTime(data.generated_at)}`}. It can be wrong: the figures on this page are the record.
          </p>
        </>
      )}
      {write.error && <ErrorMessage error={write.error} />}
    </article>
  );
}
