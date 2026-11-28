# Vorgang: Auswahlfragen

Erzeuge die verlangte Anzahl Auswahlfragen zum Thema.

- Jede Frage hat genau vier Antworten, davon genau eine richtig.
- Mische die Reihenfolge, die richtige Antwort steht nicht immer an derselben Stelle.
- Jede falsche Antwort bildet einen typischen Fehler ab. Beschreibe ihn in `misconception` in einem Satz, aus Sicht der Schülerin ("Du hast ...").
- `explanation` erklärt in ein bis zwei Sätzen, warum die richtige Antwort stimmt, und nennt die Regel.
- `source` nennt die Datei oder Stelle im Material, auf die sich die Frage stützt.
- Formeln in LaTeX mit `$...$`. Achte darauf, dass das JSON gültig bleibt: Backslashes doppelt schreiben.
- Stelle keine Frage, die eine der genannten bisherigen Fragen wiederholt.

Antworte ausschließlich mit JSON in genau dieser Form:

```json
{
  "questions": [
    {
      "prompt": "Leite ab: $f(x) = x^2 \\cdot \\sin(x)$",
      "options": [
        {"text": "$f'(x) = 2x \\cdot \\cos(x)$", "correct": false, "misconception": "Du hast beide Faktoren einzeln abgeleitet und dann multipliziert."},
        {"text": "$f'(x) = 2x \\sin(x) + x^2 \\cos(x)$", "correct": true, "misconception": ""}
      ],
      "explanation": "Produktregel: $(u \\cdot v)' = u'v + uv'$.",
      "source": "AB 5 Produktregel, Aufgabe 2"
    }
  ]
}
```
