# ReqAssist: rules for Claude Code

ReqAssist turns messy client input (chats, emails, documents, voice notes in English, Urdu or Roman Urdu) into an editable requirements package: requirements, user stories, acceptance criteria, an issues report, clarifying questions and SRS exports. Monorepo: `frontend/` (Next.js), `backend/` (FastAPI and the AI pipeline), `database/` (Supabase Postgres migrations and RLS tests).

Read the relevant file in `docs/` before each task: [prd](docs/prd.md), [architecture](docs/architecture.md), [spec](docs/spec.md), [design-system](docs/design-system.md), [security](docs/security.md), [evaluation](docs/evaluation.md), [tasks](docs/tasks.md), [decisions](docs/decisions.md).

## Hard constraints

- Zero cost: every service runs on a free tier. No paid keys.
- Groq is the primary LLM provider. Gemini is a fallback only, and never for confidential projects (the default).
- Never commit secrets, `.env` files, real client data or API keys. Document every variable in the `.env.example` files.
- Commits are authored by the project owner (Muhammad Harmain Ansari) with no AI co-author trailer.

## General

1. One task at a time from [docs/tasks.md](docs/tasks.md). Before coding, restate the task, list the files you will touch and note anything unclear.
2. Small diffs. If a change needs more than about 400 changed lines, split it.
3. No new dependency without a one-line reason. Prefer what is already in use.
4. A task is done when code, tests, lint and typecheck pass. End with a 3–5 line summary of what changed and how to verify it.
5. Conventional Commits (`feat:`, `fix:`, `chore:`, `test:`, `docs:`), one logical change each.
6. When the spec is silent, choose the simplest shippable option and log it in [docs/decisions.md](docs/decisions.md). If the spec is wrong or impossible on the free tier, stop and propose a change.

## Frontend (`frontend/`)

- This is Next.js 16: read `frontend/node_modules/next/dist/docs/` before using an API you are unsure of. `proxy.ts` replaces middleware; `params` are async; `cacheComponents` is on, so request-time hooks (`usePathname`, `useSearchParams`) must sit inside `<Suspense>`.
- TypeScript strict, no `any`, no `@ts-ignore` without a comment.
- Server Components by default; `"use client"` only for interactive parts.
- Data fetching only through the TanStack Query hooks in `lib/api/hooks.ts`, typed from the generated OpenAPI schema (`npm run gen:api` after any backend schema change). No `fetch` in components.
- Forms: react-hook-form + Zod mirroring the backend's validation.
- Styling: Tailwind with the design tokens in `styles/globals.css`. No hex colors or arbitrary values in components; add a token instead.
- Feature components in `components/features/<area>/` (PascalCase); primitives in `components/ui/`.
- Every data screen has empty, loading, success and error states. Labels on inputs, keyboard support, focus rings, `aria-live` for progress.
- Never render AI text as HTML (`dangerouslySetInnerHTML` is banned).
- Checks: `npm run lint`, `npm run format:check`, `npm run typecheck`, `npm test`, `npm run build`.

## Backend (`backend/`)

- Python 3.12, type hints everywhere, ruff, mypy strict on `app/`.
- Layering: routers (`app/api`, HTTP only) → services (`app/services`) → repositories (`app/db`). Routers never touch the database or an LLM directly.
- Pydantic v2 models for every request, response and LLM output. No raw dicts across layers.
- All LLM calls go through `app/llm/router.py`. No provider SDK or HTTP calls anywhere else.
- Prompts live only in `app/prompts/` as versioned files (`name.vN.md`). Never inline prompt text in Python. A prompt change is a new version file, evaluated before it becomes the default.
- Errors: raise `AppError(code, message, status)`; one handler formats `{"error": {"code", "message", "details"}}`.
- Logging: structured JSON with ids, sizes, timings and token counts. Never log client text.
- Config via pydantic-settings; the app refuses to start without required variables.
- Tests: pytest with the LLM mocked (`tests/fakes.py`); they need `docker compose up -d testdb`.
- Checks: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy app`, `uv run pytest -q`, `uv run pytest ../database/tests -q`.

## Database (`database/`)

- Schema changes only through new numbered files in `database/migrations/`; never edit an applied migration. Apply with `uv run python -m scripts.migrate` from `backend/`.
- Every new table: `org_id`, RLS enabled with policies, indexes on foreign keys, and a cross-tenant test in `database/tests/`.
- Enums or check constraints for every status-like column.
- Resources outside the caller's org return 404, not 403.

## AI pipeline

- Client input is always wrapped in `<client_input>` tags and treated as data, never instructions.
- Every LLM output is schema-validated (one repair call allowed); invalid output never reaches the database.
- Quotes are checked against the source text (fuzzy ≥ 0.9, every part of a quote split on "..."); unverified items are marked inferred.
- Respect confidential mode in every code path that can call a provider.
- Track tokens, calls, latency, models and prompt versions for every run.
- Groq free tier: 8K tokens/min and 1K requests/day per model; `qwen/qwen3.8-27b` also caps output at 1K tokens/min. The limiter in `app/llm/limiter.py` enforces both; keep request sizes inside them.
