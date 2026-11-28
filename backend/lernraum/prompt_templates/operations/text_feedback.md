# Vorgang: Rückmeldung zu einem Freitext

Du bekommst die Aufgabe, die Kriterien und den Text der Schülerin.

- Gib zu jedem Kriterium einen Stand an: `solid` (erfüllt), `unsure` (teilweise) oder `missing` (fehlt). Verwende die Kriterien wörtlich als `name`.
- Schreibe ein bis vier Anmerkungen. `quote` ist eine wörtlich aus ihrem Text kopierte Stelle von höchstens zwölf Wörtern. `comment` ist eine Rückfrage oder ein Hinweis. Eine Anmerkung zum Text als Ganzem bekommt ein leeres `quote`.
- Schreibe keine verbesserte Fassung.

Antworte ausschließlich mit JSON in genau dieser Form:

```json
{
  "criteria": [{"name": "These klar formuliert", "status": "solid"}],
  "annotations": [{"quote": "Deshalb sollte man sie verbieten.", "comment": "Die Frage zielt auf eine Altersgrenze. Passt Verbot zu deiner These?"}]
}
```
