import { useEffect, useRef, useState, type ReactNode } from "react";

import type { QuizResult, TopicStatus } from "../api";

const STATUS: Record<TopicStatus, { label: string; tone: string }> = {
  open: { label: "offen", tone: "pink" },
  new: { label: "neu", tone: "none" },
  solid: { label: "sitzt", tone: "green" },
  unsure: { label: "unsicher", tone: "yellow" },
  weak: { label: "sitzt nicht", tone: "pink" },
};

export function StatusTag({ status }: { status: TopicStatus }) {
  const { label, tone } = STATUS[status];
  return (
    <span className="tag" data-tone={tone}>
      {label}
    </span>
  );
}

export function Tag({ tone, children }: { tone: "green" | "yellow" | "pink" | "none"; children: ReactNode }) {
  return (
    <span className="tag" data-tone={tone}>
      {children}
    </span>
  );
}

const RESULT_TONE: Record<QuizResult, string> = { correct: "green", partial: "yellow", wrong: "pink" };

/** Segmented progress bar, one segment per question, colored by result. */
export function Progress({ results, current }: { results: (QuizResult | null)[]; current?: number }) {
  return (
    <div className="progress" aria-hidden>
      {results.map((result, index) => (
        <span
          key={index}
          className={`progress__step${index === current ? " progress__step--current" : ""}`}
          data-tone={result ? RESULT_TONE[result] : "none"}
        />
      ))}
    </div>
  );
}

/** Calls load() while active() is true, every intervalMs. */
export function usePolling(active: boolean, load: () => void, intervalMs = 2500) {
  const loadRef = useRef(load);
  loadRef.current = load;
  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => loadRef.current(), intervalMs);
    return () => window.clearInterval(timer);
  }, [active, intervalMs]);
}

export function Working({ children }: { children: ReactNode }) {
  return (
    <p className="working" role="status">
      <span className="working__dot" aria-hidden />
      {children}
    </p>
  );
}

export function ErrorText({ children }: { children: ReactNode }) {
  if (!children) return null;
  return (
    <p className="form-error" role="alert">
      {children}
    </p>
  );
}

/** Upload: drag and drop or file picker, plus a camera button for photos of notes. */
export function UploadZone({
  onFiles,
  busy,
  accept = "image/*,application/pdf",
  hint = "Arbeitsblätter, Hefteinträge als Foto, PDFs, alte Klausuren",
  compact = false,
}: {
  onFiles: (files: File[]) => void;
  busy?: boolean;
  accept?: string;
  hint?: string;
  compact?: boolean;
}) {
  const fileInput = useRef<HTMLInputElement>(null);
  const cameraInput = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  function pick(list: FileList | null) {
    if (list && list.length > 0) onFiles(Array.from(list));
  }

  return (
    <div
      className={`upload${dragging ? " upload--drag" : ""}${compact ? " upload--compact" : ""}`}
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        pick(event.dataTransfer.files);
      }}
    >
      <svg className="upload__icon" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden>
        <path
          d="M12 16V4m0 0L7 9m5-5l5 5M4 17v2a1 1 0 001 1h14a1 1 0 001-1v-2"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <div className="upload__text">
        <strong>{busy ? "Wird hochgeladen" : "Dateien hierher ziehen oder auswählen"}</strong>
        <span>{hint}</span>
      </div>
      <div className="upload__actions">
        <button
          type="button"
          className="button button--primary"
          disabled={busy}
          onClick={() => cameraInput.current?.click()}
        >
          Foto aufnehmen
        </button>
        <button type="button" className="button" disabled={busy} onClick={() => fileInput.current?.click()}>
          Datei wählen
        </button>
      </div>
      <input
        ref={fileInput}
        type="file"
        accept={accept}
        multiple
        hidden
        onChange={(event) => {
          pick(event.target.files);
          event.target.value = "";
        }}
      />
      <input
        ref={cameraInput}
        type="file"
        accept="image/*"
        capture="environment"
        multiple
        hidden
        onChange={(event) => {
          pick(event.target.files);
          event.target.value = "";
        }}
      />
    </div>
  );
}

export function wordCount(text: string): number {
  return text.trim() ? text.trim().split(/\s+/).length : 0;
}

export function countText(count: number, one: string, many: string): string {
  return count === 1 ? `1 ${one}` : `${count} ${many}`;
}
