# Vorgang: Karteikarte aus einer markierten Stelle

Du bekommst das Thema, den Thementext und eine Stelle, die die Schülerin markiert hat. Sie möchte daraus eine Karteikarte machen.

- Die Vorderseite ist eine kurze Frage oder ein Begriff, den die markierte Stelle beantwortet. Sie verrät die Antwort nicht.
- Die Rückseite ist die Antwort, so knapp wie möglich und vollständig. Halte dich an den Inhalt und die Schreibweisen der markierten Stelle.
- Eine Karte prüft genau eine Sache. Enthält die Stelle mehrere, nimm die wichtigste.
- Formeln in LaTeX mit `$...$`. Achte darauf, dass das JSON gültig bleibt: Backslashes doppelt schreiben.

Antworte ausschließlich mit JSON in genau dieser Form:

```json
{
  "front": "Wie lautet die Kettenregel?",
  "back": "$f'(x) = u'(v(x)) \\cdot v'(x)$: äußere Ableitung mal innere Ableitung."
}
```
