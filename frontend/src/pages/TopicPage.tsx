import { Fragment, useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { api, errorText, type Note, type TopicDetail } from "../api";
import { ErrorText, StatusTag, usePolling, Working } from "../components/bits";
import { Markdown, splitBlocks } from "../components/Markdown";
import { Panel } from "../components/Panel";

const QUICK_QUESTIONS = ["Einfacher erklären", "Beispiel zeigen", "Frag mich dazu ab"];

type Selection = { text: string; blockIndex: number };

export function TopicPage() {
  const { id } = useParams();
  const topicId = Number(id);
  const navigate = useNavigate();
  const [topic, setTopic] = useState<TopicDetail | null>(null);
  const [error, setError] = useState("");
  const [selection, setSelection] = useState<Selection | null>(null);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [panelOpen, setPanelOpen] = useState(false);
  const [focusNote, setFocusNote] = useState<number | null>(null);
  const articleRef = useRef<HTMLElement>(null);

  const load = useCallback(async () => {
    setTopic(await api.topic(topicId));
  }, [topicId]);

  useEffect(() => {
    setTopic(null);
    setSelection(null);
    load().catch(() => setError("Das Thema konnte nicht geladen werden."));
  }, [load]);

  usePolling(topic?.text_status === "queued", () => {
    load().catch(() => undefined);
  });

  useEffect(() => {
    let timer = 0;
    function onSelectionChange() {
      window.clearTimeout(timer);
      // Wait until the selection handles have settled (touch devices).
      timer = window.setTimeout(() => {
        const current = document.getSelection();
        const article = articleRef.current;
        // A collapsed selection is ignored: tapping into the prompt field collapses
        // the selection and must not close the field.
        if (!current || current.isCollapsed || current.rangeCount === 0 || !article) return;
        const range = current.getRangeAt(0);
        if (!article.contains(range.commonAncestorContainer)) return;
        const text = current.toString().trim();
        if (text.length < 2) return;
        const endNode = range.endContainer instanceof Element ? range.endContainer : range.endContainer.parentElement;
        const block = endNode?.closest<HTMLElement>("[data-block]");
        if (!block) return;
        setSelection({ text: text.slice(0, 2000), blockIndex: Number(block.dataset.block) });
      }, 250);
    }
    document.addEventListener("selectionchange", onSelectionChange);
    return () => {
      document.removeEventListener("selectionchange", onSelectionChange);
      window.clearTimeout(timer);
    };
  }, []);

  const blocks = useMemo(() => splitBlocks(topic?.text ?? ""), [topic?.text]);
  const notesByBlock = useMemo(() => {
    const map = new Map<number, { note: Note; number: number }[]>();
    topic?.notes.forEach((note, index) => {
      const list = map.get(note.block_index) ?? [];
      list.push({ note, number: index + 1 });
      map.set(note.block_index, list);
    });
    return map;
  }, [topic?.notes]);

  async function ask(text: string) {
    if (!selection || !text.trim() || !topic) return;
    setAsking(true);
    setError("");
    try {
      const note = await api.askAboutPassage(topic.id, selection.text, text.trim(), selection.blockIndex);
      setTopic({ ...topic, notes: [...topic.notes, note] });
      setSelection(null);
      setQuestion("");
      document.getSelection()?.removeAllRanges();
      setFocusNote(note.id);
      setPanelOpen(true);
    } catch (cause) {
      setError(errorText(cause, "Die Frage konnte nicht beantwortet werden."));
    } finally {
      setAsking(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    ask(question);
  }

  async function quiz() {
    if (!topic) return;
    const session = await api.startQuiz(topic.id, "choice");
    navigate(`/quizzes/${session.id}`);
  }

  if (!topic) {
    return error ? <div className="notice notice--error">{error}</div> : <div className="notice">Lädt</div>;
  }

  return (
    <div className="page">
      <div className="page__content">
        <div className="crumbs">
          <Link className="crumbs__back" to={`/subjects/${topic.subject_slug}`}>
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden>
              <path d="M10 3L5 8l5 5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            Themen der Klausur
          </Link>
          {topic.position > 0 && (
            <span className="crumbs__aside">
              {topic.previous_id && (
                <Link className="link" to={`/topics/${topic.previous_id}`}>
                  zurück
                </Link>
              )}
              Thema {topic.position} von {topic.total}
              {topic.next_id && (
                <Link className="link" to={`/topics/${topic.next_id}`}>
                  weiter
                </Link>
              )}
            </span>
          )}
        </div>
        <h1 className="marker-title marker-title--reading">
          <span>{topic.title}</span>
        </h1>
        <p className="subject-head__meta">
          {topic.materials.length > 0
            ? `Zusammengefasst aus ${topic.materials.length === 1 ? "einer deiner Dateien" : `${topic.materials.length} deiner Dateien`}`
            : "Noch kein Material zu diesem Thema"}
          {topic.spec_reference && ` · Bildungsplan: ${topic.spec_reference}`} · <StatusTag status={topic.status} />
        </p>

        {topic.text_status === "queued" && (
          <div className="reading">
            <Working>Der Thementext wird geschrieben. Das dauert etwa eine Minute.</Working>
          </div>
        )}
        {topic.text_status === "failed" && (
          <div className="reading">
            <ErrorText>Der Thementext konnte nicht geschrieben werden. {topic.text_error}</ErrorText>
            <button type="button" className="button" onClick={() => api.regenerateTopicText(topic.id).then(setTopic)}>
              Noch einmal versuchen
            </button>
          </div>
        )}

        {topic.text && (
          <article className="reading" ref={articleRef}>
            {blocks.map((block, index) => (
              <Fragment key={index}>
                <div className="reading__block" data-block={index}>
                  <Markdown className="markdown markdown--reading">{block}</Markdown>
                  {notesByBlock.get(index)?.map(({ note, number }) => (
                    <button
                      key={note.id}
                      type="button"
                      className="note-badge"
                      aria-label={`Frage ${number} anzeigen`}
                      onClick={() => {
                        setFocusNote(note.id);
                        setPanelOpen(true);
                      }}
                    >
                      {number}
                    </button>
                  ))}
                </div>
                {selection?.blockIndex === index && (
                  <form className="prompt" onSubmit={submit}>
                    <p className="prompt__quote">{selection.text}</p>
                    <div className="prompt__row">
                      <input
                        className="prompt__input"
                        value={question}
                        onChange={(event) => setQuestion(event.target.value)}
                        placeholder="Frage zur markierten Stelle"
                        aria-label="Frage zur markierten Stelle"
                        disabled={asking}
                      />
                      <button type="submit" className="prompt__send" aria-label="Frage senden" disabled={asking}>
                        <svg width="18" height="18" viewBox="0 0 16 16" fill="none" aria-hidden>
                          <path d="M8 13V3m0 0L4 7m4-4l4 4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                        </svg>
                      </button>
                    </div>
                    {asking ? (
                      <Working>Erklärung wird geschrieben</Working>
                    ) : (
                      <div className="prompt__chips">
                        {QUICK_QUESTIONS.map((quick) => (
                          <button key={quick} type="button" className="chip" onClick={() => ask(quick)}>
                            {quick}
                          </button>
                        ))}
                        <button type="button" className="chip chip--quiet" onClick={() => setSelection(null)}>
                          Schließen
                        </button>
                      </div>
                    )}
                    <ErrorText>{error}</ErrorText>
                  </form>
                )}
              </Fragment>
            ))}
            <div className="reading__footer">
              {topic.materials.length > 0 && (
                <p className="hint">
                  Quellen: {topic.materials.map((m) => m.title).join(", ")}
                </p>
              )}
              <button type="button" className="text-button" onClick={() => api.regenerateTopicText(topic.id).then(setTopic)}>
                Text neu schreiben lassen
              </button>
            </div>
          </article>
        )}
      </div>

      <Panel
        title="Deine Fragen zum Text"
        summary={topic.notes.length === 0 ? "Markieren, fragen, Erklärung landet hier" : `${topic.notes.length} gestellt`}
        open={panelOpen}
        onOpenChange={setPanelOpen}
      >
        <div className="notes">
          {topic.notes.length === 0 && (
            <p className="placeholder">Eine Stelle im Text markieren. Darunter öffnet sich das Fragefeld.</p>
          )}
          {topic.notes.map((note, index) => (
            <NoteCard
              key={note.id}
              note={note}
              number={index + 1}
              focused={focusNote === note.id}
              onChanged={(next) =>
                setTopic({ ...topic, notes: next ? topic.notes.map((n) => (n.id === note.id ? next : n)) : topic.notes.filter((n) => n.id !== note.id) })
              }
            />
          ))}
        </div>
        <div className="panel-footer">
          <p className="hint">Gelesen? Dann prüfen, was sitzt.</p>
          <button type="button" className="button button--primary button--block" onClick={() => quiz().catch(() => undefined)}>
            Thema abfragen
          </button>
        </div>
      </Panel>
    </div>
  );
}

function NoteCard({
  note,
  number,
  focused,
  onChanged,
}: {
  note: Note;
  number: number;
  focused: boolean;
  onChanged: (note: Note | null) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (focused) ref.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [focused]);
  return (
    <div ref={ref} className={`note${focused ? " note--focused" : ""}`}>
      <span className="note__number">{number}</span>
      <div className="note__body">
        <p className="note__question">{note.question}</p>
        <p className="note__quote">„{note.quote}“</p>
        <Markdown>{note.answer}</Markdown>
        <div className="actions actions--quiet">
          {note.has_flashcard ? (
            <span className="hint">als Karteikarte gespeichert</span>
          ) : (
            <button
              type="button"
              className="text-button"
              onClick={async () => {
                await api.noteToFlashcard(note.id);
                onChanged({ ...note, has_flashcard: true });
              }}
            >
              Als Karteikarte
            </button>
          )}
          <button
            type="button"
            className="text-button text-button--muted"
            onClick={async () => {
              await api.deleteNote(note.id);
              onChanged(null);
            }}
          >
            Löschen
          </button>
        </div>
      </div>
    </div>
  );
}
