import { useCallback, useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { api, errorText, type MockExamDetail } from "../api";
import { ErrorText, UploadZone, usePolling, Working } from "../components/bits";
import { Markdown } from "../components/Markdown";

/** Overview of one mock exam: print, upload the written solution, read the correction. */
export function MockExamPage() {
  const { id } = useParams();
  const examId = Number(id);
  const [exam, setExam] = useState<MockExamDetail | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => setExam(await api.mockExam(examId)), [examId]);

  useEffect(() => {
    load().catch(() => setError("Die Probeklausur konnte nicht geladen werden."));
  }, [load]);

  usePolling(exam?.status === "queued" || exam?.status === "submitted", () => {
    load().catch(() => undefined);
  });

  if (!exam) return error ? <div className="notice notice--error">{error}</div> : <div className="notice">Lädt</div>;

  async function submit(files: File[]) {
    setUploading(true);
    setError("");
    try {
      await api.submitMockExam(examId, files);
      await load();
    } catch (cause) {
      setError(errorText(cause, "Das Hochladen hat nicht geklappt."));
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="page">
      <div className="page__content page__content--single">
        <div className="crumbs">
          <Link className="crumbs__back" to={`/subjects/${exam.subject_slug}?tab=practice`}>
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden>
              <path d="M10 3L5 8l5 5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            {exam.subject_name} · Üben
          </Link>
        </div>
        <h1 className="settings-title">Probeklausur {exam.number}</h1>
        <p className="subject-head__meta">{exam.duration_minutes} Minuten</p>

        {exam.status === "queued" && <Working>Die Probeklausur wird erstellt. Das dauert ein bis zwei Minuten.</Working>}
        {exam.status === "failed" && <ErrorText>Die Probeklausur konnte nicht erstellt werden. {exam.error}</ErrorText>}

        {exam.status !== "queued" && exam.status !== "failed" && (
          <>
            <section className="section">
              <h2 className="section__title">1. Drucken und schreiben</h2>
              <p className="hint">
                Die Druckansicht öffnen und drucken oder im Druckdialog als PDF sichern. Ohne Hilfsmittel in{" "}
                {exam.duration_minutes} Minuten schreiben.
              </p>
              <div className="actions">
                <Link className="button button--primary" to={`/mock-exams/${exam.id}/print`} target="_blank">
                  Druckansicht öffnen
                </Link>
              </div>
            </section>

            <section className="section">
              <h2 className="section__title">2. Lösung zur Korrektur hochladen</h2>
              {exam.submission_files > 0 && (
                <p className="hint">
                  {exam.submission_files === 1 ? "Eine Seite" : `${exam.submission_files} Seiten`} hochgeladen. Neu
                  hochladen ersetzt sie.
                </p>
              )}
              <UploadZone
                onFiles={submit}
                busy={uploading}
                compact
                hint="Alle Seiten deiner Lösung in einem Schritt fotografieren oder auswählen"
              />
              <ErrorText>{error}</ErrorText>
              {exam.status === "submitted" && !exam.error && (
                <Working>Deine Lösung wird gelesen und korrigiert. Das dauert ein paar Minuten.</Working>
              )}
              {exam.status === "submitted" && exam.error && (
                <ErrorText>Die Korrektur hat nicht geklappt. {exam.error}</ErrorText>
              )}
            </section>

            {exam.correction && (
              <section className="section">
                <h2 className="section__title">3. Korrektur</h2>
                <Markdown className="markdown markdown--reading">{exam.correction}</Markdown>
              </section>
            )}

            {exam.solution && (
              <section className="section">
                <h2 className="section__title">Musterlösung</h2>
                <Link className="link" to={`/mock-exams/${exam.id}/print?solution=1`} target="_blank">
                  als Druckansicht
                </Link>
                <Markdown className="markdown markdown--reading">{exam.solution}</Markdown>
              </section>
            )}
          </>
        )}
      </div>
    </div>
  );
}

/** Print view: plain page without app chrome, formulas rendered, browser prints or saves as PDF. */
export function MockExamPrintPage() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const solution = params.get("solution") === "1";
  const [exam, setExam] = useState<MockExamDetail | null>(null);

  useEffect(() => {
    api
      .mockExam(Number(id))
      .then(setExam)
      .catch(() => undefined);
  }, [id]);

  if (!exam) return <div className="notice">Lädt</div>;
  const body = solution ? exam.solution : exam.tasks;

  return (
    <div className="print">
      <div className="print__toolbar">
        <button type="button" className="button button--primary" onClick={() => window.print()}>
          Drucken oder als PDF sichern
        </button>
      </div>
      <header className="print__head">
        <div>
          <p className="print__subject">{exam.subject_name}</p>
          <h1 className="print__title">
            Probeklausur {exam.number}
            {solution ? " · Musterlösung" : ""}
          </h1>
        </div>
        <div className="print__meta">
          <p>Zeit: {exam.duration_minutes} Minuten</p>
          {!solution && <p>Name: ______________________</p>}
          {!solution && <p>Datum: ____________</p>}
        </div>
      </header>
      {body ? <Markdown className="markdown markdown--print">{body}</Markdown> : <p>Noch nicht verfügbar.</p>}
    </div>
  );
}
