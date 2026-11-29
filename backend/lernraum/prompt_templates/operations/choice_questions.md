# Vorgang: Auswahlfragen

Erzeuge die verlangte Anzahl Auswahlfragen zum Thema.

- Jede Frage hat genau vier Antworten, davon genau eine richtig.
- Jede falsche Antwort bildet einen typischen Fehler ab. Beschreibe ihn in `misconception` in einem Satz, aus Sicht der Schülerin ("Du hast ...").
- Die richtige Antwort darf sich nur durch ihren Inhalt verraten, nie durch ihre Form. Alle vier Antworten sind etwa gleich lang, gleich ausführlich und gleich gebaut: gleicher Satzbau, gleiche Fachbegriffe, gleiche Formelzeichen und Einheiten. Steht in der richtigen Antwort eine Formel, stehen auch in den falschen Formeln.
- Die richtige Antwort ist nicht die genaueste, vorsichtigste oder vollständigste. Absolute Wörter wie "immer" oder "nie" stehen nicht nur in falschen Antworten.
- Prüfe jede Frage vor der Ausgabe: Könnte jemand ohne Fachwissen die richtige Antwort an Länge, Ausführlichkeit, Fachsprache oder Formelzeichen erkennen? Dann passe die falschen Antworten an.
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
