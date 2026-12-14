# ReqAssist

ReqAssist is an AI requirements assistant for software houses. It takes messy client input (WhatsApp chats, emails, meeting notes, PDF/DOCX/TXT briefs and voice notes, in English, Urdu or Roman Urdu) and turns it into an editable requirements package:

- functional and non-functional requirements with MoSCoW priority and a verified source quote
- user stories with Given/When/Then acceptance criteria
- an ambiguity, gaps and conflicts report, plus clarifying questions for the client
- SRS exports as PDF, DOCX and Markdown, a Jira/Trello CSV, and raw JSON

**Live:** https://reqassist.vercel.app (API: https://reqassist-api.onrender.com/health)

Every service runs on a free tier. Groq is the primary LLM provider. Gemini is an optional fallback and is never used for confidential projects; projects are confidential by default.

| Part | Tech | Folder |
| --- | --- | --- |
| Web app | Next.js 16 (App Router), React 19, TypeScript, Tailwind v4, TanStack Query | [frontend/](frontend/) |
| API and AI pipeline | FastAPI, Python 3.12, psycopg 3, Pydantic v2, Groq (LLMs + Whisper) | [backend/](backend/) |
| Database, auth, files | Supabase Postgres with row-level security, Supabase Auth, Storage | [database/](database/) |

Read [docs/architecture.md](docs/architecture.md) for how the parts fit together, and [CLAUDE.md](CLAUDE.md) for the coding rules.

## Prerequisites

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Node.js 24 and npm
- Docker Desktop (only for the throwaway test database and for building the backend image)
- A free [Supabase](https://supabase.com) project and a free [Groq](https://console.groq.com/keys) API key

## Local setup

### 1. Supabase

1. Create a project. Under **Authentication → URL Configuration**, set the Site URL to `http://localhost:3000` and add `http://localhost:3000/auth/callback` to the redirect URLs.
2. Apply the migrations in order. Either paste each file from [database/migrations/](database/migrations/) into the SQL editor, or run:

   ```bash
   cd backend
   uv run python -m scripts.migrate     # uses DATABASE_URL from backend/.env
   ```

   This creates the tables, the RLS policies, the sign-up trigger (profile, personal org and owner membership) and the private `sources` storage bucket.

### 2. Environment variables

Copy the examples and fill them in. Never commit the real files; both are gitignored.

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

| Variable | Where | What it is |
| --- | --- | --- |
| `SUPABASE_URL` | backend | Project URL (Project Settings → Data API) |
| `SUPABASE_SERVICE_ROLE_KEY` | backend | `service_role` or `sb_secret_…` key. Server only. |
| `SUPABASE_JWT_SECRET` | backend | Optional. Only for projects still on the legacy HS256 secret; otherwise tokens are checked against the JWKS. |
| `DATABASE_URL` | backend | Session pooler URI (Connect → Session pooler, port 5432). URL-encode special characters in the password (`$` → `%24`, `+` → `%2B`, `@` → `%40`). |
| `GROQ_API_KEY` | backend | Groq API key |
| `GEMINI_API_KEY` | backend | Optional fallback for non-confidential projects. Empty disables it. |
| `FRONTEND_ORIGINS` | backend | CORS allow-list, comma separated |
| `DAILY_ANALYSIS_LIMIT` | backend | Analyses per user per day (default 5) |
| `NEXT_PUBLIC_SUPABASE_URL` | frontend | Same project URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | frontend | `anon` or `sb_publishable_…` key (public) |
| `NEXT_PUBLIC_API_URL` | frontend | Backend URL, `http://localhost:8000` locally |

[backend/.env.example](backend/.env.example) documents the remaining, optional settings (model chains, limits, storage backend).

### 3. Run it

```bash
# Terminal 1: API on http://localhost:8000 (OpenAPI docs at /docs)
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000

# Terminal 2: web app on http://localhost:3000
cd frontend
npm install
npm run dev
```

Open http://localhost:3000, sign up, create a project, paste a client chat into **Sources** and click **Analyze**.

On Linux or macOS, `make dev` prints these steps. On Windows, use `./scripts/dev.ps1 <target>` with the same target names (see [Makefile](Makefile)).

> PDF export uses WeasyPrint, which needs the Pango libraries. They are in the Docker image but not on native Windows, where the API answers PDF requests with a clear 503 and the other formats keep working. Run the backend in Docker (`docker compose up --build backend`) to get PDF locally.

## Tests and checks

```bash
docker compose up -d testdb          # throwaway Postgres on port 54329

cd backend
uv run ruff check . && uv run ruff format --check .
uv run mypy app                      # strict
uv run pytest -q                     # API + pipeline tests, LLM mocked
uv run pytest ../database/tests -q   # RLS cross-tenant tests

cd ../frontend
npm run lint && npm run format:check
npm run typecheck
npm test
npm run build
```

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs all of the above plus `pip-audit` and `npm audit` on every push and pull request.

`uv run python -m eval.smoke_pipeline` runs the real pipeline on a sample Roman Urdu brief against Groq and prints timings. It uses your Groq quota.

## Deploy (free tier)

**Backend on Render** (Docker, free plan, defined in [render.yaml](render.yaml))

1. Render dashboard → **New → Blueprint** → connect this repo. Render reads `render.yaml`.
2. Fill in the values it asks for: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `DATABASE_URL`, `GROQ_API_KEY`, and `FRONTEND_ORIGINS` (use `http://localhost:3000` until the Vercel URL exists, then change it).
3. Render builds the Docker image and checks `/health`. Later pushes to `main` redeploy after CI passes.

**Frontend on Vercel**

1. Import the repo and set the root directory to `frontend`.
2. Set `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` and `NEXT_PUBLIC_API_URL=https://<your-api>.onrender.com`.

**Supabase**: add the Vercel URL as the Site URL and `https://<your-app>.vercel.app/auth/callback` as a redirect URL. For Google sign-in, enable the Google provider with your own OAuth client.

Render's free plan sleeps after 15 minutes idle, so the first request after a pause takes about a minute. A free uptime pinger on `/health` keeps it awake during a demo.

## Project docs

| File | Contents |
| --- | --- |
| [docs/prd.md](docs/prd.md) | Problem, users, MVP scope, success criteria |
| [docs/architecture.md](docs/architecture.md) | System diagram, request flow, AI pipeline, LLM routing, free-tier budget |
| [docs/spec.md](docs/spec.md) | Data model, API, pipeline stages, prompts, exports |
| [docs/design-system.md](docs/design-system.md) | Tokens, type scale, components, UI states |
| [docs/security.md](docs/security.md) | STRIDE threat model, controls, test evidence, data flow |
| [docs/evaluation.md](docs/evaluation.md) | Evaluation plan, targets and results |
| [docs/tasks.md](docs/tasks.md) | Build plan with status |
| [docs/decisions.md](docs/decisions.md) | Decisions and changes to the original spec, plus the changelog |

## Disclosure

ReqAssist is an API-based GenAI application built as a multi-stage prompt pipeline (no RAG) on hosted models (Groq: gpt-oss, Qwen and Whisper). No model was trained or fine-tuned.
