# Build plan

36 tasks in 5 phases. Each task is one session and ends with its verification passing. Status: ✅ done · 🟡 partly done (see note) · ⬜ not started.

## Phase 0: Setup

| ID | Task | Verify | Status |
| --- | --- | --- | --- |
| 0.1 | Repo and tooling: monorepo, CLAUDE.md, docs/, README, .gitignore, .env.example files, Makefile | Fresh clone + `make dev` prints run instructions | ✅ (`scripts/dev.ps1` on Windows) |
| 0.2 | Frontend scaffold: Next.js + TS strict + Tailwind, tokens in globals.css, Geist, token preview page | `/dev/tokens` shows every token and variant | ✅ |
| 0.3 | Backend scaffold: app factory, settings, JSON logging, error handler, `/health`, Dockerfile, pytest | `docker run` serves `/health`; tests pass | ✅ image built and serving on Render |
| 0.4 | Supabase project and migrations 0001–0003, sign-up trigger | Migrations apply cleanly; RLS tests prove isolation | ✅ applied to the live project 2026-12-08 |
| 0.5 | CI: lint, typecheck, tests, pip-audit, npm audit for both apps | Green checks on GitHub | ✅ |
| 0.6 | First deploy: Vercel + Render, env vars, CORS locked | Production frontend calls production `/health` | ✅ 2026-12-14: https://reqassist.vercel.app → https://reqassist-api.onrender.com |

## Phase 1: Accounts, projects and sources

| ID | Task | Verify | Status |
| --- | --- | --- | --- |
| 1.1 | Auth UI: sign up, sign in, Google, sign out, protected routes, session refresh | US-01; Playwright sign-up test | 🟡 built and tested by hand; the Playwright test is pending |
| 1.2 | Backend auth: JWKS verification, `current_member`, `/me` | Tampered and expired tokens → 401 | ✅ (also checked live with a real ES256 token) |
| 1.3 | Projects API with org scoping and audit log | API tests incl. cross-tenant 404 | ✅ |
| 1.4 | Projects UI: shell, list, dialogs, delete with type-to-confirm, four states | US-03 | ✅ |
| 1.5 | Text sources with counter and WhatsApp cleanup | US-05 | ✅ |
| 1.6 | Document sources: magic bytes, caps, Storage, extraction, scanned-PDF detection | US-06; oversize and bomb tests | ✅ |
| 1.7 | Voice sources: Whisper, editable transcript, language badge | US-07 with a real Roman Urdu voice note | 🟡 automated test passes; real voice note pending |

## Phase 2: AI pipeline

| ID | Task | Verify | Status |
| --- | --- | --- | --- |
| 2.1 | LLM layer: providers, tiers, limiter, retries, fallback, confidential mode, usage | Mocked 429s and timeouts; confidential never calls Gemini | ✅ |
| 2.2 | Runs and jobs: `/analyze`, background task, lifecycle, one active run, quota | queued → running → succeeded | ✅ (plus startup recovery of orphaned runs) |
| 2.3 | Chunking + extract with quote verification | Gold brief #1 produces valid quotes | ✅ |
| 2.4 | Merge + classify + code assignment | No duplicates on overlapping briefs | ✅ |
| 2.5 | Quality check: lexicon, ambiguity, gaps, conflicts | US-11 on seeded briefs | ✅ |
| 2.6 | Stories + acceptance criteria | Every FR has 1–3 stories with 2–5 criteria | ✅ |
| 2.7 | Overview + questions, one-transaction persist | US-09, US-12 on a 3,000-word brief within 90 s | 🟡 works end to end; the 3,000-word timing is part of 4.2 |

## Phase 3: Review, refine and export

| ID | Task | Verify | Status |
| --- | --- | --- | --- |
| 3.1 | Analysis progress UI: stepper, polling, error and quota states | A failure keeps the last good version | ✅ |
| 3.2 | Overview tab, editable | | ✅ |
| 3.3 | Requirements tab: filters, inline edit, approve/reject, add/delete, drawer | US-10, US-15 | ✅ |
| 3.4 | Stories tab: grouped, editable criteria, regenerate one | US-16 | ✅ |
| 3.5 | Issues & Questions tab, "Copy questions for client" | | ✅ |
| 3.6 | Refine mode with user-edit protection | US-13 | ✅ |
| 3.7 | History tab | US-14 | ✅ |
| 3.8 | Exports: PDF, DOCX, Markdown, Jira CSV, JSON | US-17, US-18; CSV imports into Jira or Trello | 🟡 all five formats verified in production (PDF included); Jira/Trello import check pending |
| 3.9 | Landing page and settings with usage and account deletion | | ✅ |
| 3.10 | Polish: responsive, motion, empty states, axe audit | Lighthouse accessibility ≥ 90 | 🟡 responsive, motion and states done; Lighthouse/axe pending |

## Phase 4: Evaluation, security and launch

| ID | Task | Verify | Status |
| --- | --- | --- | --- |
| 4.1 | Gold set (18 briefs) and PROMISE loader | | 🟡 one sample brief so far |
| 4.2 | Eval runners, judge, cached results, report tables | Tables generated from cached results | 🟡 pipeline smoke runner only |
| 4.3 | Optimize: two evaluator-optimizer rounds | New prompt versions only if they win | ⬜ |
| 4.4 | Security tests: injection set, cross-tenant, auth, uploads, headers | Evidence in security.md | 🟡 all automated except the injection set |
| 4.5 | Production hardening: uptime pinger, log review, demo project, final deploy, prod smoke test | | ⬜ |
| 4.6 | Report and demo | | ⬜ |

## Team split

- Person A drives backend, pipeline and evaluation (Phases 0, 2, 4).
- Person B drives frontend and exports UI (Phases 1 UI, 3), writes the gold-set briefs, records the voice notes and owns the report.
- Both review each other's pull requests before merging.
