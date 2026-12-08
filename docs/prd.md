# Product requirements

## Problem

At Pakistani software houses, requirements arrive as WhatsApp messages, voice notes, long email threads and half-written Word files, often mixing English and Roman Urdu. A business analyst (BA) or project manager rewrites all of it by hand into requirements and user stories. Vague words like "fast", "simple" or "secure" slip through. Missing details such as user roles, payments and edge cases surface mid-development, and the team pays in rework and scope disputes.

ReqAssist cuts the time from client conversation to a first-draft SRS from days to minutes, without sending client data to a model that trains on it.

## Users

| Persona | Who | Needs | In MVP |
| --- | --- | --- | --- |
| Ayesha, business analyst (primary) | BA or PM at a 10–100 person software house in Karachi or Lahore | Turn messy client input into a structured, editable spec fast, and know what to ask the client next | Yes |
| Hamza, team lead (secondary) | Tech lead who receives the spec | Clear, testable requirements and stories to import into Jira | Reads exports |
| Client (future) | The software house's customer | Answer clarifying questions through a shared link | No (v2) |
| Org admin (future) | Owner of a software house account | Manage members, billing, API keys | Schema only |

## Core workflow

1. Sign up and create a project (name, client name, short description).
2. Add sources: pasted text, PDF/DOCX/TXT files and voice notes.
3. Click **Analyze**. The system extracts and classifies requirements, writes user stories with acceptance criteria, and flags ambiguities, gaps and conflicts.
4. Review and edit inline, approve or reject items, and answer or forward the clarifying questions.
5. Click **Refine** to re-run with the answers. Manual edits are preserved.
6. Export an SRS (PDF, DOCX or Markdown) for the client and a CSV for Jira or Trello.

## MVP scope

- Email/password and Google sign-in. One account per user; the database is ready for teams.
- Projects: create, list, search, rename, archive, delete.
- Inputs: pasted text up to 50,000 characters; PDF/DOCX/TXT up to 10 MB (text-based, no OCR); voice notes (MP3, M4A, WAV, OGG/OPUS, WEBM) up to 25 MB, transcribed with Groq Whisper.
- Input languages: English, Urdu, Roman Urdu. Output is always English.
- AI output per project:
  - overview: summary, goals, stakeholders, user roles, assumptions, out of scope, glossary
  - functional requirements (FR-001…) with MoSCoW priority and a source quote
  - non-functional requirements (NFR-001…) with a quality category (performance, security, usability, reliability, availability, scalability, maintainability, portability, compliance)
  - constraints (CON-) and business rules (BR-)
  - user stories (US-001…) as "As a / I want / so that", linked to their requirement, each with 2–5 Given/When/Then criteria
  - issues: vague terms, missing information and conflicts, each with severity and a suggested fix
  - clarifying questions, prioritized and linked to the issue they resolve
- Inline editing, approve/reject, manual add/delete for requirements and stories.
- Refine loop that never overwrites user-edited items.
- Versioned analysis history with provider, models, prompt versions, tokens and latency.
- Exports: PDF, DOCX, Markdown, Jira/Trello CSV, JSON.
- Confidential mode, on by default: only Groq is used.
- Per-user daily analysis limit with a clear message and reset time.
- Public landing page.

Out of scope for the MVP: a live client interview chat and client share links, team workspaces in the UI, traceability matrix and version diff views, direct Jira/Linear/ClickUp integration, effort estimation, OCR, Urdu output, billing.

## User stories

| ID | Priority | Story | Where |
| --- | --- | --- | --- |
| US-01 | Must | Sign up with email or Google | `/signup`, `/login`, `/auth/callback` |
| US-02 | Must | My data is visible only to me | org-scoped queries + RLS; cross-tenant tests |
| US-03 | Must | Create, rename, archive and delete projects | Projects page and dialogs |
| US-04 | Should | Search and filter projects by name and status | Projects page |
| US-05 | Must | Paste a WhatsApp export or email thread | Sources tab (WhatsApp cleanup, 50K counter) |
| US-06 | Must | Upload PDF, DOCX and TXT files | Sources tab, `POST …/sources/upload` |
| US-07 | Must | Upload voice notes | Sources tab, Whisper transcription |
| US-08 | Should | Preview, edit and exclude a source before analysis | Source cards: edit dialog, include switch |
| US-09 | Must | One click produces a full requirements package | Analyze button, progress stepper |
| US-10 | Must | Every requirement shows its client quote | Requirement drawer, "Inferred" tag |
| US-11 | Must | Vague terms and missing information are flagged | Issues & Questions tab |
| US-12 | Must | Prioritized clarifying questions | Issues & Questions tab, "Copy questions for client" |
| US-13 | Must | Refine with my answers without losing my edits | Refine button, `refine.v1` |
| US-14 | Should | See the analysis history | History tab |
| US-15 | Must | Edit, approve, reject and add requirements and stories | Requirements and Stories tabs, autosave |
| US-16 | Should | Regenerate the stories for one requirement | Stories tab |
| US-17 | Must | Export a professional SRS as PDF and DOCX | Export tab |
| US-18 | Must | Jira-compatible CSV | Export tab |
| US-19 | Must | Clear message when the daily quota is reached | Quota dialog, usage meter |
| US-20 | Must | Confidential mode | Project setting, default on; router refuses Gemini |

## Success criteria for the course demo

- A new user goes from sign-up to an exported SRS in under 10 minutes.
- One analysis of a typical brief (about 3,000 words) finishes in under 90 seconds.
- The evaluation in [evaluation.md](evaluation.md) is complete, with numbers.
- The app is live on public URLs and passes the checks in [security.md](security.md).
