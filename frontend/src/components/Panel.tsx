import { useState, type ReactNode } from "react";

/**
 * Secondary column of a page.
 * Wide layout: fixed column on the right. Narrow layout: sheet at the bottom edge,
 * collapsed to its header until tapped.
 */
export function Panel({
  title,
  summary,
  children,
}: {
  title: string;
  summary?: string;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <aside className={`panel${open ? " panel--open" : ""}`}>
      <button
        type="button"
        className="panel__header"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        <span className="panel__grip" aria-hidden />
        <span className="panel__title">{title}</span>
        {summary && <span className="panel__summary">{summary}</span>}
      </button>
      <div className="panel__body">{children}</div>
    </aside>
  );
}
