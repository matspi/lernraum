import { useState, type ReactNode } from "react";

/**
 * Secondary column of a page.
 * Wide layout: fixed column on the right. Narrow layout: sheet at the bottom edge,
 * collapsed to its header until tapped. Pass open/onOpenChange to control the sheet.
 */
export function Panel({
  title,
  summary,
  children,
  open,
  onOpenChange,
}: {
  title: string;
  summary?: string;
  children: ReactNode;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}) {
  const [ownOpen, setOwnOpen] = useState(false);
  const isOpen = open ?? ownOpen;
  const setOpen = onOpenChange ?? setOwnOpen;
  return (
    <aside className={`panel${isOpen ? " panel--open" : ""}`}>
      <button type="button" className="panel__header" aria-expanded={isOpen} onClick={() => setOpen(!isOpen)}>
        <span className="panel__grip" aria-hidden />
        <span className="panel__title">{title}</span>
        {summary && <span className="panel__summary">{summary}</span>}
      </button>
      <div className="panel__body">{children}</div>
    </aside>
  );
}
