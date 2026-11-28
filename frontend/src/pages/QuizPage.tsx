import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { api, errorText, type Quiz, type QuizItem } from "../api";
import { ErrorText, Progress, Tag, usePolling, Working, wordCount } from "../components/bits";
import { InlineMarkdown, Markdown } from "../components/Markdown";

export function QuizPage() {
  const { id } = useParams();
  const quizId = Number(id);
  const navigate = useNavigate();
  const [quiz, setQuiz] = useState<Quiz | null>(null);
  const [position, setPosition] = useState<number | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const next = await api.quiz(quizId);
    setQuiz(next);
    return next;
  }, [quizId]);

  useEffect(() => {
    load()
      .then((next) => {
        const open = next.items.find((item) => !item.answered);
        setPosition(open ? open.position : next.items.length > 0 ? next.items[next.items.length - 1].position : null);
      })
      .catch(() => setError("Die Abfrage konnte nicht geladen werden."));
  }, [load]);

  usePolling(quiz?.status === "preparing", () => {
    load()
      .then((next) => {
        if (next.status === "active" && position === null) setPosition(1);
      })
      .catch(() => undefined);
  });

  const item = quiz?.items.find((entry) => entry.position === position) ?? null;
  const results = useMemo(() => quiz?.items.map((entry) => entry.result) ?? [], [quiz]);

  function replaceItem(next: QuizItem) {
    if (!quiz) return;
    setQuiz({ ...quiz, items: quiz.items.map((entry) => (entry.position === next.position ? next : entry)) });
  }

  function goNext() {
    if (!quiz || position === null) return;
    const later = quiz.items.find((entry) => entry.position > position && !entry.answered);
    const any = quiz.items.find((entry) => !entry.answered);
    const target = later ?? any;
    setPosition(target ? target.position : -1);
  }

  async function switchKind(kind: "choice" | "text") {
    if (!quiz || kind === quiz.kind) return;
    const next = await api.startQuiz(quiz.topic_id, kind);
    navigate(`/quizzes/${next.id}`);
  }

  if (!quiz) {
    return error ? <div className="notice notice--error">{error}</div> : <div className="notice">Lädt</div>;
  }

  const finished = position === -1 || (quiz.items.length > 0 && quiz.items.every((entry) => entry.answered) && !item);
  const back = `/subjects/${quiz.subject_slug}?tab=practice`;

  return (
    <div className="focus">
      <header className="focus__bar">
        <div className="focus__title">
          <Link to={back} className="icon-button" aria-label="Abfrage schließen">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden>
              <path d="M4 4l10 10M14 4L4 14" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
          </Link>
          <strong>Abfragen</strong>
          <span>{quiz.topic_title}</span>
        </div>
        <div className="segmented" role="radiogroup" aria-label="Frageart">
          <button
            type="button"
            role="radio"
            aria-checked={quiz.kind === "choice"}
            className={`segmented__option${quiz.kind === "choice" ? " segmented__option--on" : ""}`}
            onClick={() => switchKind("choice")}
          >
            Auswahl
          </button>
          <button
            type="button"
            role="radio"
            aria-checked={quiz.kind === "text"}
            className={`segmented__option${quiz.kind === "text" ? " segmented__option--on" : ""}`}
            onClick={() => switchKind("text")}
          >
            Freitext
          </button>
          <Link className="segmented__option" to={`/subjects/${quiz.subject_slug}/flashcards`}>
            Karteikarten
          </Link>
        </div>
      </header>
      {quiz.items.length > 0 && (
        <div className="focus__progress">
          <Progress results={results} current={item ? quiz.items.indexOf(item) : undefined} />
        </div>
      )}

      <main className="focus__main">
        {quiz.status === "preparing" && (
          <Working>Die Fragen werden aus deinem Material erstellt. Das dauert etwa eine Minute.</Working>
        )}
        {quiz.status === "failed" && (
          <div className="stack">
            <ErrorText>Die Fragen konnten nicht erstellt werden. {quiz.error}</ErrorText>
            <Link className="button" to={back}>
              Zurück
            </Link>
          </div>
        )}
        {finished && <Finished quiz={quiz} back={back} onRestart={() => switchKind(quiz.kind === "choice" ? "text" : "choice")} />}
        {!finished && item && item.kind === "choice" && (
          <ChoiceItem
            key={item.position}
            quiz={quiz}
            item={item}
            onAnswered={replaceItem}
            onNext={goNext}
            onQuizChanged={setQuiz}
          />
        )}
        {!finished && item && item.kind === "text" && (
          <TextItem key={item.position} quiz={quiz} item={item} onAnswered={replaceItem} onNext={goNext} />
        )}
      </main>

      <footer className="focus__footer">
        <span>{quiz.kind === "choice" ? "Fragen aus deinem Material" : "Kriterien aus deinem Material"}</span>
        <span>
          {quiz.kind === "choice"
            ? "Tasten 1 bis 4 wählen · Enter weiter"
            : "Die Rückmeldung gibt Hinweise und schreibt den Text nicht um"}
        </span>
      </footer>
    </div>
  );
}

function Finished({ quiz, back, onRestart }: { quiz: Quiz; back: string; onRestart: () => void }) {
  const correct = quiz.items.filter((item) => item.result === "correct").length;
  return (
    <div className="finished">
      <p className="label">Geschafft</p>
      <p className="finished__score">
        {correct} von {quiz.items.length}
      </p>
      <p className="lead">
        {quiz.kind === "choice"
          ? "Falsch beantwortete Fragen sind jetzt Karteikarten und kommen morgen wieder."
          : "Die Rückmeldungen bleiben bei den Aufgaben gespeichert."}
      </p>
      <div className="actions">
        <Link className="button button--primary" to={back}>
          Zurück zum Fach
        </Link>
        <Link className="button" to={`/topics/${quiz.topic_id}`}>
          Thema lesen
        </Link>
        <button type="button" className="button" onClick={onRestart}>
          {quiz.kind === "choice" ? "Freitext üben" : "Auswahlfragen üben"}
        </button>
      </div>
    </div>
  );
}

function ChoiceItem({
  quiz,
  item,
  onAnswered,
  onNext,
  onQuizChanged,
}: {
  quiz: Quiz;
  item: QuizItem;
  onAnswered: (item: QuizItem) => void;
  onNext: () => void;
  onQuizChanged: (quiz: Quiz) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [explanation, setExplanation] = useState("");
  const [error, setError] = useState("");

  const choose = useCallback(
    async (index: number) => {
      if (item.answered || busy) return;
      setBusy(true);
      setError("");
      try {
        onAnswered(await api.answer(quiz.id, item.position, { choice: index }));
      } catch (cause) {
        setError(errorText(cause, "Die Antwort konnte nicht gespeichert werden."));
      } finally {
        setBusy(false);
      }
    },
    [item, busy, quiz.id, onAnswered],
  );

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) return;
      const number = Number(event.key);
      if (number >= 1 && number <= item.options.length) choose(number - 1);
      if (event.key === "Enter" && item.answered) onNext();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [choose, item, onNext]);

  async function explain() {
    setBusy(true);
    try {
      setExplanation((await api.explainItem(quiz.id, item.position)).answer);
    } catch (cause) {
      setError(errorText(cause, "Keine Erklärung erhalten."));
    } finally {
      setBusy(false);
    }
  }

  async function similar() {
    setBusy(true);
    try {
      onQuizChanged(await api.similarItem(quiz.id, item.position));
      onNext();
    } catch (cause) {
      setError(errorText(cause, "Keine ähnliche Aufgabe erhalten."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="quiz">
      <div className="quiz__question">
        <p className="label">
          Frage {item.position} von {quiz.items.length}
        </p>
        <Markdown className="markdown markdown--question">{item.prompt}</Markdown>
        {item.answered && (
          <div className="feedback">
            <Tag tone={item.result === "correct" ? "green" : "pink"}>{item.result === "correct" ? "richtig" : "noch nicht"}</Tag>
            {item.result !== "correct" && item.misconception && <p>{item.misconception}</p>}
            {item.explanation && <Markdown>{item.explanation}</Markdown>}
            {explanation && <Markdown className="markdown explanation">{explanation}</Markdown>}
            {item.source && <p className="source">{item.source}</p>}
          </div>
        )}
      </div>
      <div className="quiz__answers">
        {item.options.map((option, index) => {
          let state = "";
          if (item.answered) {
            if (index === item.correct_index) state = " option--correct";
            else if (index === item.chosen) state = " option--wrong";
            else state = " option--muted";
          }
          return (
            <button
              key={index}
              type="button"
              className={`option${state}`}
              disabled={item.answered || busy}
              onClick={() => choose(index)}
            >
              <span className="option__key">{index + 1}</span>
              <span className="option__text">
                <InlineMarkdown>{option}</InlineMarkdown>
              </span>
              <span className="option__mark" aria-hidden>
                {item.answered && index === item.correct_index ? "✓" : item.answered && index === item.chosen ? "✕" : ""}
              </span>
            </button>
          );
        })}
        <ErrorText>{error}</ErrorText>
        {busy && <Working>Einen Moment</Working>}
        {item.answered && (
          <div className="quiz__actions">
            <div className="actions">
              {!explanation && (
                <button type="button" className="text-button" disabled={busy} onClick={explain}>
                  Erklär mir das genauer
                </button>
              )}
              <button type="button" className="text-button" disabled={busy} onClick={similar}>
                Ähnliche Aufgabe
              </button>
            </div>
            <button type="button" className="button button--primary" onClick={onNext}>
              Weiter
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

const CRITERION_TONE = { solid: "green", unsure: "yellow", missing: "pink" } as const;
const CRITERION_LABEL = { solid: "sitzt", unsure: "unsicher", missing: "fehlt" } as const;

function TextItem({
  quiz,
  item,
  onAnswered,
  onNext,
}: {
  quiz: Quiz;
  item: QuizItem;
  onAnswered: (item: QuizItem) => void;
  onNext: () => void;
}) {
  const [text, setText] = useState(item.answer_text);
  const [editing, setEditing] = useState(!item.answered);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit() {
    if (!text.trim()) return;
    setBusy(true);
    setError("");
    try {
      onAnswered(await api.answer(quiz.id, item.position, { text }));
      setEditing(false);
    } catch (cause) {
      setError(errorText(cause, "Die Rückmeldung konnte nicht erstellt werden."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="quiz quiz--text">
      <div className="quiz__question">
        <p className="label">
          Aufgabe {item.position} von {quiz.items.length}
        </p>
        <Markdown className="markdown markdown--task">{item.prompt}</Markdown>
        <p className="lead">
          {item.instruction} Etwa {item.word_target} Wörter.
        </p>
        {editing ? (
          <textarea
            className="answer-box"
            value={text}
            rows={10}
            autoFocus
            placeholder="Hier schreiben"
            aria-label="Deine Antwort"
            onChange={(event) => setText(event.target.value)}
          />
        ) : (
          <AnnotatedText text={item.answer_text} quotes={item.annotations.map((a) => a.quote)} />
        )}
        <div className="quiz__actions">
          <span className="hint">
            {wordCount(editing ? text : item.answer_text)} Wörter
            {item.revision > 0 && ` · Rückmeldung zu Fassung ${item.revision}`}
          </span>
          <div className="actions">
            {editing ? (
              <button type="button" className="button button--primary" disabled={busy || !text.trim()} onClick={submit}>
                Rückmeldung holen
              </button>
            ) : (
              <>
                <button type="button" className="text-button" onClick={onNext}>
                  Nächste Aufgabe
                </button>
                <button type="button" className="button button--primary" onClick={() => setEditing(true)}>
                  Überarbeiten
                </button>
              </>
            )}
          </div>
        </div>
        {busy && <Working>Rückmeldung wird geschrieben</Working>}
        <ErrorText>{error}</ErrorText>
      </div>
      <aside className="quiz__feedback">
        <h2 className="section__title">Rückmeldung</h2>
        {item.criteria_feedback.length === 0 && (
          <>
            <p className="hint">Darauf wird geachtet:</p>
            <ul className="criteria">
              {item.criteria.map((criterion) => (
                <li key={criterion}>{criterion}</li>
              ))}
            </ul>
          </>
        )}
        <div className="list">
          {item.criteria_feedback.map((criterion) => (
            <div key={criterion.name} className="list-row list-row--static">
              <span className="list-row__main">{criterion.name}</span>
              <Tag tone={CRITERION_TONE[criterion.status]}>{CRITERION_LABEL[criterion.status]}</Tag>
            </div>
          ))}
        </div>
        {item.annotations.map((annotation, index) => (
          <div key={index} className="note">
            <span className="note__number">{index + 1}</span>
            <div className="note__body">
              {annotation.quote && <p className="note__quote">„{annotation.quote}“</p>}
              <p>{annotation.comment}</p>
            </div>
          </div>
        ))}
      </aside>
    </div>
  );
}

/** The learner's text with the quoted passages of the feedback highlighted and numbered. */
function AnnotatedText({ text, quotes }: { text: string; quotes: string[] }) {
  const parts: { text: string; number?: number }[] = [];
  let rest = text;
  const marks = quotes
    .map((quote, index) => ({ quote: quote.trim(), number: index + 1 }))
    .filter((m) => m.quote && text.includes(m.quote))
    .sort((a, b) => text.indexOf(a.quote) - text.indexOf(b.quote));
  for (const mark of marks) {
    const at = rest.indexOf(mark.quote);
    if (at === -1) continue;
    parts.push({ text: rest.slice(0, at) });
    parts.push({ text: mark.quote, number: mark.number });
    rest = rest.slice(at + mark.quote.length);
  }
  parts.push({ text: rest });
  return (
    <div className="answer-box answer-box--read">
      {parts.map((part, index) =>
        part.number ? (
          <span key={index}>
            <mark>{part.text}</mark>
            <sup className="note-badge note-badge--inline">{part.number}</sup>
          </span>
        ) : (
          <span key={index}>{part.text}</span>
        ),
      )}
    </div>
  );
}
