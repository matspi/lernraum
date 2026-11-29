# Design

Source of truth is the Paper file "lernraum design". This page maps its artboards to
the implementation.

## Visual direction

Highlighter on white paper: heavy black type, color only as a marker stroke behind
what matters. Each subject has one marker color: one of the five marker tokens or a
free color picked with the native color input (stored as `#rrggbb`, set inline as
`--marker`). Yellow is the primary accent; green,
yellow and pink also mean "solid", "unsure" and "open". Tokens are in
`frontend/src/styles/tokens.css`.

## Screens

| Artboard | Purpose | Implementation |
| --- | --- | --- |
| 1 Fächer | Start page: next exam, all subjects | `SubjectsPage` |
| 2 Fach-Workspace | Tab "Vorbereitung": exam topics, upload, assistant | `SubjectPage`, `subject/PrepareTab` |
| 3 Thema lesen und nachfragen | Topic text, mark a passage, ask, answer as margin note | `TopicPage` |
| 4 Abfragen | Multiple choice in focus mode | `QuizPage`, `ChoiceItem` |
| 5 Abfragen Freitext | Free text with criteria and annotations | `QuizPage`, `TextItem` |
| 6 Fach einrichten | Subject settings, specs as yardstick, exams and their topics, coverage | `SubjectSettingsPage` |
| 7 Material | Tab "Material": list, filter, check unclear readings | `subject/MaterialTab` |
| 8 Üben | Tab "Üben": continue, by topic, mock exam, flashcards due | `subject/PracticeTab`, `MockExamPage` |
| 9 Einstellungen Modell | Connection per task, test, usage, base prompt; admin only | `SettingsPage`. The base prompt section is not in the Paper file |
| 10 Karteikarten | Flashcard run with self rating | `FlashcardsPage` |
| 2T, 3T | Tablet variants of 2 and 3 | narrow layout of the same components |

Not in the Paper file: the mock exam page (print, upload, correction) and its print
view `MockExamPrintPage`.

## Decisions

- The curriculum is not a screen to read. It is stored per subject and used for
  topics, explanations and questions. It becomes visible only as coverage: topics in
  the curriculum without material.
- Uploaded handwriting is never trusted silently. Unclear readings are marked by the
  model as `[[unsicher: read | alternative]]` and asked back (screen 7), because
  everything else builds on the extracted text.
- A PDF with a usable text layer is read without a model.
- Several photos uploaded together are one material (pages of one notebook entry).
  Each PDF is a material of its own.
- Topic texts are written when a topic is first opened and rewritten when material of
  the topic changes.
- Topic status comes from the last multiple choice quiz: 80 percent or more "sitzt",
  50 percent or more "unsicher", below that "sitzt nicht". Without material "offen",
  with material but not practiced "neu".
- Feedback on free text gives hints and criteria, it does not rewrite the text and
  gives no grade.
- Mock exams are a print page, not a server-side PDF: the browser prints or saves as
  PDF and renders the formulas. Written on paper, uploaded for correction. The
  solution is released after the upload.
- Flashcards are created from wrong answers automatically, from questions about a
  passage on request, and from a marked passage ("Karteikarte erstellen"): the model
  proposes front and back, the learner edits and saves them. Nothing is stored before
  she saves. Fixed intervals (1, 3, 7 days); all cards of the exam topics
  return in the last two days before the exam.
- One base prompt for the whole instance, editable by admins, plus a fixed prompt per
  task and per operation. Subject-specific additions are not planned yet.
- Tablet: the secondary column becomes a sheet at the bottom. The prompt field for a
  marked passage sits below the paragraph, because the system selection toolbar
  appears above the selection and cannot be turned off reliably.
