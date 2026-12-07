/** Loading and error states, so every screen shows them the same way. */

export function Loading({ full = false }: { full?: boolean }) {
  return <div className={`loading ${full ? "full" : ""}`} role="status">Loading…</div>;
}

export function ErrorMessage({ error }: { error: unknown }) {
  const message = error instanceof Error ? error.message : "Something went wrong.";
  return <div className="alert" role="alert">{message}</div>;
}
