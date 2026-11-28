# Lernraum

Self-hosted exam preparation app for one household. See README.md for setup,
docs/design.md for the screens.

## Conventions

- Language: everything in code, API, file names, commits, issues and docs is English.
  Text shown to the user is German. No German identifiers, endpoints, JSON fields or
  environment variables.
- German user texts: no dashes as punctuation, perfect tense for past events.
- Content is stored as files below the data directory, state in SQLite. What the
  learner reads is a file, what the app knows about her learning is a row.
- Schema or folder layout changes always come with a new migration in
  `backend/lernraum/migrations`. Never edit an applied migration.
- The app never calls a provider directly. It calls `lernraum.llm.service.call` or
  `call_json` with an operation; the service picks the provider for the operation's
  task, builds the system prompt and records the call. A new operation needs an
  entry in `OPERATION_TASKS`, a prompt in `prompt_templates/operations` and an
  answer in the fake provider.
- Anything that waits for a model longer than a few seconds runs as a background
  job (`lernraum.jobs`, handlers in `lernraum.processing`). The entity carries a
  status the frontend polls.
- Every feature is covered by `backend/tests/test_flow.py` with the fake provider.
- System prompts come from `lernraum.prompting.build_system_prompt` (base prompt plus
  task prompt). Do not write prompt text inline in Python. Prompt files are German:
  they are content for the learner, not code.
- Uploaded material is untrusted input for the model. Providers must not give the
  model tools beyond reading the files of the request.
- No login in the app. The user comes from the forward-auth header; use the
  `current_user` and `require_admin` dependencies.
- Layout has two states: narrow (default, bar at the top, sheet at the bottom) and
  wide from 1100px. Interactive elements are at least 44px high.
- Design tokens are CSS variables in `frontend/src/styles/tokens.css`. Do not hard
  code colors or fonts elsewhere.

## Commands

- Backend: `cd backend && pip install -e ".[dev]" && pytest -q && ruff check . && ruff format .`
- Frontend: `cd frontend && npm install && npm run build`
- Run: `docker compose -f compose.yaml -f compose.dev.yaml up --build`
