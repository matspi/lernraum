# Lernraum

Self-hosted exam preparation workspace for one household. One workspace per school
subject: upload material, read generated topic texts, ask questions about a marked
passage, get quizzed, repeat flashcards, print mock exams. The curriculum is stored
per subject as the yardstick for everything the model produces.

The interface is German. Code, API and documentation are English.

## Status

This is the scaffold. It runs, but most features are not built yet.

| Works | Not built yet |
| --- | --- |
| Subjects overview with exam countdown | Material upload and reading of photos |
| Create subjects and exam dates | Topic texts, questions about a passage with a model |
| Subject workspace shell with tabs | Quiz, free text, flashcards, mock exams |
| Wide and narrow (tablet) layout | Subject settings, curriculum import |
| Forward auth via header, admin list | Switching the model connection in the interface |
| Migrations with backup | Claude CLI inside the image |
| Base prompt, editable in the settings (admin) | |
| Test page for mark-and-ask on touch devices | |

The design lives in the Paper file "lernraum design". `docs/design.md` maps its
screens to the implementation.

## Try it locally

```sh
docker compose -f compose.yaml -f compose.dev.yaml up --build
```

Open http://localhost:8000. The dev override publishes the port, assumes the user
`dev` and fills an empty database with demo subjects. The test page for text
selection is at `/demo/reading`; open it from a tablet in the same network.

Without Docker:

```sh
# Terminal 1: API on port 8000
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
LERNRAUM_DEV_USER=dev LERNRAUM_ADMIN_USERS=dev LERNRAUM_SEED_DEMO=true \
  uvicorn lernraum.main:create_app --factory --reload

# Terminal 2: frontend on port 5173, proxies /api to port 8000
cd frontend
npm install
npm run dev
```

## Deploy behind Authelia

The app has no login and no account management. It expects a reverse proxy that
authenticates every request with Authelia (forward auth) and passes the user name
in the `Remote-User` header.

```sh
cp .env.example .env   # set LERNRAUM_ADMIN_USERS
docker compose up -d --build
```

`compose.yaml` publishes no port. Attach the service to the network of your proxy
and route to port 8000. Do not expose the container directly: anyone who reaches it
without the proxy can send any user name in the header.

`/api/health` answers without a user so that health checks work. If your proxy
checks health through the protected route, exclude that path from forward auth.

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `LERNRAUM_DATA_DIR` | `data` (`/data` in the image) | Everything persistent |
| `LERNRAUM_STATIC_DIR` | unset (`/app/static` in the image) | Built frontend |
| `LERNRAUM_USER_HEADER` | `Remote-User` | Header set by the proxy |
| `LERNRAUM_ADMIN_USERS` | empty | Comma separated users who see administration screens |
| `LERNRAUM_DEV_USER` | unset | Local development only: user when the header is missing |
| `LERNRAUM_SEED_DEMO` | `false` | Fill an empty database with demo subjects |
| `LERNRAUM_LLM_PROVIDER` | `fake` | `fake` or `claude_cli` |
| `LERNRAUM_LLM_TIMEOUT_SECONDS` | `120` | Time limit per model request |
| `LERNRAUM_CLAUDE_CLI_COMMAND` | `claude` | Binary of the Claude Code CLI |
| `LERNRAUM_CLAUDE_CLI_MODEL` | unset | Model passed to the CLI, default of the CLI otherwise |
| `LERNRAUM_UID`, `LERNRAUM_GID` | `1000` | Compose only: owner of files in `./data` |

## Data

Content is stored as files, state in SQLite. Both live in the data directory, so a
backup is a copy of that folder.

```
data/
  lernraum.db                  state: subjects, exam dates, later answers and flashcards
  backups/                     database copies written before migrations
  prompts/base.md              edited base prompt, absent while the default is in use
  subjects/<slug>/
    specs/                     curriculum and exam regulations
    material/<upload>/         original/ and text.md per upload
    topics/                    generated topic texts as Markdown
    mock-exams/                generated mock exams and uploaded submissions
```

## Migrations

Schema and folder layout will change. Migrations are forward-only files in
`backend/lernraum/migrations`, applied in file name order when the app starts.

- `NNN_name.sql`: plain SQL, executed in one transaction.
- `NNN_name.py`: a module with `upgrade(conn, data_dir)`, for changes that also move
  or rewrite files below the data directory.

Rules:

1. Never edit a migration that has been applied anywhere. Add a new one.
2. Each migration runs in a transaction. If it fails, nothing of it is kept and the
   app does not start.
3. Before pending migrations run on an existing database, a copy is written to
   `data/backups/lernraum-before-<version>.db`. File changes made by a Python
   migration are not covered by that copy; back up the folder before upgrading.
4. A database that contains migrations unknown to the running code is refused, so
   an older image cannot run against newer data.

## Model connection

The app only knows four tasks: read material, explain, generate questions, give
feedback. Adapters behind `lernraum.llm.LlmProvider` answer them.

- `fake`: deterministic placeholder, calls no model. Default.
- `claude_cli`: runs the Claude Code CLI non-interactively, one process per request,
  with all tools disabled except reading the files of the request. The adapter is
  tested for command construction and output parsing, not against a live CLI. The
  image does not contain the CLI yet.

For an instance that other people use, authenticate with an API key rather than a
personal subscription login; see the Claude Code documentation on authentication.

## Prompts

Every model request gets a system prompt made of two parts:

1. The base prompt: role, grounding in material and curriculum, tone, output form.
   It plays the role an `AGENTS.md` plays for a coding agent. The default ships in
   `backend/lernraum/prompt_templates/base.md`. Admins can edit it under
   Einstellungen; the edited text is stored as `data/prompts/base.md` and wins over
   the default. "Auf Standard zurücksetzen" deletes that file.
2. The task prompt, one per task in `backend/lernraum/prompt_templates/tasks/`. These
   are part of the code and change with a release.

The prompts are German because they are content for a German-speaking learner.
`lernraum.prompting.build_system_prompt` assembles them.

## Development

```sh
cd backend && ruff check . && ruff format --check . && pytest -q
cd frontend && npm run build
```

A GitHub Actions workflow that runs the same checks is kept at
`docs/ci-workflow.yml`. Copy it to `.github/workflows/ci.yml` to enable it.
