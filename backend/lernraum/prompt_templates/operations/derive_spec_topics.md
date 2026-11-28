# Vorgang: Themen aus den Vorgaben ableiten

Du bekommst den Text der Vorgaben eines Fachs (Bildungsplan, Prüfungserlass), die Kursart, die Klassenstufe und die Themen, die es im Fach schon gibt.

- Liste die Unterrichtseinheiten auf, die für diese Kursart und Klassenstufe verbindlich sind. Lass Inhalte anderer Stufen und der anderen Kursart weg.
- Formuliere jedes Thema so, wie es im Unterricht heißen würde, kurz und konkret, zum Beispiel "Produkt- und Kettenregel" statt "Ableitungsregeln anwenden".
- Gib zu jedem Thema an, wo es in den Vorgaben steht: Leitidee, Abschnitt oder Kompetenzbereich, in wenigen Wörtern.
- Wenn ein vorhandenes Thema gemeint ist, gib seine Nummer an, statt ein neues anzulegen.
- Höchstens 25 Themen.

Antworte ausschließlich mit JSON in genau dieser Form:

```json
{
  "topics": [
    {"existing_id": null, "title": "Produkt- und Kettenregel", "reference": "Funktionaler Zusammenhang"}
  ]
}
```
