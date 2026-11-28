import { useState, type FormEvent } from "react";
import { useParams } from "react-router-dom";

import { api } from "../api";
import type { AppData } from "../App";
import { Panel } from "../components/Panel";
import { courseTypeLabel, daysUntil, formatShortDate, nextExam } from "../dates";

type Tab = "prepare" | "material" | "practice";

function AddExam({ slug, onAdded }: { slug: string; onAdded: () => Promise<void> }) {
  const [title, setTitle] = useState("");
  const [examDate, setExamDate] = useState("");
  const [error, setError] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(false);
    try {
      await api.addExam(slug, { title, exam_date: examDate });
      await onAdded();
      setTitle("");
      setExamDate("");
    } catch {
      setError(true);
    }
  }

  return (
    <form className="inline-form" onSubmit={submit}>
      <label className="field">
        <span className="field__label">Klausur</span>
        <input
          className="input"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="zum Beispiel Klausur Nr. 2"
          required
          maxLength={120}
        />
      </label>
      <label className="field">
        <span className="field__label">Datum</span>
        <input
          className="input"
          type="date"
          value={examDate}
          onChange={(event) => setExamDate(event.target.value)}
          required
        />
      </label>
      <button type="submit" className="button button--primary">
        Eintragen
      </button>
      {error && <p className="form-error">Der Termin konnte nicht gespeichert werden.</p>}
    </form>
  );
}

export function SubjectPage({ data }: { data: AppData }) {
  const { slug } = useParams();
  const [tab, setTab] = useState<Tab>("prepare");
  const subject = data.subjects.find((candidate) => candidate.slug === slug);

  if (!subject) return <div className="notice">Dieses Fach gibt es nicht.</div>;

  const exam = nextExam(subject);
  const tabs: { id: Tab; label: string }[] = [
    { id: "prepare", label: "Vorbereitung" },
    { id: "material", label: `Material · ${subject.material_count}` },
    { id: "practice", label: "Üben" },
  ];

  return (
    <div className="page">
      <div className="page__content">
        <header className="subject-head">
          <div>
            <h1 className="marker-title marker-title--page" data-color={subject.color}>
              <span>{subject.name}</span>
            </h1>
            <p className="subject-head__meta">
              {[courseTypeLabel(subject.course_type), subject.grade_level]
                .filter(Boolean)
                .join(" · ")}
            </p>
          </div>
          {exam && (
            <div className="countdown">
              <div className="countdown__text">
                <strong>{exam.title}</strong>
                <span>{formatShortDate(exam.exam_date)} · Tage bis dahin</span>
              </div>
              <span className="countdown__number">{daysUntil(exam.exam_date)}</span>
            </div>
          )}
        </header>

        <div className="tabs" role="tablist">
          {tabs.map((entry) => (
            <button
              key={entry.id}
              type="button"
              role="tab"
              aria-selected={tab === entry.id}
              className={`tabs__tab${tab === entry.id ? " tabs__tab--on" : ""}`}
              onClick={() => setTab(entry.id)}
            >
              {entry.label}
            </button>
          ))}
        </div>

        {tab === "prepare" && (
          <section className="section">
            <h2 className="section__title">Themen der Klausur</h2>
            <p className="placeholder">
              Noch nicht gebaut. Die Themen entstehen aus hochgeladenem Material und den Vorgaben.
            </p>
            <h2 className="section__title">Klausurtermin</h2>
            <AddExam slug={subject.slug} onAdded={data.reloadSubjects} />
          </section>
        )}
        {tab === "material" && (
          <section className="section">
            <h2 className="section__title">Material</h2>
            <p className="placeholder">
              Noch nicht gebaut. Hier kommen Upload, Foto-Aufnahme und die Liste der Dateien hin.
            </p>
          </section>
        )}
        {tab === "practice" && (
          <section className="section">
            <h2 className="section__title">Üben</h2>
            <p className="placeholder">
              Noch nicht gebaut. Hier kommen Abfragen, Karteikarten und die Probeklausur hin.
            </p>
          </section>
        )}
      </div>

      <Panel title="Lernassistent" summary="noch ohne Funktion">
        <p className="placeholder">
          Noch nicht gebaut. Auf breiten Bildschirmen steht diese Spalte rechts, auf dem Tablet
          fährt sie als Blatt von unten hoch.
        </p>
      </Panel>
    </div>
  );
}
