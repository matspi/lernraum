# Design

Source of truth is the Paper file "lernraum design". This page maps its artboards to
the implementation.

## Visual direction

Highlighter on white paper: heavy black type, color only as a marker stroke behind
what matters. Each subject has one marker color. Yellow is the primary accent; green,
yellow and pink also mean "solid", "unsure" and "open". Tokens are in
`frontend/src/styles/tokens.css`.

## Screens

| Artboard | Purpose | Implementation |
| --- | --- | --- |
| 1 Fächer | Start page: next exam, all subjects | `SubjectsPage`, done |
| 2 Fach-Workspace | Tab "Vorbereitung": exam topics, upload, assistant | `SubjectPage`, shell only |
| 3 Thema lesen und nachfragen | Topic text, mark a passage, ask, answer as margin note | `ReadingDemoPage`, static test page |
| 4 Abfragen | Multiple choice in focus mode | open |
| 5 Abfragen Freitext | Free text with criteria and annotations | open |
| 6 Fach einrichten | Subject settings, curriculum as yardstick, coverage | open |
| 7 Material | Tab "Material": list, filter, check unclear readings | open |
| 8 Üben | Tab "Üben": continue, by topic, mock exam PDF, flashcards due | open |
| 9 Einstellungen Modell | Model connection per task and base prompt, admin only | `SettingsPage`: status and base prompt editor done, switching the connection open. The base prompt section is not in the Paper file yet |
| 10 Karteikarten | Flashcard run with self rating | open |
| 2T, 3T | Tablet variants of 2 and 3 | narrow layout of the same components |

## Decisions

- The curriculum is not a screen to read. It is stored per subject and used for
  topics, explanations and questions. It becomes visible only as coverage: topics in
  the curriculum without material.
- Uploaded handwriting is never trusted silently. Unclear readings are asked back
  (screen 7), because everything else builds on the extracted text.
- Feedback on free text gives hints and criteria, it does not rewrite the text and
  gives no grade.
- Mock exams are generated as PDF, written on paper, and uploaded for correction.
  The solution is released after the upload.
- Flashcards are created from wrong answers and from questions about a passage.
  Fixed intervals (1, 3, 7 days); all cards of the exam topics return before the exam.
- One base prompt for the whole instance, editable by admins, plus a fixed prompt per
  task. Subject-specific additions are not planned yet.
- Tablet: the secondary column becomes a sheet at the bottom. The prompt field for a
  marked passage sits below the paragraph, because the system selection toolbar
  appears above the selection and cannot be turned off reliably.
