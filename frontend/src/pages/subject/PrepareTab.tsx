import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { api, errorText, type Material, type Topic } from "../../api";
import { ErrorText, StatusTag, UploadZone, usePolling, Working, countText } from "../../components/bits";
import { Markdown } from "../../components/Markdown";
import { Panel } from "../../components/Panel";
import { nextExam } from "../../dates";
import type { TabProps } from "../SubjectPage";
import { KIND_LABELS, uploadDay, uploadFiles } from "./upload";

function MaterialStatus({ material }: { material: Material }) {
  if (material.status === "queued") return <span className="row-status row-status--busy">wird gelesen</span>;
  if (material.status === "failed") return <span className="row-status row-status--error">Fehler</span>;
  if (material.uncertain_count > 0) return <span className="tag" data-tone="yellow">prüfen</span>;
  return <span className="row-status">eingelesen</span>;
}

export function MaterialRow({ material, onSelect }: { material: Material; onSelect?: () => void }) {
  const content = (
    <>
      <span className="filetype">{material.source_type === "pdf" ? "PDF" : "FOTO"}</span>
      <span className="list-row__main">
        <span className="list-row__title">{material.title}</span>
        <span className="list-row__meta">
          {material.topics.map((t) => t.title).join(", ") || KIND_LABELS[material.kind]} ·{" "}
          {uploadDay(material.created_at)}
        </span>
      </span>
      <span className="list-row__end">
        <MaterialStatus material={material} />
      </span>
    </>
  );
  return onSelect ? (
    <button type="button" className="list-row" onClick={onSelect}>
      {content}
    </button>
  ) : (
    <div className="list-row">{content}</div>
  );
}

function TopicUpload({ slug, topic, onDone }: { slug: string; topic: Topic; onDone: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  return (
    <>
      <button type="button" className="text-button" disabled={busy} onClick={() => input.current?.click()}>
        {busy ? "lädt" : "hochladen"}
      </button>
      <input
        ref={input}
        type="file"
        accept="image/*,application/pdf"
        multiple
        hidden
        onChange={async (event) => {
          const list = Array.from(event.target.files ?? []);
          event.target.value = "";
          if (list.length === 0) return;
          setBusy(true);
          try {
            await uploadFiles(slug, list, topic.id);
            onDone();
          } finally {
            setBusy(false);
          }
        }}
      />
    </>
  );
}

export function PrepareTab(props: TabProps) {
  const { subject, topics, reloadTopics, header } = props;
  const [materials, setMaterials] = useState<Material[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setMaterials(await api.materials(subject.slug));
  }, [subject.slug]);

  useEffect(() => {
    load().catch(() => undefined);
  }, [load]);

  const busy = materials.some((m) => m.status === "queued");
  usePolling(busy, () => {
    load()
      .then(() => reloadTopics())
      .catch(() => undefined);
  });

  const exam = nextExam(subject);
  const examTopics = exam && exam.topic_ids.length > 0 ? topics.filter((t) => exam.topic_ids.includes(t.id)) : topics;

  async function onFiles(files: File[]) {
    setUploading(true);
    setError("");
    try {
      await uploadFiles(subject.slug, files);
      await load();
      await reloadTopics();
    } catch (cause) {
      setError(errorText(cause, "Das Hochladen hat nicht geklappt."));
    } finally {
      setUploading(false);
    }
  }

  return (
    <>
    <div className="page__content">
      {header}
      <section className="section">
        <div className="section__head">
          <h2 className="section__title">{exam ? "Themen der Klausur" : "Themen"}</h2>
          <Link className="section__aside link" to={`/subjects/${subject.slug}/settings`}>
            aus Material und Vorgaben abgeleitet · bearbeiten
          </Link>
        </div>
        {examTopics.length === 0 && (
          <p className="placeholder">
            Noch keine Themen. Sie entstehen aus hochgeladenem Material und aus den Vorgaben unter
            Fach einrichten.
          </p>
        )}
        <div className="list">
          {examTopics.map((topic) => (
            <div key={topic.id} className="list-row">
              <Link className="list-row__main" to={`/topics/${topic.id}`}>
                <span className="list-row__title">{topic.title}</span>
                <span className="list-row__meta">
                  {[topic.spec_reference, topic.material_count ? countText(topic.material_count, "Datei", "Dateien") : ""]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              </Link>
              <span className="list-row__end">
                {topic.material_count === 0 && (
                  <TopicUpload slug={subject.slug} topic={topic} onDone={() => load().then(reloadTopics)} />
                )}
                <StatusTag status={topic.status} />
              </span>
            </div>
          ))}
        </div>
      </section>

      <section className="section">
        <h2 className="section__title">Material</h2>
        <UploadZone onFiles={onFiles} busy={uploading} />
        <ErrorText>{error}</ErrorText>
        <div className="list">
          {materials.slice(0, 4).map((material) => (
            <MaterialRow key={material.id} material={material} />
          ))}
        </div>
      </section>
    </div>
    <PreparePanel {...props} />
    </>
  );
}

type Message = { role: "question" | "answer" | "error"; text: string };

function Assistant({ subject, topics, showTab }: TabProps) {
  const navigate = useNavigate();
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [waiting, setWaiting] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);

  async function ask(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (!text || waiting) return;
    setMessages((list) => [...list, { role: "question", text }]);
    setQuestion("");
    setWaiting(true);
    try {
      const { answer } = await api.askSubject(subject.slug, text);
      setMessages((list) => [...list, { role: "answer", text: answer }]);
    } catch (cause) {
      setMessages((list) => [...list, { role: "error", text: errorText(cause, "Keine Antwort erhalten.") }]);
    } finally {
      setWaiting(false);
    }
  }

  async function quizWeakest() {
    const order = ["weak", "unsure", "new", "solid", "open"];
    const candidates = topics.filter((t) => t.material_count > 0);
    const topic = [...candidates].sort((a, b) => order.indexOf(a.status) - order.indexOf(b.status))[0];
    if (!topic) {
      setMessages((list) => [...list, { role: "error", text: "Zum Abfragen braucht ein Thema zuerst Material." }]);
      return;
    }
    const quiz = await api.startQuiz(topic.id, "choice");
    navigate(`/quizzes/${quiz.id}`);
  }

  return (
    <div className="assistant">
      <div className="chips">
        <button type="button" className="chip chip--on" onClick={() => input.current?.focus()}>
          Fragen
        </button>
        <button type="button" className="chip" onClick={() => quizWeakest().catch(() => undefined)}>
          Abfragen
        </button>
        <button type="button" className="chip" onClick={() => showTab("practice")}>
          Probeklausur
        </button>
      </div>
      <div className="assistant__log">
        {messages.length === 0 && (
          <p className="placeholder">
            Frag etwas zum Fach. Die Antwort stützt sich auf dein Material. Abfragen startet das Thema, das
            am wenigsten sitzt.
          </p>
        )}
        {messages.map((message, index) =>
          message.role === "question" ? (
            <p key={index} className="bubble">
              {message.text}
            </p>
          ) : message.role === "error" ? (
            <p key={index} className="form-error">
              {message.text}
            </p>
          ) : (
            <Markdown key={index}>{message.text}</Markdown>
          ),
        )}
        {waiting && <Working>Denkt nach</Working>}
      </div>
      <form className="composer" onSubmit={ask}>
        <textarea
          ref={input}
          className="composer__input"
          rows={2}
          value={question}
          placeholder="Frage zum Fach eingeben"
          aria-label="Frage zum Fach"
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) ask(event);
          }}
        />
        <button type="submit" className="send" aria-label="Senden" disabled={waiting || !question.trim()}>
          <svg width="18" height="18" viewBox="0 0 16 16" fill="none" aria-hidden>
            <path d="M8 13V3m0 0L4 7m4-4l4 4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
      </form>
    </div>
  );
}

function PreparePanel(props: TabProps) {
  return (
    <Panel title="Lernassistent" summary={`kennt ${countText(props.subject.material_count, "Datei", "Dateien")} und die Vorgaben`}>
      <Assistant {...props} />
    </Panel>
  );
}
