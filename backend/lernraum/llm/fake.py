from __future__ import annotations

import json
import re

from lernraum.llm.base import LlmRequest


class FakeProvider:
    """Deterministic stand-in for development and tests. Calls no model.

    It answers every operation in the format the app expects, so the whole flow
    can be clicked through without a model connection. The content is filler.
    """

    name = "fake"

    def is_available(self) -> bool:
        return True

    def complete(self, request: LlmRequest) -> str:
        handler = getattr(self, f"_{request.operation}", None)
        if handler is None:
            return f"[Platzhalter:{request.task.value}] {request.prompt[:200]}"
        return handler(request)

    @staticmethod
    def _count(request: LlmRequest, default: int) -> int:
        match = re.search(r"Anzahl: (\d+)", request.prompt)
        return int(match.group(1)) if match else default

    def _ingest_material(self, request: LlmRequest) -> str:
        pages = "\n\n".join(
            f"## Seite {number}\n\nPlatzhaltertext für {path.name}. Die Kettenregel lautet "
            "$f'(x) = u'(v(x)) \\cdot v'(x)$."
            for number, path in enumerate(request.files, start=1)
        )
        return pages + "\n\nWachstumskonstante k = [[unsicher: 0,35 | 0,85]]\n"

    def _assign_material(self, request: LlmRequest) -> str:
        return json.dumps(
            {
                "title": "Hefteintrag Kettenregel",
                "kind": "notes",
                "topics": [{"existing_id": None, "title": "Produkt- und Kettenregel"}],
            }
        )

    def _derive_spec_topics(self, request: LlmRequest) -> str:
        topics = [
            ("Produkt- und Kettenregel", "Funktionaler Zusammenhang"),
            ("Extrem- und Wendepunkte", "Funktionaler Zusammenhang"),
            ("Wachstumsvorgänge modellieren", "Modellieren"),
        ]
        return json.dumps({"topics": [{"existing_id": None, "title": t, "reference": r} for t, r in topics]})

    def _topic_text(self, request: LlmRequest) -> str:
        return (
            "## Kettenregel\n\n"
            "Die Kettenregel brauchst du, wenn eine Funktion in einer anderen steckt, "
            "zum Beispiel bei $(2x + 1)^3$.\n\n"
            "$$f(x) = u(v(x)) \\quad\\Rightarrow\\quad f'(x) = u'(v(x)) \\cdot v'(x)$$\n\n"
            "Merksatz: äußere Ableitung mal innere Ableitung. Die innere Funktion bleibt in der "
            "äußeren Ableitung unverändert stehen und wird erst danach abgeleitet.\n\n"
            "## Beispiel\n\n"
            "Für $f(x) = (2x + 1)^3$ ist die äußere Ableitung $3(2x + 1)^2$ und die innere "
            "Ableitung $2$. Zusammen ergibt das $f'(x) = 6(2x + 1)^2$.\n\n"
            "Dieser Text ist ein Platzhalter. Es ist kein Modell angebunden.\n"
        )

    def _answer_note(self, request: LlmRequest) -> str:
        return "Platzhalterantwort. Mit einem angebundenen Modell steht hier die Erklärung."

    _ask_subject = _answer_note

    def _flashcard_draft(self, request: LlmRequest) -> str:
        return json.dumps(
            {
                "front": "Platzhalterfrage zur markierten Stelle",
                "back": "Platzhalterantwort. Mit einem angebundenen Modell steht hier der Inhalt der Stelle.",
            }
        )

    _explain_answer = _answer_note

    def _choice_questions(self, request: LlmRequest) -> str:
        questions = []
        for number in range(1, self._count(request, 10) + 1):
            questions.append(
                {
                    "prompt": f"Platzhalterfrage {number}: Leite $f(x) = x^{number + 1}$ ab.",
                    "options": [
                        {
                            "text": f"$f'(x) = {number + 1}x^{number}$",
                            "correct": True,
                            "misconception": "",
                        },
                        {
                            "text": f"$f'(x) = x^{number}$",
                            "correct": False,
                            "misconception": "Der Exponent ist nicht als Faktor nach vorne gezogen.",
                        },
                        {
                            "text": f"$f'(x) = {number + 1}x^{number + 1}$",
                            "correct": False,
                            "misconception": "Der Exponent ist nicht um eins verringert.",
                        },
                        {
                            "text": f"$f'(x) = {number}x^{number + 1}$",
                            "correct": False,
                            "misconception": "Faktor und Exponent sind vertauscht.",
                        },
                    ],
                    "explanation": "Potenzregel: Exponent als Faktor nach vorne, Exponent minus eins.",
                    "source": "Platzhalter",
                }
            )
        return json.dumps({"questions": questions})

    def _text_tasks(self, request: LlmRequest) -> str:
        tasks = [
            {
                "prompt": f"Platzhalteraufgabe {number}: Erkläre die Kettenregel in eigenen Worten.",
                "instruction": "Schreibe zwei bis drei Sätze und nenne ein Beispiel.",
                "word_target": 40,
                "criteria": ["Regel richtig benannt", "Beispiel passt zur Regel"],
            }
            for number in range(1, self._count(request, 3) + 1)
        ]
        return json.dumps({"tasks": tasks})

    def _text_feedback(self, request: LlmRequest) -> str:
        return json.dumps(
            {
                "criteria": [
                    {"name": "Regel richtig benannt", "status": "solid"},
                    {"name": "Beispiel passt zur Regel", "status": "unsure"},
                ],
                "annotations": [{"quote": "", "comment": "Platzhalter. Welche Regel wendest du hier an?"}],
            }
        )

    def _mock_exam(self, request: LlmRequest) -> str:
        return json.dumps(
            {
                "tasks_markdown": (
                    "## Aufgabe 1 (4 Punkte)\n\nLeite ab: $f(x) = (2x + 1)^3$.\n\n"
                    "## Aufgabe 2 (6 Punkte)\n\nBestimme die Extrempunkte von $f(x) = x^3 - 3x$.\n"
                ),
                "solution_markdown": (
                    "## Aufgabe 1\n\n$f'(x) = 6(2x + 1)^2$\n\n"
                    "## Aufgabe 2\n\nHochpunkt $(-1 \\mid 2)$, Tiefpunkt $(1 \\mid -2)$.\n"
                ),
            }
        )

    def _mock_exam_correction(self, request: LlmRequest) -> str:
        return (
            "## Aufgabe 1\n\nPlatzhalter. Mit einem angebundenen Modell steht hier die "
            "Rückmeldung zu deiner Lösung.\n"
        )

    def _connection_test(self, request: LlmRequest) -> str:
        return "OK"
