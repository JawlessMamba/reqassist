# Architecture

ReqAssist is a three-part monorepo: a Next.js web app, a FastAPI backend that owns all AI and data logic, and a Supabase Postgres database with row-level security (RLS). The browser talks to Supabase only to sign in; everything else goes through the backend.

```mermaid
flowchart LR
    subgraph Browser
        UI[Next.js app<br/>React 19, TanStack Query]
    end
    subgraph Vercel
        SSR[Next.js server<br/>proxy.ts session refresh]
    end
    subgraph Render["Render (Docker)"]
        API[FastAPI<br/>routers → services → repositories]
        BG[Background analysis task]
        LLM[LLM router<br/>tiers · limiter · fallback]
    end
    subgraph Supabase
        AUTH[Auth<br/>JWKS, ES256]
        PG[(Postgres + RLS)]
        ST[(Storage<br/>private bucket)]
    end
    GROQ[Groq<br/>gpt-oss · Qwen · Whisper]
    GEM[Gemini Flash<br/>non-confidential fallback]

    UI -- sign in --> AUTH
    UI -- pages --> SSR
    UI -- "REST + Bearer JWT" --> API
    API -- verify JWT via JWKS --> AUTH
    API --> PG
    API --> ST
    API --> BG --> LLM
    LLM --> GROQ
    LLM -. "only if not confidential" .-> GEM
```

## Components

| Component | Where | Responsibility |
| --- | --- | --- |
| Web app | `frontend/` on Vercel | Landing page, auth screens, projects, workspace tabs, exports. Data via TanStack Query hooks in `lib/api/hooks.ts`, typed from the backend's OpenAPI schema. |
| Session proxy | `frontend/proxy.ts` | Refreshes the Supabase session cookie and redirects signed-out users away from `/projects` and `/settings`. |
| API | `backend/app/api/v1` | HTTP only: validates input with Pydantic, calls services, returns typed responses. |
| Services | `backend/app/services` | Business rules: quotas, one active run per project, refine logic, exports, account deletion. |
| Repositories | `backend/app/db` | SQL through a psycopg 3 pool. Every query filters by the caller's `org_id`. |
| Pipeline | `backend/app/pipeline` | Text cleanup, chunking, file extraction, quote verification, the vague-term lexicon and the LLM stages. |
| LLM layer | `backend/app/llm` | The only code that talks to providers: Groq (chat + Whisper) and optional Gemini, model tiers, rate limiting, retries, fallback, usage tracking. |
| Prompts | `backend/app/prompts` | Versioned prompt files (`extract.v1.md`, …), loaded by name and version. |
| Database | `database/migrations` | Tables, enums, triggers, RLS policies and the storage bucket. |

## Request flow

1. The user signs in with Supabase Auth (email/password or Google). The browser holds the session; `proxy.ts` keeps the cookie fresh.
2. The web app sends each API request with `Authorization: Bearer <access token>`.
3. The backend verifies the token's signature against the project's JWKS (ES256/RS256; HS256 only if a legacy secret is configured), plus issuer, audience and expiry. Then it loads the caller's org membership. A resource in another org returns 404.
4. Uploads: the API checks the extension, magic bytes and size, stores the file in the private `sources` bucket under a random name, then extracts text (PDF, DOCX, TXT) or transcribes audio (Whisper) in a background task.
5. `POST /projects/{id}/analyze` checks the daily quota and that no other run is active, creates an `analysis_runs` row (`queued`) and starts a background task. It returns `202` with the run id.
6. The web app polls `GET /runs/{id}` every 2 seconds and shows the six-stage stepper.
7. The pipeline writes the whole result in one transaction. The previous version stays current until that commit, so a failed run never leaves a half-written spec.

Background tasks run in the API process. If the process restarts mid-run, the startup hook marks orphaned runs as failed and resets the project status, so users can retry.

## AI pipeline

```mermaid
flowchart LR
    S[Included sources] --> C[Clean + chunk<br/>≤2,500 tokens, 200 overlap]
    C --> E[Extract<br/>large, per chunk, parallel]
    E --> M[Merge + dedupe<br/>large, multi-chunk only]
    M --> Q1[Verify quotes<br/>fuzzy ≥ 0.9]
    Q1 --> K[Classify<br/>small, batched]
    K --> A[Assign codes<br/>FR/NFR/CON/BR]
    A --> QC[Quality<br/>lexicon + ambiguity small + gaps large]
    QC --> ST[Stories + criteria<br/>bulk tier, batched]
    QC --> OV[Overview + questions<br/>large]
    ST --> P[(Persist in one transaction)]
    OV --> P
```

- Stories and the overview run concurrently; both need only the classified requirements and issues.
- Each LLM call returns JSON validated against a Pydantic model. Invalid output gets one repair call (`repair.v1`); if that fails too, the stage fails and nothing is written.
- Quotes must be contiguous text from the source. A quote with "..." is split and every part must match. Unmatched items are kept but marked `inferred`.
- Refine mode (`refine.v1`) sends the current spec plus answered questions and resolved issues. It returns add/update/remove operations. Items with `user_edited = true` are never changed. Stories are regenerated only for changed requirements.

[spec.md](spec.md#ai-pipeline) lists each stage's prompt, model tier and output schema.

## LLM routing

`app/llm/router.py` is the single entry point (`complete_json`, `transcribe`).

| Tier | Default chain (first = preferred) | Used for |
| --- | --- | --- |
| `large` | `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b` | extract, merge, gaps, overview, refine |
| `small` | `openai/gpt-oss-20b`, `qwen/qwen3.8-27b` | language detection, classify, ambiguity |
| `bulk` | large + small, de-duplicated | stories (many similar calls; spreads load over every model) |

- **Rate limiting.** `ModelLimiter` keeps a token bucket per model, sized to Groq's free tier: 8,000 tokens and 30 requests per minute. Some models also get an output-token bucket (`qwen/qwen3.8-27b` caps output at 1,000 tokens/minute and rejects `max_tokens` above that). A request reserves its estimated input plus 40% of `max_tokens`, then settles to the real usage.
- **Spill-over.** If the preferred model would make the call wait more than 6 seconds, the router uses the next model in the chain that can serve it now. Models that cannot serve a request's output size are skipped.
- **Retries.** A 429 with `retry-after` or a 5xx is retried with backoff, up to 3 failures per model. A daily-quota error or "request too large" moves to the next model at once.
- **Fallback.** Gemini Flash is tried only when every Groq model has failed and the project is not confidential. For a confidential project the run fails with a clear message instead.
- **Usage.** Every call records model, tokens in and out, latency and queue time into the run (`tokens_in`, `tokens_out`, `llm_calls`, `models`, `prompt_versions`, `stage_timings`).

## Free-tier budget

| Service | Free tier (confirm before each deploy) | ReqAssist use |
| --- | --- | --- |
| Groq | Per model: about 8K tokens/min, 30 requests/min, 1K requests/day | A typical analysis makes 9–15 calls with 15–25K tokens and spreads them across 3 models |
| Groq Whisper | Audio-seconds per hour/day limits | Voice notes up to 25 MB |
| Supabase | 500 MB database, 1 GB storage, 50K monthly active users; pauses after 7 idle days | Data, auth, files |
| Render | 750 instance-hours/month; sleeps after 15 min idle | API (Docker) |
| Vercel Hobby | Non-commercial use | Web app |
| GitHub Actions | Free for public repos | CI |

`DAILY_ANALYSIS_LIMIT` (default 5 per user per UTC day, reset at 05:00 PKT) keeps one user from draining the shared Groq quota.

## Scaling path (commercial)

- Paid Groq tier or a second provider for higher limits; the router already supports chains and fallback.
- Move background runs to a queue worker (for example Redis + RQ) when one process is not enough.
- Team workspaces: the schema already has organizations, members and roles.
- Supabase Pro for backups and no idle pausing.
