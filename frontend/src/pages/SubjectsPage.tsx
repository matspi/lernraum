import { useMemo, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { api, ApiError, type CourseType, type MarkerColor } from "../api";
import type { AppData } from "../App";
import {
  courseTypeLabel,
  daysUntil,
  formatLongDate,
  formatShortDate,
  nextExam,
  sortByNextExam,
} from "../dates";

const COLORS: MarkerColor[] = ["yellow", "pink", "green", "blue", "orange"];

function daysText(days: number): string {
  if (days === 0) return "heute";
  if (days === 1) return "morgen";
  return `in ${days} Tagen`;
}

function filesText(count: number): string {
  return count === 1 ? "1 Datei" : `${count} Dateien`;
}

function AddSubject({ onCreated }: { onCreated: () => Promise<void> }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [courseType, setCourseType] = useState<CourseType>("basic");
  const [color, setColor] = useState<MarkerColor>("yellow");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await api.createSubject({ name, color, course_type: courseType });
      await onCreated();
      setName("");
      setOpen(false);
    } catch (cause) {
      setError(
        cause instanceof ApiError && cause.status === 409
          ? "Dieses Fach gibt es schon."
          : "Das Fach konnte nicht angelegt werden.",
      );
    } finally {
      setSaving(false);
    }
  }

  if (!open) {
    return (
      <button type="button" className="row row--action" onClick={() => setOpen(true)}>
        <span className="stripe stripe--plus" aria-hidden>
          +
        </span>
        Fach hinzufügen
      </button>
    );
  }

  return (
    <form className="add-subject" onSubmit={submit}>
      <label className="field">
        <span className="field__label">Name</span>
        <input
          className="input"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="zum Beispiel Mathematik"
          autoFocus
          required
          maxLength={80}
        />
      </label>
      <div className="field">
        <span className="field__label">Kursart</span>
        <div className="segmented" role="radiogroup" aria-label="Kursart">
          {(["basic", "advanced"] as const).map((value) => (
            <button
              key={value}
              type="button"
              role="radio"
              aria-checked={courseType === value}
              className={`segmented__option${courseType === value ? " segmented__option--on" : ""}`}
              onClick={() => setCourseType(value)}
            >
              {courseTypeLabel(value)}
            </button>
          ))}
        </div>
      </div>
      <div className="field">
        <span className="field__label">Farbe</span>
        <div className="swatches" role="radiogroup" aria-label="Farbe">
          {COLORS.map((value) => (
            <button
              key={value}
              type="button"
              role="radio"
              aria-checked={color === value}
              aria-label={value}
              data-color={value}
              className={`swatch${color === value ? " swatch--on" : ""}`}
              onClick={() => setColor(value)}
            />
          ))}
        </div>
      </div>
      {error && <p className="form-error">{error}</p>}
      <div className="actions">
        <button type="submit" className="button button--primary" disabled={saving}>
          Anlegen
        </button>
        <button type="button" className="button" onClick={() => setOpen(false)}>
          Abbrechen
        </button>
      </div>
    </form>
  );
}

export function SubjectsPage({ data }: { data: AppData }) {
  const subjects = useMemo(() => sortByNextExam(data.subjects), [data.subjects]);
  const first = subjects[0];
  const firstExam = first ? nextExam(first) : null;

  return (
    <div className="overview">
      <section className="overview__next">
        <p className="label">Als Nächstes</p>
        {first && firstExam ? (
          <>
            <h1 className="headline">
              <span className="marker-title" data-color={first.color}>
                <span>{first.name}</span>
              </span>
              <br />
              {daysText(daysUntil(firstExam.exam_date))}
            </h1>
            <p className="lead">
              {firstExam.title} am {formatLongDate(firstExam.exam_date)}
              <br />
              {filesText(first.material_count)} hochgeladen
              {first.topic_count > 0 &&
                `, ${first.topics_not_solid} von ${first.topic_count} Themen sitzen noch nicht`}
              .
            </p>
            <div className="actions">
              <Link className="button button--primary" to={`/subjects/${first.slug}`}>
                Weiterlernen
              </Link>
            </div>
          </>
        ) : (
          <>
            <h1 className="headline headline--small">Noch kein Termin</h1>
            <p className="lead">
              Sobald ein Fach einen Klausurtermin hat, steht hier, was als Nächstes ansteht.
            </p>
          </>
        )}
      </section>

      <section className="overview__list" aria-label="Fächer">
        <div className="row row--head">
          <span className="stripe" />
          <span className="row__name label">Fächer</span>
          <span className="row__material label">Material</span>
          <span className="row__date label">Klausur</span>
          <span className="row__days label">Tage</span>
        </div>
        {subjects.map((subject) => {
          const exam = nextExam(subject);
          return (
            <Link key={subject.slug} to={`/subjects/${subject.slug}`} className="row">
              <span className="stripe stripe--tall" data-color={subject.color} />
              <span className="row__name">
                <span className="row__title">{subject.name}</span>
                <span className="row__meta">{courseTypeLabel(subject.course_type)}</span>
              </span>
              <span className="row__material">{filesText(subject.material_count)}</span>
              <span className="row__date">
                {exam ? formatShortDate(exam.exam_date) : "kein Termin"}
              </span>
              <span className="row__days">{exam ? daysUntil(exam.exam_date) : ""}</span>
            </Link>
          );
        })}
        <AddSubject onCreated={data.reloadSubjects} />
      </section>
    </div>
  );
}
