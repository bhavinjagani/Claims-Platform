import { ReactNode } from "react";

/** The white bar at the top of every page. Each page renders its own, so titles live with their page. */
export function PageHeader({ title, eyebrow = "Claims workspace", children }: { title: string; eyebrow?: ReactNode; children?: ReactNode }) {
  return (
    <header className="page-header">
      <div>
        <span className="eyebrow">{eyebrow}</span>
        <h1>{title}</h1>
      </div>
      {children}
    </header>
  );
}
