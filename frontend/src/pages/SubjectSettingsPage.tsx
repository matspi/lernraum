import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";

import { api, errorText, type CourseType, type MarkerColor, type Spec, type Topic } from "../api";
import type { AppData } from "../App";
import { ErrorText, usePolling, Working } from "../components/bits";
import { Panel } from "../components/Panel";
import { courseTypeLabel, daysUntil, formatShortDate } from "../dates";

const COLORS: MarkerColor[] = ["yellow", "pink", "green", "blue", "orange"];

export function SubjectSettingsPage({ data }: { data: AppData }) {
  const { slug = "" } = useParams();
  const subject = data.subjects.find((candidate) => candidate.slug === slug);
  const [specs, setSpecs] = useState<Spec[]>([]);
  const [topics, setTopics] = useState<Topic[]>([]);
  const [error, setError] = useState("");
  const [deriving, setDeriving] = useState(false);
  const { reloadSubjects } = data;

  const load = useCallback(async () => {
    const [specList, topicList] = await Promise.all([api.specs(slug), api.topics(slug)]);
    setSpecs(specList);
    setTopics(topicList);
  }, [slug]);

  useEffect(() => {
    load().catch(() => setError("Die Einstellungen konnten nicht geladen werden."));
  }, [load]);

  usePolling(specs.some((s) => s.status === "queued") || deriving, () => {
    load()
      .then(reloadSubjects)
      .catch(() => undefined);
  }, 4000);

  useEffect(() => {
    if (!deriving) return;
    const timer = window.setTimeout(() => setDeriving(false), 120_000);
    return () => window.clearTimeout(timer);
  }, [deriving]);

  if (!subject) return <div className="notice">Dieses Fach gibt es nicht.</div>;

  async function update(changes: Parameters<typeof api.updateSubject>[1]) {
    setError("");
    try {
      await api.updateSubject(slug, changes);
      await reloadSubjects();
    } catch (cause) {
      setError(errorText(cause, "Die Änderung konnte nicht gespeichert werden."));
    }
  }

  const inSpecs = topics.filter((t) => t.in_specs);
  const covered = inSpecs.filter((t) => t.material_count > 0);
  const gaps = inSpecs.filter((t) => t.material_count === 0);
  const nextExamIds = new Set(
    subject.exams.find((e) => daysUntil(e.exam_date) >= 0)?.topic_ids ?? [],
  );

  return (
    <div className="page">
      <div className="page__content page__content--wide">
        <div className="crumbs">
          <Link className="crumbs__back" to={`/subjects/${subject.slug}`}>
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden>
              <path d="M10 3L5 8l5 5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            {subject.name}
          </Link>
        </div>
        <h1 className="settings-title">Fach einrichten</h1>
        <ErrorText>{error}</ErrorText>

        <section className="section">
          <div className="form-row">
            <span className="form-row__label">Name und Farbe</span>
            <NameField name={subject.name} onSave={(name) => update({ name })} />
            <div className="swatches" role="radiogroup" aria-label="Farbe">
              {COLORS.map((value) => (
                <button
                  key={value}
                  type="button"
                  role="radio"
                  aria-checked={subject.color === value}
                  aria-label={value}
                  data-color={value}
                  className={`swatch${subject.color === value ? " swatch--on" : ""}`}
                  onClick={() => update({ color: value })}
                />
              ))}
            </div>
          </div>
          <div className="form-row">
            <span className="form-row__label">Kursart und Stufe</span>
            <div className="segmented" role="radiogroup" aria-label="Kursart">
              {(["basic", "advanced"] as CourseType[]).map((value) => (
                <button
                  key={value}
                  type="button"
                  role="radio"
                  aria-checked={subject.course_type === value}
                  className={`segmented__option${subject.course_type === value ? " segmented__option--on" : ""}`}
                  onClick={() => update({ course_type: value })}
                >
                  {courseTypeLabel(value)}
                </button>
              ))}
            </div>
            <GradeField value={subject.grade_level} onSave={(grade_level) => update({ grade_level })} />
          </div>
        </section>

        <section className="section">
          <h2 className="section__title">Vorgaben</h2>
          <p className="hint">
            Maßstab für Themen, Erklärungen und Fragen: Bildungsplan, Abiturerlass. Wird verwendet, aber nirgends zum
            Lesen angezeigt.
          </p>
          <div className="list">
            {specs.map((spec) => (
              <div key={spec.id} className="list-row">
                <span className="filetype">PDF</span>
                <span className="list-row__main">
                  <span className="list-row__title">{spec.title}</span>
                  <span className="list-row__meta">
                    {spec.source_url ? "abgerufen" : "hochgeladen"}
                    {spec.page_count ? ` · ${spec.page_count} Seiten` : ""}
                    {spec.status === "failed" ? ` · ${spec.error}` : ""}
                  </span>
                </span>
                <span className="list-row__end">
                  <span className={`row-status${spec.status === "failed" ? " row-status--error" : spec.status === "queued" ? " row-status--busy" : ""}`}>
                    {spec.status === "queued" ? "wird gelesen" : spec.status === "failed" ? "Fehler" : "eingelesen"}
                  </span>
                  <button
                    type="button"
                    className="text-button text-button--muted"
                    onClick={async () => {
                      if (!window.confirm(`${spec.title} entfernen?`)) return;
                      await api.deleteSpec(spec.id);
                      await load();
                    }}
                  >
                    entfernen
                  </button>
                </span>
              </div>
            ))}
          </div>
          <AddSpec slug={slug} isAdmin={!!data.me?.is_admin} onAdded={load} />
          {specs.some((s) => s.status === "ready") && (
            <div className="actions">
              <button
                type="button"
                className="text-button"
                disabled={deriving}
                onClick={async () => {
                  setDeriving(true);
                  await api.deriveTopics(slug);
                }}
              >
                Themen aus den Vorgaben neu ableiten
              </button>
              {deriving && <Working>Themen werden abgeleitet</Working>}
            </div>
          )}
        </section>

        <section className="section">
          <h2 className="section__title">Klausuren</h2>
          <div className="list">
            {subject.exams.map((exam) => {
              const days = daysUntil(exam.exam_date);
              return (
                <ExamRow
                  key={exam.id}
                  title={exam.title}
                  date={formatShortDate(exam.exam_date)}
                  days={days}
                  topics={topics}
                  selected={exam.topic_ids}
                  onTopics={async (ids) => {
                    await api.setExamTopics(exam.id, ids);
                    await reloadSubjects();
                  }}
                  onDelete={async () => {
                    if (!window.confirm(`${exam.title} löschen?`)) return;
                    await api.deleteExam(exam.id);
                    await reloadSubjects();
                  }}
                />
              );
            })}
          </div>
          <AddExam slug={slug} onAdded={reloadSubjects} />
        </section>

        <section className="section">
          <h2 className="section__title">Themen</h2>
          <TopicManager slug={slug} topics={topics} onChanged={load} />
        </section>
      </div>

      <Panel title="Abgleich mit deinem Material" summary={`${covered.length} von ${inSpecs.length} belegt`}>
        {inSpecs.length === 0 ? (
          <p className="placeholder">
            Sobald Vorgaben eingelesen sind, steht hier, welche Themen daraus schon mit Material belegt sind.
          </p>
        ) : (
          <div className="stack">
            <div className="big-number">
              <span className="big-number__value">{covered.length}</span>
              <span className="big-number__text">
                von {inSpecs.length} Themen der Vorgaben
                <br />
                sind mit Material belegt
              </span>
            </div>
            {gaps.length > 0 && (
              <div className="field">
                <p className="label">In den Vorgaben, ohne Material</p>
                <div className="list">
                  {gaps.map((topic) => (
                    <div key={topic.id} className="list-row list-row--static">
                      <span className="list-row__main">{topic.title}</span>
                      {nextExamIds.has(topic.id) ? (
                        <span className="tag" data-tone="pink">
                          nächste Klausur
                        </span>
                      ) : (
                        <span className="hint">später</span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Panel>
    </div>
  );
}

function NameField({ name, onSave }: { name: string; onSave: (name: string) => void }) {
  const [value, setValue] = useState(name);
  useEffect(() => setValue(name), [name]);
  return (
    <input
      className="input form-row__grow"
      value={value}
      maxLength={80}
      aria-label="Name"
      onChange={(event) => setValue(event.target.value)}
      onBlur={() => value.trim() && value !== name && onSave(value.trim())}
    />
  );
}

function GradeField({ value, onSave }: { value: string; onSave: (value: string) => void }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  return (
    <input
      className="input form-row__grow"
      value={text}
      maxLength={80}
      placeholder="zum Beispiel Klasse 11 · Kursstufe J1"
      aria-label="Klassenstufe"
      onChange={(event) => setText(event.target.value)}
      onBlur={() => text !== value && onSave(text.trim())}
    />
  );
}

function AddSpec({ slug, isAdmin, onAdded }: { slug: string; isAdmin: boolean; onAdded: () => Promise<void> }) {
  const [mode, setMode] = useState<"file" | "link" | null>(null);
  const [title, setTitle] = useState("Bildungsplan");
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await action();
      await onAdded();
      setMode(null);
      setUrl("");
    } catch (cause) {
      setError(errorText(cause, "Die Vorgabe konnte nicht hinzugefügt werden."));
    } finally {
      setBusy(false);
    }
  }

  if (mode === null) {
    return (
      <div className="actions">
        <button type="button" className="button" onClick={() => setMode("file")}>
          PDF hochladen
        </button>
        {isAdmin && (
          <button type="button" className="button" onClick={() => setMode("link")}>
            Link einfügen
          </button>
        )}
      </div>
    );
  }

  return (
    <form
      className="inline-form"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (mode === "link") run(() => api.linkSpec(slug, title, url));
        else fileInput.current?.click();
      }}
    >
      <label className="field">
        <span className="field__label">Bezeichnung</span>
        <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={160} />
      </label>
      {mode === "link" && (
        <label className="field form-row__grow">
          <span className="field__label">Link zum PDF</span>
          <input className="input" type="url" value={url} onChange={(e) => setUrl(e.target.value)} required placeholder="https://" />
        </label>
      )}
      <button type="submit" className="button button--primary" disabled={busy}>
        {mode === "link" ? "Abrufen" : "Datei wählen"}
      </button>
      <button type="button" className="button" onClick={() => setMode(null)}>
        Abbrechen
      </button>
      <input
        ref={fileInput}
        type="file"
        accept="application/pdf"
        hidden
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file) run(() => api.uploadSpec(slug, title, file));
        }}
      />
      {busy && <Working>Wird übertragen</Working>}
      <ErrorText>{error}</ErrorText>
    </form>
  );
}

function ExamRow({
  title,
  date,
  days,
  topics,
  selected,
  onTopics,
  onDelete,
}: {
  title: string;
  date: string;
  days: number;
  topics: Topic[];
  selected: number[];
  onTopics: (ids: number[]) => Promise<void>;
  onDelete: () => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const chosen = new Set(selected);
  return (
    <div className="exam-row">
      <div className={`list-row${days < 0 ? " list-row--past" : ""}`}>
        <span className="list-row__main">
          <span className="list-row__title">{title}</span>
          <span className="list-row__meta">
            {date} · {selected.length ? `${selected.length} Themen` : "alle Themen"}
          </span>
        </span>
        <span className="list-row__end">
          <span className="row-status">{days < 0 ? "geschrieben" : days === 0 ? "heute" : `in ${days} Tagen`}</span>
          <button type="button" className="text-button" onClick={() => setOpen(!open)}>
            Themen
          </button>
          <button type="button" className="text-button text-button--muted" onClick={onDelete}>
            löschen
          </button>
        </span>
      </div>
      {open && (
        <div className="chips exam-row__topics">
          {topics.length === 0 && <span className="hint">Noch keine Themen angelegt.</span>}
          {topics.map((topic) => (
            <button
              key={topic.id}
              type="button"
              className={`chip${chosen.has(topic.id) ? " chip--on" : ""}`}
              aria-pressed={chosen.has(topic.id)}
              onClick={() => {
                const next = new Set(chosen);
                if (next.has(topic.id)) next.delete(topic.id);
                else next.add(topic.id);
                onTopics([...next]);
              }}
            >
              {topic.title}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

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
        <input className="input" type="date" value={examDate} onChange={(event) => setExamDate(event.target.value)} required />
      </label>
      <button type="submit" className="button button--primary">
        Klausur eintragen
      </button>
      {error && <p className="form-error">Der Termin konnte nicht gespeichert werden.</p>}
    </form>
  );
}

function TopicManager({ slug, topics, onChanged }: { slug: string; topics: Topic[]; onChanged: () => Promise<void> }) {
  const [title, setTitle] = useState("");
  const [editing, setEditing] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState("");

  return (
    <>
      <div className="list">
        {topics.map((topic) => (
          <div key={topic.id} className="list-row">
            {editing === topic.id ? (
              <form
                className="inline-form list-row__main"
                onSubmit={async (event) => {
                  event.preventDefault();
                  if (editTitle.trim()) await api.renameTopic(topic.id, editTitle.trim());
                  setEditing(null);
                  await onChanged();
                }}
              >
                <input className="input input--small form-row__grow" value={editTitle} onChange={(e) => setEditTitle(e.target.value)} autoFocus />
                <button type="submit" className="text-button">
                  speichern
                </button>
              </form>
            ) : (
              <Link className="list-row__main" to={`/topics/${topic.id}`}>
                <span className="list-row__title">{topic.title}</span>
                <span className="list-row__meta">
                  {[topic.in_specs ? `Vorgaben: ${topic.spec_reference || "ja"}` : "nicht aus den Vorgaben", `${topic.material_count} Dateien`].join(" · ")}
                </span>
              </Link>
            )}
            <span className="list-row__end">
              <button
                type="button"
                className="text-button"
                onClick={() => {
                  setEditing(topic.id);
                  setEditTitle(topic.title);
                }}
              >
                umbenennen
              </button>
              <button
                type="button"
                className="text-button text-button--muted"
                onClick={async () => {
                  if (!window.confirm(`Thema ${topic.title} löschen? Fragen und Notizen dazu gehen verloren.`)) return;
                  await api.deleteTopic(topic.id);
                  await onChanged();
                }}
              >
                löschen
              </button>
            </span>
          </div>
        ))}
      </div>
      <form
        className="inline-form"
        onSubmit={async (event) => {
          event.preventDefault();
          if (!title.trim()) return;
          await api.createTopic(slug, title.trim());
          setTitle("");
          await onChanged();
        }}
      >
        <label className="field form-row__grow">
          <span className="field__label">Neues Thema</span>
          <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={120} placeholder="zum Beispiel Kettenregel" />
        </label>
        <button type="submit" className="button">
          Anlegen
        </button>
      </form>
    </>
  );
}
