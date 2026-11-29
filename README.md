# Lernraum

Self-hosted exam preparation workspace for one household. One workspace per school
subject: upload material, read generated topic texts, ask questions about a marked
passage, get quizzed with multiple choice and free text, repeat flashcards, print mock
exams and upload the written solution for correction. The curriculum is stored per
subject as the yardstick for everything the model produces.

The interface is German. Code, API and documentation are English.

The design lives in the Paper file "lernraum design". `docs/design.md` maps its
screens to the implementation.

## Features

| Area | What it does |
| --- | --- |
| Overview | Next exam with countdown, all subjects sorted by exam date |
| Material | Upload photos (camera on tablets) and PDFs. A model reads them, gives them a title, a kind and topics. Unclear readings are asked back. Text can be corrected by hand |
| Specs | Curriculum and exam regulations per subject, uploaded or fetched by link (admin). Topics are derived from them; coverage shows topics without material |
| Topics | Generated topic text with formulas. Mark a passage, ask a question, the answer lands as a numbered margin note and can become a flashcard |
| Quiz | Multiple choice with the misconception behind each wrong answer, "explain in more detail", "similar question". Free text with criteria and annotations, several drafts |
| Flashcards | Created from wrong answers, from questions about a passage and from a marked passage (the model proposes both sides, the learner edits them). Self rating with fixed intervals of 1, 3 and 7 days. Before an exam all cards of its topics return |
| Mock exam | Generated as a print page (print or save as PDF in the browser), written on paper, photographed and uploaded. The model reads and corrects it; the solution is released after the upload |
| Assistant | Free questions about a subject, answered from its material |
| Settings (admin) | Model connection in general and per task, connection test, usage of the week, recent failures, editable base prompt |

## Try it locally

```sh
docker compose -f compose.yaml -f compose.dev.yaml up --build
```

Open http://localhost:8000. The dev override publishes the port, assumes the user
`dev` and fills an empty database with demo subjects. Without a `.env` the
placeholder model answers: every screen works, the content is filler.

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
cp .env.example .env   # set LERNRAUM_ADMIN_USERS and a model connection
docker compose up -d --build
```

`compose.yaml` publishes no port. Attach the service to the network of your proxy
and route to port 8000. Do not expose the container directly: anyone who reaches it
without the proxy can send any user name in the header.

`/api/health` answers without a user so that health checks work. If your proxy
checks health through the protected route, exclude that path from forward auth.

Uploads go up to `LERNRAUM_MAX_UPLOAD_MB` per file (default 25). Raise the body size
limit of the proxy accordingly, for example `client_max_body_size 100m` in nginx.
Model requests can take minutes; the proxy timeout must not be shorter than
`LERNRAUM_LLM_TIMEOUT_SECONDS` for the requests that wait for an answer (questions
about a passage, free text feedback).

## Deploy with Portainer

For a reverse proxy on another host, `compose.portainer.yaml` publishes the port
and accepts requests only from the proxy.

1. Stacks > Add stack > Repository. Repository URL of this repository, reference
   of the branch to deploy, compose path `compose.portainer.yaml`.
2. Environment variables, at least:
   - `LERNRAUM_TRUSTED_PROXIES`: address of the reverse proxy, e.g. `192.168.1.10`.
     The stack does not start without it.
   - `LERNRAUM_ADMIN_USERS`: user names as Authelia sends them.
   - `LERNRAUM_LLM_PROVIDER` and the key of that connection.

   All other variables of `.env.example` work as well; `LERNRAUM_PORT` changes the
   published port (default 8000).
3. Deploy. The first build takes a few minutes.

The data lives in the named volume `<stack name>_data`, the CLI configuration in
`<stack name>_cli-home`. Redeploying keeps both.

Requests from any other address than the proxy get 403, except `/api/health`.
Check the address the app sees in the container log if the proxy gets 403: with
some Docker network setups the source address of published ports is the Docker
gateway instead of the proxy.

## Model connection

The app knows four tasks: read material, explain, generate questions, give
feedback. Each can use its own connection; the settings screen chooses among the
connections configured in the environment.

| Connection | Configuration | Notes |
| --- | --- | --- |
| `fake` | none | Placeholder answers in the expected format. Default |
| `claude_cli` | `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN`, optional `LERNRAUM_CLAUDE_CLI_MODEL` | Claude Code CLI inside the image, one process per request, no tools except reading the files of the request |
| `anthropic` | `LERNRAUM_ANTHROPIC_API_KEY`, `LERNRAUM_ANTHROPIC_MODEL` | Messages API, sends images and PDFs directly |
| `openai_compatible` | `LERNRAUM_OPENAI_BASE_URL`, `LERNRAUM_OPENAI_MODEL`, optional `LERNRAUM_OPENAI_API_KEY` | Any server with the chat completions protocol, e.g. a local inference server. Images as data URLs. PDFs only via their text layer |

Reading photos of handwriting needs a model with vision. With a text-only model,
route "Material einlesen" to another connection.

For an instance that other people use, authenticate with an API key rather than a
personal subscription login; see the Claude Code documentation on authentication.

The adapters for `claude_cli`, `anthropic` and `openai_compatible` are tested for
request construction and response parsing, not against live services. Use
"Verbindung testen" on the settings screen after deployment.

## Prompts

Every model request gets a system prompt made of three parts:

1. The base prompt: role, grounding in material and curriculum, tone, output form.
   It plays the role an `AGENTS.md` plays for a coding agent. The default ships in
   `backend/lernraum/prompt_templates/base.md`. Admins can edit it under
   Einstellungen; the edited text is stored as `data/prompts/base.md` and wins over
   the default. "Auf Standard zurücksetzen" deletes that file.
2. The task prompt, one per task in `backend/lernraum/prompt_templates/tasks/`.
3. The operation prompt in `backend/lernraum/prompt_templates/operations/`. It fixes
   the output format, usually JSON, that the code parses.

Task and operation prompts are part of the code and change with a release. The
prompts are German because they are content for a German-speaking learner.

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `LERNRAUM_DATA_DIR` | `data` (`/data` in the image) | Everything persistent |
| `LERNRAUM_STATIC_DIR` | unset (`/app/static` in the image) | Built frontend |
| `LERNRAUM_USER_HEADER` | `Remote-User` | Header set by the proxy |
| `LERNRAUM_ADMIN_USERS` | empty | Comma separated users who see the settings |
| `LERNRAUM_DEV_USER` | unset | Local development only: user when the header is missing |
| `LERNRAUM_SEED_DEMO` | `false` | Fill an empty database with demo subjects |
| `LERNRAUM_LLM_PROVIDER` | `fake` | Connection used until the settings choose one |
| `LERNRAUM_LLM_TIMEOUT_SECONDS` | `180` | Time limit per model request |
| `LERNRAUM_MAX_UPLOAD_MB` | `25` | Largest upload per file |
| `LERNRAUM_INSTALL_CLAUDE_CLI` | `true` | Compose build argument: include the CLI in the image |
| `LERNRAUM_UID`, `LERNRAUM_GID` | `1000` | Compose only: owner of files in `./data` |

The connection variables are listed in the table above and in `.env.example`.

## Data

Content is stored as files, state in SQLite. Both live in the data directory, so a
backup is a copy of that folder.

```
data/
  lernraum.db                  state: subjects, topics, questions, answers, flashcards, jobs
  settings.json                connection choice from the settings screen
  backups/                     database copies written before migrations
  prompts/base.md              edited base prompt, absent while the default is in use
  subjects/<slug>/
    specs/<id>/                original/ and text.md per curriculum document
    material/<id>/             original/, model/ (prepared images), text.md per upload
    topics/<slug>.md           generated topic texts
    mock-exams/<n>/            tasks.md, solution.md, submission/, correction.md
```

Background work (reading uploads, writing topic texts, preparing questions and mock
exams) runs in a worker thread of the app process, one job at a time, recorded in
the `jobs` table. Jobs interrupted by a restart start again.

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

## Development

```sh
cd backend && ruff check . && ruff format --check . && pytest -q
cd frontend && npm run build
```

`backend/tests/test_flow.py` walks through every feature with the placeholder
model. A GitHub Actions workflow that runs the same checks is kept at
`docs/ci-workflow.yml`. Copy it to `.github/workflows/ci.yml` to enable it.
