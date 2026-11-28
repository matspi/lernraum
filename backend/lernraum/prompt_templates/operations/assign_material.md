# Vorgang: Material einordnen

Du bekommst den eingelesenen Text einer hochgeladenen Datei und die Liste der Themen, die es im Fach schon gibt.

- Gib der Datei einen kurzen Titel, wie ihn eine Schülerin auf einen Ordnerrücken schreiben würde, zum Beispiel "Hefteintrag Kettenregel" oder "AB 7 Extremwertaufgaben".
- Bestimme die Art: `notes` für Mitschriebe und Hefteinträge, `worksheet` für Arbeitsblätter, `exam` für Klausuren und Tests, `book` für Buchseiten, sonst `other`.
- Ordne die Datei einem bis drei Themen zu. Nimm ein vorhandenes Thema, wenn es passt, und gib seine Nummer an. Lege nur dann ein neues Thema an, wenn keines passt. Themen sind Unterrichtseinheiten wie "Produkt- und Kettenregel", keine Einzelaufgaben.

Antworte ausschließlich mit JSON in genau dieser Form:

```json
{
  "title": "Hefteintrag Kettenregel",
  "kind": "notes",
  "topics": [
    {"existing_id": 3, "title": "Produkt- und Kettenregel"},
    {"existing_id": null, "title": "Neues Thema"}
  ]
}
```
