import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { api, errorText, type Flashcard, type Rating } from "../api";
import { ErrorText, Progress } from "../components/bits";
import { InlineMarkdown, Markdown } from "../components/Markdown";

const ORIGIN_LABEL: Record<Flashcard["origin"], string> = {
  note: "aus deiner Frage zum Text",
  answer: "aus einer falschen Antwort",
  manual: "selbst aus dem Text erstellt",
};

const RATINGS: { rating: Rating; label: string; tone: string }[] = [
  { rating: "again", label: "nicht gewusst", tone: "pink" },
  { rating: "unsure", label: "unsicher", tone: "yellow" },
  { rating: "known", label: "gewusst", tone: "green" },
];

function inDays(days: number): string {
  return days === 1 ? "kommt morgen wieder" : `in ${days} Tagen`;
}

export function FlashcardsPage() {
  const { slug = "" } = useParams();
  const [cards, setCards] = useState<Flashcard[] | null>(null);
  const [intervals, setIntervals] = useState<Record<Rating, number>>({ again: 1, unsure: 3, known: 7 });
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [ratings, setRatings] = useState<Rating[]>([]);
  const [editing, setEditing] = useState(false);
  const [front, setFront] = useState("");
  const [back, setBack] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.dueFlashcards(slug), api.flashcardSummary(slug)])
      .then(([due, summary]) => {
        setCards(due);
        setIntervals(summary.intervals);
      })
      .catch(() => setError("Die Karten konnten nicht geladen werden."));
  }, [slug]);

  const card = cards?.[index] ?? null;

  const rate = useCallback(
    async (rating: Rating) => {
      if (!card || !flipped) return;
      setError("");
      try {
        await api.reviewFlashcard(card.id, rating);
        setRatings((list) => [...list, rating]);
        setIndex((value) => value + 1);
        setFlipped(false);
      } catch (cause) {
        setError(errorText(cause, "Die Bewertung konnte nicht gespeichert werden."));
      }
    },
    [card, flipped],
  );

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (editing || event.target instanceof HTMLTextAreaElement) return;
      if (event.key === " ") {
        event.preventDefault();
        setFlipped((value) => !value);
      }
      const number = Number(event.key);
      if (number >= 1 && number <= 3) rate(RATINGS[number - 1].rating);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [rate, editing]);

  const back_ = `/subjects/${slug}?tab=practice`;
  const tones = { again: "wrong", unsure: "partial", known: "correct" } as const;

  return (
    <div className="focus">
      <header className="focus__bar">
        <div className="focus__title">
          <Link to={back_} className="icon-button" aria-label="Karteikarten schließen">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden>
              <path d="M4 4l10 10M14 4L4 14" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
          </Link>
          <strong>Karteikarten</strong>
          <span>{cards ? `${cards.length} fällig` : ""}</span>
        </div>
        {cards && card && (
          <strong>
            Karte {index + 1} von {cards.length}
          </strong>
        )}
      </header>
      {cards && cards.length > 0 && (
        <div className="focus__progress">
          <Progress
            results={cards.map((_, i) => (ratings[i] ? tones[ratings[i]] : null))}
            current={index}
          />
        </div>
      )}
      <main className="focus__main focus__main--center">
        <ErrorText>{error}</ErrorText>
        {cards && cards.length === 0 && (
          <div className="finished">
            <p className="finished__score">Nichts fällig</p>
            <p className="lead">Karten entstehen aus falschen Antworten und aus deinen Fragen zum Text.</p>
            <Link className="button button--primary" to={back_}>
              Zurück zum Fach
            </Link>
          </div>
        )}
        {cards && cards.length > 0 && !card && (
          <div className="finished">
            <p className="label">Geschafft</p>
            <p className="finished__score">{ratings.filter((r) => r === "known").length} gewusst</p>
            <p className="lead">
              {ratings.filter((r) => r === "again").length} kommen morgen wieder,{" "}
              {ratings.filter((r) => r === "unsure").length} in {intervals.unsure} Tagen.
            </p>
            <Link className="button button--primary" to={back_}>
              Zurück zum Fach
            </Link>
          </div>
        )}
        {card && (
          <>
            <div className="card-stack">
              <div className="card-stack__behind" aria-hidden />
              <div
                className="flashcard"
                role="button"
                tabIndex={0}
                onClick={() => !editing && setFlipped(true)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !editing) setFlipped(true);
                }}
              >
                {editing ? (
                  <div className="stack" onClick={(event) => event.stopPropagation()}>
                    <label className="field">
                      <span className="field__label">Vorderseite</span>
                      <textarea className="textarea textarea--small" value={front} onChange={(e) => setFront(e.target.value)} />
                    </label>
                    <label className="field">
                      <span className="field__label">Rückseite</span>
                      <textarea className="textarea textarea--small" value={back} onChange={(e) => setBack(e.target.value)} />
                    </label>
                    <div className="actions">
                      <button
                        type="button"
                        className="button button--primary"
                        onClick={async () => {
                          const updated = await api.updateFlashcard(card.id, front, back);
                          setCards(cards!.map((c) => (c.id === card.id ? updated : c)));
                          setEditing(false);
                        }}
                      >
                        Speichern
                      </button>
                      <button type="button" className="button" onClick={() => setEditing(false)}>
                        Abbrechen
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="flashcard__front">
                      <p className="label">Frage · {card.topic_title}</p>
                      <p className="flashcard__question">
                        <InlineMarkdown>{card.front}</InlineMarkdown>
                      </p>
                    </div>
                    {flipped ? (
                      <div className="flashcard__back">
                        <p className="label">Antwort</p>
                        <Markdown className="markdown markdown--card">{card.back}</Markdown>
                      </div>
                    ) : (
                      <p className="hint">Antippen zum Umdrehen</p>
                    )}
                    <div className="flashcard__foot" onClick={(event) => event.stopPropagation()}>
                      <span className="hint">
                        {ORIGIN_LABEL[card.origin]}
                      </span>
                      <div className="actions">
                        {card.topic_id && (
                          <Link className="text-button" to={`/topics/${card.topic_id}`}>
                            Im Text zeigen
                          </Link>
                        )}
                        <button
                          type="button"
                          className="text-button"
                          onClick={() => {
                            setFront(card.front);
                            setBack(card.back);
                            setEditing(true);
                          }}
                        >
                          Bearbeiten
                        </button>
                        <button
                          type="button"
                          className="text-button text-button--muted"
                          onClick={async () => {
                            if (!window.confirm("Diese Karte löschen?")) return;
                            await api.deleteFlashcard(card.id);
                            setCards(cards!.filter((c) => c.id !== card.id));
                            setFlipped(false);
                          }}
                        >
                          Löschen
                        </button>
                      </div>
                    </div>
                  </>
                )}
              </div>
            </div>
            <div className="ratings">
              {RATINGS.map(({ rating, label, tone }, i) => (
                <button
                  key={rating}
                  type="button"
                  className="rating"
                  data-tone={tone}
                  disabled={!flipped}
                  onClick={() => rate(rating)}
                >
                  <span className="option__key">{i + 1}</span>
                  <span>
                    <strong>{label}</strong>
                    <span className="rating__when">{inDays(intervals[rating])}</span>
                  </span>
                </button>
              ))}
            </div>
          </>
        )}
      </main>
      <footer className="focus__footer">
        <span>Vor der Klausur kommen alle Karten zu den Klausurthemen noch einmal</span>
        <span>Leertaste umdrehen · Tasten 1 bis 3 bewerten</span>
      </footer>
    </div>
  );
}
