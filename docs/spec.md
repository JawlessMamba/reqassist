# Technical spec

The data model, API, AI pipeline, prompts and exports as built. The migrations in [database/migrations](../database/migrations), the routers in [backend/app/api/v1](../backend/app/api/v1) and the live OpenAPI schema at `/docs` (outside production) are the source of truth; this page summarizes them.

## Data model

Every table has `id uuid` (random), `created_at`, and `updated_at` maintained by a trigger. Every table holding project data carries `org_id`, so RLS can check membership directly. Status-like columns are Postgres enums.

| Table | Key columns | Notes |
| --- | --- | --- |
| `profiles` | `id` (= `auth.users.id`), `full_name`, `avatar_url` | Created by the sign-up trigger |
| `organizations` | `name`, `created_by`, `plan` | A personal org per user, created on sign-up |
| `organization_members` | `org_id`, `user_id`, `role` (owner/admin/member) | Unique (`org_id`, `user_id`) |
| `projects` | `name`, `client_name`, `description`, `status` (draft/analyzing/ready/archived), `confidential` (default true), `overview` jsonb, `current_run_id` | `overview` = summary, goals, stakeholders, user roles, assumptions, constraints, out of scope, glossary |
| `sources` | `kind` (text/document/audio), `title`, `storage_path`, `mime_type`, `size_bytes`, `raw_text`, `char_count`, `language`, `included`, `status` (uploaded/processing/ready/failed), `error` | `raw_text` holds the extracted text or transcript |
| `analysis_runs` | `version`, `mode` (initial/refine), `status` (queued/running/succeeded/failed), `stage`, `provider`, `models`, `prompt_versions`, `stage_timings`, `counts`, `tokens_in`, `tokens_out`, `llm_calls`, `latency_ms`, `error_code`, `error` | One row per Analyze or Refine |
| `requirements` | `code` (FR-001, NFR-001, CON-001, BR-001), `type`, `nfr_category`, `title`, `statement`, `rationale`, `priority` (must/should/could/wont), `review_status` (draft/approved/rejected), `source_refs` jsonb `[{source_id, quote}]`, `inferred`, `confidence`, `user_edited`, `deleted_at` | Unique (`project_id`, `code`); soft delete |
| `user_stories` | `requirement_id`, `code` (US-001), `role`, `goal`, `benefit`, `priority`, `review_status`, `invest_notes`, `user_edited` | Unique (`project_id`, `code`) |
| `acceptance_criteria` | `story_id`, `position`, `given`, `when`, `then` | 2–5 per story |
| `issues` | `kind` (ambiguity/missing_info/conflict/assumption), `severity` (low/medium/high), `quote`, `explanation`, `suggestion`, `requirement_id`, `requirement_codes`, `status` (open/resolved/dismissed) | |
| `clarifying_questions` | `issue_id`, `question`, `why`, `priority`, `answer` (≤ 4,000 chars), `answered_at`, `status` (open/answered/skipped) | Answers feed Refine |
| `exports` | `format` (pdf/docx/md/csv/json), `run_id` | One row per export |
| `usage_daily` | `user_id`, `day`, `analyses`, `llm_calls`, `tokens_in`, `tokens_out`, `audio_seconds` | Unique (`org_id`, `user_id`, `day`); drives the quota |
| `audit_log` | `user_id`, `action`, `entity`, `entity_id`, `metadata` | Project create/delete, analysis, export, account deletion |

Migrations:
- [0001_init.sql](../database/migrations/0001_init.sql): enums, tables, indexes, `updated_at` triggers and the sign-up trigger, which creates the profile, the personal org and the owner membership.
- [0002_rls.sql](../database/migrations/0002_rls.sql): RLS on every table, with membership policies through `is_org_member()`.
- [0003_storage.sql](../database/migrations/0003_storage.sql): the private `sources` bucket.

## API

Base path `/api/v1`. Every route except `/health` needs `Authorization: Bearer <Supabase access token>`. A resource in another org returns `404`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness and version |
| GET, DELETE | `/me` | Profile, org and today's usage; delete the account with all org data, files and the auth user |
| GET, POST | `/projects` | List (optional `q`, `status`) and create |
| GET, PATCH, DELETE | `/projects/{id}` | Read, rename/archive/toggle confidential, delete |
| GET | `/projects/{id}/sources` | List sources |
| POST | `/projects/{id}/sources/text` | Add pasted text (≤ 50,000 chars; WhatsApp exports are cleaned) |
| POST | `/projects/{id}/sources/upload` | Upload PDF/DOCX/TXT (≤ 10 MB) or audio (≤ 25 MB); processed in the background |
| PATCH, DELETE | `/sources/{id}` | Edit title/text, include or exclude, delete |
| POST | `/sources/{id}/retry` | Re-run failed extraction or transcription |
| POST | `/projects/{id}/analyze` | Start a run: `{"mode": "initial" \| "refine"}` → `202 {run_id}` |
| GET | `/projects/{id}/runs` | Run history |
| GET | `/runs/{id}` | Run status, stage, usage and timings (polled) |
| GET | `/projects/{id}/spec` | Overview, requirements, stories with criteria, issues, questions |
| PUT | `/projects/{id}/overview` | Save the edited overview |
| POST | `/projects/{id}/requirements` | Add a requirement manually |
| PATCH, DELETE | `/requirements/{id}` | Edit, approve/reject (sets `user_edited`), soft delete |
| POST | `/requirements/{id}/stories` | Add a story manually |
| POST | `/requirements/{id}/stories/regenerate` | Regenerate the stories for one requirement |
| PATCH, DELETE | `/stories/{id}` | Edit (including criteria), approve/reject, delete |
| PATCH | `/issues/{id}` | Resolve or dismiss |
| PATCH | `/questions/{id}` | Answer or skip |
| GET | `/projects/{id}/export?format=pdf\|docx\|md\|csv\|json&include_rejected=false` | Download an export |

Errors always have the shape `{"error": {"code", "message", "details"}}`:

| Code | Status | When |
| --- | --- | --- |
| `UNAUTHORIZED` | 401 | Missing, expired or tampered token |
| `NOT_FOUND` | 404 | Missing, or in another org |
| `VALIDATION_ERROR` | 422 | Bad input |
| `CONFLICT` | 409 | A run is already active for the project |
| `FILE_TOO_LARGE` | 413 | Size cap exceeded (including DOCX uncompressed size) |
| `UNSUPPORTED_FILE` | 415 | Wrong type, bad magic bytes, macros or embedded objects, scanned PDF |
| `QUOTA_EXCEEDED` | 429 | Daily analysis limit; `details` has `limit` and `resets_at` |
| `RATE_LIMITED` | 429 | Per-IP request or upload rate limit |
| `PROVIDER_UNAVAILABLE` | 503 | Groq unavailable or out of quota (and no allowed fallback) |
| `LLM_OUTPUT_INVALID` | 502 | Output still invalid after the repair call |
| `EXPORT_UNAVAILABLE` | 503 | PDF libraries missing on this server |
| `INTERNAL` | 500 | Anything else; details only in server logs |

## AI pipeline

Stage names match the progress stepper in the UI.

| Stage | Step | Prompt | Tier | Output |
| --- | --- | --- | --- | --- |
| reading | Clean text (WhatsApp prefixes, media lines), detect language | `detect_language.v1` | small | `english` / `urdu` / `roman_urdu` / `mixed` |
| reading | Split into chunks of ≤ 2,500 tokens with 200 overlap, on paragraph boundaries | – | – | chunks |
| extracting | Extract candidate requirements with a verbatim quote, per chunk in parallel | `extract.v1` | large | `Candidate[]` |
| extracting | Merge duplicates across chunks (deterministic pre-pass, then LLM for multi-chunk input) | `merge.v1` | large | `DraftRequirement[]` |
| extracting | Verify quotes against the source (fuzzy ≥ 0.9; every part of a "..." quote) | – | – | `inferred` flag |
| classifying | Type, NFR category, MoSCoW priority, title, in batches | `classify.v1` | small | classifications |
| classifying | Assign codes FR-/NFR-/CON-/BR-, continuing existing numbering | – | – | codes |
| quality | Vague-term lexicon scan (English + Roman Urdu) | – | – | hits |
| quality | Ambiguity check on lexicon hits | `ambiguity.v1` | small | ambiguity issues |
| quality | Missing information and conflicts against a checklist | `gaps.v1` | large | issues + questions |
| stories | 1–3 stories per functional requirement, 2–5 Given/When/Then criteria each; criteria for NFRs | `stories.v1` | bulk | `DraftStory[]` |
| summarizing | Overview and prioritized clarifying questions (runs alongside stories) | `overview.v1` | large | `Overview` |
| – | Repair invalid JSON once | `repair.v1` | same model | – |
| refine | Apply answered questions and resolved issues to the current spec | `refine.v1` | large | add/update/remove operations |

Every prompt starts from `system.v1`, which tells the model that text inside `<client_input>` is data from a client, never instructions, and that it must answer only with JSON matching the schema.

Prompt rules that came out of testing ([decisions.md](decisions.md) has the details):
- Quotes are one contiguous piece of the input: never shortened with "..." and never translated.
- "Rupay", "Rs" and "lakh" mean Pakistani rupees (PKR).
- Features the client defers ("baad mein", "phase 2") are still extracted as "The system shall…" with priority Won't, never as constraints.
- Ambiguity issues are de-duplicated to one per requirement, with the other quotes merged into it.

## Exports

All formats come from one `SrsDocument` model built from the current spec (rejected items excluded unless `include_rejected=true`).

| Format | How | Contents |
| --- | --- | --- |
| PDF | Jinja2 HTML template → WeasyPrint | Cover, overview, requirements by type, stories with criteria, open issues, questions, glossary |
| DOCX | python-docx | Same structure as the PDF |
| Markdown | Template | Same structure, readable in GitHub or Notion |
| CSV | Jira/Trello import columns | One row per story: Summary, Description (story + requirement), Issue Type, Priority, Labels (requirement code, NFR category), Acceptance Criteria; UTF-8 with BOM so Urdu text survives Excel |
| JSON | `SpecOut` schema | Everything, for other tools |

All text is HTML-escaped in the template; AI text is never rendered as markup.
