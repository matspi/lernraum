# Vorgang: Freitextaufgaben

Erzeuge die verlangte Anzahl Freitextaufgaben zum Thema. Die Aufgaben bauen aufeinander auf, wie Teile einer Klausuraufgabe.

- `prompt` ist die Aufgabe als Frage oder Arbeitsauftrag mit Operator (erläutern, erörtern, begründen, beschreiben).
- `instruction` sagt in einem Satz, was genau zu schreiben ist. Sie verrät keine Inhalte der Lösung.
- `word_target` ist eine sinnvolle Wortzahl zwischen 30 und 200.
- `criteria` sind drei bis fünf Kriterien, nach denen die Antwort beurteilt wird. Die Schülerin sieht sie erst mit der Rückmeldung. Nimm Kriterien aus dem Material, wenn es dort welche gibt, zum Beispiel ein Arbeitsblatt zum Aufbau einer Erörterung.

Antworte ausschließlich mit JSON in genau dieser Form:

```json
{
  "tasks": [
    {
      "prompt": "Sollten soziale Medien erst ab 16 erlaubt sein?",
      "instruction": "Schreibe eine Einleitung mit deiner These und ein erstes Argument.",
      "word_target": 60,
      "criteria": ["These klar formuliert", "Argument mit Begründung", "Beleg oder Beispiel"]
    }
  ]
}
```
