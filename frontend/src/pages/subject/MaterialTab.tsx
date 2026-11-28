import { useCallback, useEffect, useState } from "react";

import { api, errorText, type Material, type MaterialDetail, type MaterialKind, type Topic } from "../../api";
import { ErrorText, UploadZone, usePolling, Working } from "../../components/bits";
import { Markdown } from "../../components/Markdown";
import { Panel } from "../../components/Panel";
import type { TabProps } from "../SubjectPage";
import { MaterialRow } from "./PrepareTab";
import { KIND_FILTER_LABELS, KIND_LABELS, uploadFiles } from "./upload";

const KINDS = Object.keys(KIND_LABELS) as MaterialKind[];

export function MaterialTab(props: TabProps) {
  const { subject, topics, reloadTopics, header } = props;
  const [materials, setMaterials] = useState<Material[]>([]);
  const [filter, setFilter] = useState<MaterialKind | "all">("all");
  const [selected, setSelected] = useState<number | null>(null);
  const [panelOpen, setPanelOpen] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setMaterials(await api.materials(subject.slug));
  }, [subject.slug]);

  useEffect(() => {
    load().catch(() => undefined);
  }, [load]);

  usePolling(
    materials.some((m) => m.status === "queued"),
    () => {
      load()
        .then(reloadTopics)
        .catch(() => undefined);
    },
  );

  async function onFiles(files: File[]) {
    setUploading(true);
    setError("");
    try {
      const created = await uploadFiles(subject.slug, files);
      await load();
      await reloadTopics();
      if (created[0]) setSelected(created[0].id);
    } catch (cause) {
      setError(errorText(cause, "Das Hochladen hat nicht geklappt."));
    } finally {
      setUploading(false);
    }
  }

  const visible = filter === "all" ? materials : materials.filter((m) => m.kind === filter);
  const selectedMaterial = materials.find((m) => m.id === selected) ?? null;

  return (
    <>
      <div className="page__content">
        {header}
        <section className="section">
          <UploadZone onFiles={onFiles} busy={uploading} />
          <ErrorText>{error}</ErrorText>
          <div className="chips">
            <button type="button" className={`chip${filter === "all" ? " chip--on" : ""}`} onClick={() => setFilter("all")}>
              Alle {materials.length}
            </button>
            {KINDS.map((kind) => {
              const count = materials.filter((m) => m.kind === kind).length;
              if (count === 0) return null;
              return (
                <button
                  key={kind}
                  type="button"
                  className={`chip${filter === kind ? " chip--on" : ""}`}
                  onClick={() => setFilter(kind)}
                >
                  {KIND_FILTER_LABELS[kind]} {count}
                </button>
              );
            })}
          </div>
          {materials.length === 0 && <p className="placeholder">Noch kein Material hochgeladen.</p>}
          <div className="list">
            {visible.map((material) => (
              <div key={material.id} className={material.id === selected ? "list-item--selected" : undefined}>
                <MaterialRow
                  material={material}
                  onSelect={() => {
                    setSelected(material.id);
                    setPanelOpen(true);
                  }}
                />
              </div>
            ))}
          </div>
        </section>
      </div>
      <Panel
        title={selectedMaterial ? selectedMaterial.title : "Datei prüfen"}
        summary={selectedMaterial ? KIND_LABELS[selectedMaterial.kind] : "eine Datei antippen"}
        open={panelOpen}
        onOpenChange={setPanelOpen}
      >
        {selected === null ? (
          <p className="placeholder">
            Eine Datei auswählen, um das Original, den eingelesenen Text und unsichere Stellen zu sehen.
          </p>
        ) : (
          <MaterialPanel
            key={selected}
            id={selected}
            topics={topics}
            subjectSlug={subject.slug}
            onChanged={async () => {
              await load();
              await reloadTopics();
            }}
            onDeleted={async () => {
              setSelected(null);
              setPanelOpen(false);
              await load();
              await reloadTopics();
            }}
          />
        )}
      </Panel>
    </>
  );
}

function MaterialPanel({
  id,
  topics,
  subjectSlug,
  onChanged,
  onDeleted,
}: {
  id: number;
  topics: Topic[];
  subjectSlug: string;
  onChanged: () => Promise<void>;
  onDeleted: () => Promise<void>;
}) {
  const [detail, setDetail] = useState<MaterialDetail | null>(null);
  const [title, setTitle] = useState("");
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState("");
  const [other, setOther] = useState<Record<number, string>>({});
  const [newTopic, setNewTopic] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const next = await api.material(id);
    setDetail(next);
    setTitle(next.title);
  }, [id]);

  useEffect(() => {
    load().catch(() => setError("Die Datei konnte nicht geladen werden."));
  }, [load]);

  usePolling(detail?.status === "queued", () => {
    load()
      .then(onChanged)
      .catch(() => undefined);
  });

  async function apply(action: () => Promise<MaterialDetail>) {
    setError("");
    try {
      const next = await action();
      setDetail(next);
      setTitle(next.title);
      await onChanged();
    } catch (cause) {
      setError(errorText(cause, "Das hat nicht geklappt."));
    }
  }

  if (!detail) return error ? <ErrorText>{error}</ErrorText> : <Working>Lädt</Working>;

  const assigned = new Set(detail.topics.map((t) => t.id));
  const toggleTopic = (topicId: number) => {
    const next = new Set(assigned);
    if (next.has(topicId)) next.delete(topicId);
    else next.add(topicId);
    apply(() => api.updateMaterial(id, { topic_ids: [...next] }));
  };

  return (
    <div className="material-panel">
      <div className="thumbs">
        {detail.files.map((name) =>
          name.endsWith(".pdf") ? (
            <a key={name} className="thumb thumb--pdf" href={api.materialFileUrl(id, name)} target="_blank" rel="noreferrer">
              PDF öffnen
            </a>
          ) : (
            <a key={name} className="thumb" href={api.materialFileUrl(id, name)} target="_blank" rel="noreferrer">
              <img src={api.materialFileUrl(id, name)} alt={`Seite ${name}`} loading="lazy" />
            </a>
          ),
        )}
      </div>

      {detail.status === "queued" && <Working>Wird gelesen. Das dauert bei Fotos eine Weile.</Working>}
      {detail.status === "failed" && (
        <ErrorText>Das Einlesen hat nicht geklappt. {detail.error}</ErrorText>
      )}

      {detail.uncertain.length > 0 && (
        <div className="readings">
          <p className="label">Bitte prüfen</p>
          {detail.uncertain.map((reading) => (
            <div key={reading.index} className="reading-check">
              <p>
                Steht hier <strong>{reading.read}</strong> oder <strong>{reading.alternative}</strong>?
              </p>
              <div className="actions">
                <button type="button" className="button" onClick={() => apply(() => api.resolveReading(id, reading.index, reading.read))}>
                  {reading.read}
                </button>
                <button type="button" className="button" onClick={() => apply(() => api.resolveReading(id, reading.index, reading.alternative))}>
                  {reading.alternative}
                </button>
              </div>
              <form
                className="inline-form"
                onSubmit={(event) => {
                  event.preventDefault();
                  const value = (other[reading.index] ?? "").trim();
                  if (value) apply(() => api.resolveReading(id, reading.index, value));
                }}
              >
                <input
                  className="input input--small"
                  placeholder="anderer Wert"
                  aria-label="anderer Wert"
                  value={other[reading.index] ?? ""}
                  onChange={(event) => setOther({ ...other, [reading.index]: event.target.value })}
                />
                <button type="submit" className="text-button">
                  übernehmen
                </button>
              </form>
            </div>
          ))}
        </div>
      )}

      <form
        className="field"
        onSubmit={(event) => {
          event.preventDefault();
          if (title.trim() && title !== detail.title) apply(() => api.updateMaterial(id, { title }));
        }}
      >
        <span className="field__label">Titel</span>
        <input
          className="input"
          value={title}
          maxLength={120}
          onChange={(event) => setTitle(event.target.value)}
          onBlur={() => {
            if (title.trim() && title !== detail.title) apply(() => api.updateMaterial(id, { title }));
          }}
        />
      </form>

      <label className="field">
        <span className="field__label">Art</span>
        <select
          className="input"
          value={detail.kind}
          onChange={(event) => apply(() => api.updateMaterial(id, { kind: event.target.value as MaterialKind }))}
        >
          {KINDS.map((kind) => (
            <option key={kind} value={kind}>
              {KIND_LABELS[kind]}
            </option>
          ))}
        </select>
      </label>

      <div className="field">
        <span className="field__label">Themen</span>
        <div className="chips">
          {topics.map((topic) => (
            <button
              key={topic.id}
              type="button"
              className={`chip${assigned.has(topic.id) ? " chip--on" : ""}`}
              aria-pressed={assigned.has(topic.id)}
              onClick={() => toggleTopic(topic.id)}
            >
              {topic.title}
            </button>
          ))}
        </div>
        <form
          className="inline-form"
          onSubmit={async (event) => {
            event.preventDefault();
            if (!newTopic.trim()) return;
            try {
              const topic = await api.createTopic(subjectSlug, newTopic.trim());
              setNewTopic("");
              await apply(() => api.updateMaterial(id, { topic_ids: [...assigned, topic.id] }));
            } catch (cause) {
              setError(errorText(cause, "Das Thema konnte nicht angelegt werden."));
            }
          }}
        >
          <input
            className="input input--small"
            placeholder="neues Thema"
            aria-label="neues Thema"
            value={newTopic}
            maxLength={120}
            onChange={(event) => setNewTopic(event.target.value)}
          />
          <button type="submit" className="text-button">
            anlegen
          </button>
        </form>
      </div>

      {detail.status === "ready" && (
        <div className="field">
          <div className="section__head">
            <span className="field__label">Eingelesener Text</span>
            {!editing && (
              <button
                type="button"
                className="text-button"
                onClick={() => {
                  setText(detail.text);
                  setEditing(true);
                }}
              >
                korrigieren
              </button>
            )}
          </div>
          {editing ? (
            <>
              <textarea className="textarea" value={text} rows={14} onChange={(event) => setText(event.target.value)} />
              <div className="actions">
                <button
                  type="button"
                  className="button button--primary"
                  onClick={() => apply(() => api.updateMaterialText(id, text)).then(() => setEditing(false))}
                >
                  Speichern
                </button>
                <button type="button" className="button" onClick={() => setEditing(false)}>
                  Abbrechen
                </button>
              </div>
            </>
          ) : (
            <Markdown className="markdown markdown--small">{detail.text || "_leer_"}</Markdown>
          )}
        </div>
      )}

      <ErrorText>{error}</ErrorText>

      <div className="actions actions--quiet">
        <button type="button" className="text-button" onClick={() => apply(() => api.reingestMaterial(id))}>
          Neu einlesen
        </button>
        <button
          type="button"
          className="text-button text-button--muted"
          onClick={async () => {
            if (!window.confirm("Diese Datei löschen? Das lässt sich nicht rückgängig machen.")) return;
            try {
              await api.deleteMaterial(id);
              await onDeleted();
            } catch (cause) {
              setError(errorText(cause, "Die Datei konnte nicht gelöscht werden."));
            }
          }}
        >
          Löschen
        </button>
      </div>
    </div>
  );
}
