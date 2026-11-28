import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import {
  api,
  errorText,
  type FlashcardSummary,
  type MockExam,
  type QuizKind,
  type QuizSummary,
} from "../../api";
import { ErrorText, Progress, StatusTag, usePolling } from "../../components/bits";
import { InlineMarkdown } from "../../components/Markdown";
import { Panel } from "../../components/Panel";
import { nextExam } from "../../dates";
import type { TabProps } from "../SubjectPage";
import { uploadDay } from "./upload";

const MOCK_STATUS: Record<MockExam["status"], string> = {
  queued: "wird erstellt",
  ready: "bereit zum Drucken",
  submitted: "wird korrigiert",
  corrected: "korrigiert",
  failed: "Fehler beim Erstellen",
};

export function PracticeTab(props: TabProps) {
  const { subject, topics, header } = props;
  const navigate = useNavigate();
  const [quizzes, setQuizzes] = useState<QuizSummary[]>([]);
  const [mocks, setMocks] = useState<MockExam[]>([]);
  const [duration, setDuration] = useState(45);
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);

  const load = useCallback(async () => {
    const [quizList, mockList] = await Promise.all([api.recentQuizzes(subject.slug), api.mockExams(subject.slug)]);
    setQuizzes(quizList);
    setMocks(mockList);
  }, [subject.slug]);

  useEffect(() => {
    load().catch(() => undefined);
  }, [load]);

  usePolling(
    mocks.some((m) => m.status === "queued" || m.status === "submitted"),
    () => {
      load().catch(() => undefined);
    },
  );

  async function start(topicId: number, kind: QuizKind) {
    setStarting(true);
    setError("");
    try {
      const quiz = await api.startQuiz(topicId, kind);
      navigate(`/quizzes/${quiz.id}`);
    } catch (cause) {
      setError(errorText(cause, "Die Abfrage konnte nicht gestartet werden."));
      setStarting(false);
    }
  }

  async function createMock() {
    setError("");
    try {
      await api.createMockExam(subject.slug, duration);
      await load();
    } catch (cause) {
      setError(errorText(cause, "Die Probeklausur konnte nicht erstellt werden."));
    }
  }

  const unfinished = quizzes.find((q) => q.status !== "done" && (q.status === "preparing" || q.answered < q.total));
  const exam = nextExam(subject);
  const ordered =
    exam && exam.topic_ids.length > 0
      ? [...topics].sort((a, b) => Number(exam.topic_ids.includes(b.id)) - Number(exam.topic_ids.includes(a.id)))
      : topics;

  return (
    <>
      <div className="page__content">
        {header}
        {unfinished && (
          <section className="continue">
            <div className="continue__text">
              <p className="label">
                Angefangen · {unfinished.kind === "choice" ? "Frage" : "Aufgabe"} {Math.min(unfinished.answered + 1, unfinished.total)} von{" "}
                {unfinished.total || "…"}
              </p>
              <p className="continue__title">{unfinished.topic_title} abfragen</p>
              {unfinished.total > 0 && <Progress results={unfinished.results} />}
            </div>
            <Link className="button button--primary" to={`/quizzes/${unfinished.id}`}>
              Weitermachen
            </Link>
          </section>
        )}

        <section className="section">
          <h2 className="section__title">Nach Thema</h2>
          {topics.length === 0 && <p className="placeholder">Noch keine Themen.</p>}
          <div className="list">
            {ordered.map((topic) => (
              <div key={topic.id} className="list-row">
                <Link className="list-row__main" to={`/topics/${topic.id}`}>
                  <span className="list-row__title">{topic.title}</span>
                  <span className="list-row__meta">
                    {topic.material_count === 0
                      ? "kein Material"
                      : topic.last_answered > 0
                        ? `zuletzt ${formatScore(topic.last_correct)} von ${topic.last_answered}`
                        : "noch nicht geübt"}
                  </span>
                </Link>
                <span className="list-row__end">
                  <StatusTag status={topic.status} />
                  {topic.material_count > 0 && (
                    <>
                      <button type="button" className="text-button" disabled={starting} onClick={() => start(topic.id, "choice")}>
                        Abfragen
                      </button>
                      <button type="button" className="text-button" disabled={starting} onClick={() => start(topic.id, "text")}>
                        Freitext
                      </button>
                    </>
                  )}
                </span>
              </div>
            ))}
          </div>
          <ErrorText>{error}</ErrorText>
        </section>

        <section className="section">
          <h2 className="section__title">Probeklausur</h2>
          <p className="hint">
            Wird als Seite zum Drucken erstellt. Auf Papier schreiben, die Lösung fotografieren und zur Korrektur
            hochladen. Die Musterlösung gibt es nach dem Hochladen.
          </p>
          <div className="inline-form">
            <div className="chips">
              {[30, 45, 60, 90].map((minutes) => (
                <button
                  key={minutes}
                  type="button"
                  className={`chip${duration === minutes ? " chip--on" : ""}`}
                  onClick={() => setDuration(minutes)}
                >
                  {minutes} Minuten
                </button>
              ))}
            </div>
            <button type="button" className="button" onClick={createMock}>
              Probeklausur erstellen
            </button>
          </div>
          <div className="list">
            {mocks.map((mock) => (
              <Link key={mock.id} className="list-row" to={`/mock-exams/${mock.id}`}>
                <span className="filetype">PDF</span>
                <span className="list-row__main">
                  <span className="list-row__title">
                    Probeklausur {mock.number} {createdLabel(mock.created_at)}
                  </span>
                  <span className="list-row__meta">{mock.duration_minutes} Minuten</span>
                </span>
                <span className="list-row__end">
                  <span className={`row-status${mock.status === "failed" ? " row-status--error" : ""}`}>
                    {MOCK_STATUS[mock.status]}
                  </span>
                </span>
              </Link>
            ))}
          </div>
        </section>
      </div>
      <FlashcardPanel {...props} />
    </>
  );
}

function createdLabel(createdAt: string): string {
  const day = uploadDay(createdAt);
  return day === "heute" || day === "gestern" ? `von ${day}` : `vom ${day}`;
}

function formatScore(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(1).replace(".", ",");
}

const WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];

function FlashcardPanel({ subject }: TabProps) {
  const [summary, setSummary] = useState<FlashcardSummary | null>(null);

  useEffect(() => {
    api
      .flashcardSummary(subject.slug)
      .then(setSummary)
      .catch(() => undefined);
  }, [subject.slug]);

  const today = new Date();
  const todayIso = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;

  return (
    <Panel title="Karteikarten" summary={summary ? `${summary.due} heute fällig` : "aus falschen Antworten und eigenen Fragen"}>
      {summary && (
        <div className="cards-summary">
          <div className="big-number">
            <span className="big-number__value">{summary.due}</span>
            <span className="big-number__text">
              Karten sind heute fällig
              <br />
              von {summary.total} in {subject.name}
            </span>
          </div>
          {summary.due > 0 ? (
            <Link className="button button--primary button--block" to={`/subjects/${subject.slug}/flashcards`}>
              Karten wiederholen
            </Link>
          ) : (
            <p className="hint">
              {summary.total === 0
                ? "Karten entstehen von selbst aus falschen Antworten und aus deinen Fragen zum Text."
                : "Heute ist nichts fällig."}
            </p>
          )}
          {summary.latest && (
            <div className="field">
              <p className="label">Zuletzt dazugekommen</p>
              <div className="card-preview">
                <p className="card-preview__front">
                  <InlineMarkdown>{summary.latest.front}</InlineMarkdown>
                </p>
                <p className="hint">{summary.latest.topic_title}</p>
              </div>
            </div>
          )}
          <div className="field">
            <p className="label">Diese Woche geübt</p>
            <div className="week">
              {summary.week.map((day, index) => (
                <span
                  key={day}
                  className={`week__day${summary.practiced_days.includes(day) ? " week__day--on" : ""}${day === todayIso ? " week__day--today" : ""}`}
                >
                  {WEEKDAYS[index]}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}
    </Panel>
  );
}
