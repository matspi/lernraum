import { Fragment, useEffect, useRef, useState, type FormEvent } from "react";

import { Panel } from "../components/Panel";

/**
 * Test page for the riskiest interaction of the design: select a passage in a
 * text, ask a question about it. Static content, no model call. Its purpose is
 * to try text selection on a real touch device, where the system shows its own
 * selection toolbar above the selection.
 */

type Block = { kind: "heading" | "paragraph" | "formula"; text: string };

const BLOCKS: Block[] = [
  { kind: "heading", text: "Kettenregel" },
  {
    kind: "paragraph",
    text: "Die Kettenregel brauchst du, wenn eine Funktion in einer anderen steckt, zum Beispiel bei (2x + 1)³. Außen steht „hoch 3“, innen steht 2x + 1.",
  },
  { kind: "formula", text: "f(x) = u(v(x))  ⟹  f'(x) = u'(v(x)) · v'(x)" },
  {
    kind: "paragraph",
    text: "Merksatz: äußere Ableitung mal innere Ableitung. Die innere Funktion bleibt in der äußeren Ableitung unverändert stehen und wird erst danach abgeleitet.",
  },
  { kind: "heading", text: "Beispiel" },
  {
    kind: "paragraph",
    text: "Für f(x) = (2x + 1)³ ist die äußere Ableitung 3(2x + 1)² und die innere Ableitung 2. Zusammen ergibt das f'(x) = 3(2x + 1)² · 2 = 6(2x + 1)².",
  },
];

const QUICK_QUESTIONS = ["Einfacher erklären", "Beispiel zeigen", "Frag mich dazu ab"];

type Selection = { text: string; blockIndex: number };
type Note = { id: number; quote: string; question: string };

export function ReadingDemoPage() {
  const articleRef = useRef<HTMLElement>(null);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [question, setQuestion] = useState("");
  const [notes, setNotes] = useState<Note[]>([]);

  useEffect(() => {
    let timer = 0;
    function onSelectionChange() {
      window.clearTimeout(timer);
      // Wait until the selection handles have settled.
      timer = window.setTimeout(() => {
        const current = document.getSelection();
        const article = articleRef.current;
        // A collapsed selection is ignored on purpose: tapping into the prompt
        // field collapses the selection and must not close the field.
        if (!current || current.isCollapsed || current.rangeCount === 0 || !article) return;
        const range = current.getRangeAt(0);
        if (!article.contains(range.commonAncestorContainer)) return;
        const text = current.toString().trim();
        if (text.length < 2) return;
        const endNode =
          range.endContainer instanceof Element
            ? range.endContainer
            : range.endContainer.parentElement;
        const block = endNode?.closest<HTMLElement>("[data-block]");
        if (!block) return;
        setSelection({ text, blockIndex: Number(block.dataset.block) });
      }, 250);
    }
    document.addEventListener("selectionchange", onSelectionChange);
    return () => {
      document.removeEventListener("selectionchange", onSelectionChange);
      window.clearTimeout(timer);
    };
  }, []);

  function ask(text: string) {
    if (!selection || !text.trim()) return;
    setNotes((existing) => [
      ...existing,
      { id: existing.length + 1, quote: selection.text, question: text.trim() },
    ]);
    setSelection(null);
    setQuestion("");
    document.getSelection()?.removeAllRanges();
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    ask(question);
  }

  return (
    <div className="page">
      <div className="page__content">
        <p className="label">Testseite</p>
        <h1 className="marker-title marker-title--reading">
          <span>Markieren und Fragen</span>
        </h1>
        <p className="subject-head__meta">
          Eine Stelle im Text markieren. Darunter öffnet sich das Fragefeld. Es antwortet noch kein
          Modell.
        </p>

        <article className="reading" ref={articleRef}>
          {BLOCKS.map((block, index) => (
            <Fragment key={index}>
              {block.kind === "heading" && (
                <h2 className="reading__heading" data-block={index}>
                  {block.text}
                </h2>
              )}
              {block.kind === "paragraph" && <p data-block={index}>{block.text}</p>}
              {block.kind === "formula" && (
                <p className="reading__formula" data-block={index}>
                  {block.text}
                </p>
              )}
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
                    />
                    <button type="submit" className="prompt__send" aria-label="Frage senden">
                      <svg width="18" height="18" viewBox="0 0 16 16" fill="none" aria-hidden>
                        <path
                          d="M8 13V3m0 0L4 7m4-4l4 4"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    </button>
                  </div>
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
                </form>
              )}
            </Fragment>
          ))}
        </article>
      </div>

      <Panel
        title="Deine Fragen zum Text"
        summary={notes.length === 0 ? "noch keine" : `${notes.length} gestellt`}
      >
        {notes.length === 0 && (
          <p className="placeholder">Markieren, fragen, die Erklärung landet hier.</p>
        )}
        {notes.map((note) => (
          <div key={note.id} className="note">
            <span className="note__number">{note.id}</span>
            <div>
              <p className="note__question">{note.question}</p>
              <p className="note__quote">{note.quote}</p>
              <p className="placeholder">Hier erscheint später die Erklärung des Modells.</p>
            </div>
          </div>
        ))}
      </Panel>
    </div>
  );
}
