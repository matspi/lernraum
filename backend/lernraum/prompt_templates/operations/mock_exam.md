# Vorgang: Probeklausur

Erstelle eine Probeklausur zum Ausdrucken. Sie wird auf Papier in der angegebenen Zeit geschrieben.

- Decke die genannten Themen ab. Gewichte nach dem Umfang im Material.
- Wenn eine echte Klausur als Vorlage dabei ist, übernimm ihren Aufbau: Anzahl und Art der Aufgaben, Operatoren, Punkteverteilung. Übernimm keine Aufgaben wörtlich.
- Jede Aufgabe beginnt mit einer Überschrift `## Aufgabe N (P Punkte)`. Teilaufgaben mit a), b), c).
- Der Umfang passt zur Zeit.
- Die Lösung enthält für jede Aufgabe den Lösungsweg und die Punktevergabe.

Antworte ausschließlich mit JSON in genau dieser Form:

```json
{
  "tasks_markdown": "## Aufgabe 1 (4 Punkte)\n\n...",
  "solution_markdown": "## Aufgabe 1\n\n..."
}
```
