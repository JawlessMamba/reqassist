# Decisions

Choices made where the master build prompt was silent, out of date or impossible on the free tier. Newest first within each group.

## Models and AI pipeline

**D-01 · Groq models: gpt-oss and Qwen instead of Llama.** The spec named `llama-3.3-70b-versatile` (large) and `llama-3.1-8b-instant` (small). Neither is offered on Groq any more. The chains are now:
- large: `openai/gpt-oss-120b` → `qwen/qwen3.8-27b` → `openai/gpt-oss-20b`
- small: `openai/gpt-oss-20b` → `qwen/qwen3.8-27b`

Both chains can be changed through `LLM_LARGE_MODELS` / `LLM_SMALL_MODELS`, and this also settles the "main large model" open decision. The PROMISE experiments in [evaluation.md](evaluation.md) compare the small tier against the large one in place of the 8B vs 70B comparison.

**D-02 · A third "bulk" tier for stories.** Story generation makes many similar calls, which drained the large models' per-minute buckets before the overview ran. The bulk tier is large + small (de-duplicated), so stories spread over every model. Together with D-03 and D-04, this cut a smoke analysis from 58.7 s to 27.7 s with no failed calls.

**D-03 · Per-model output caps.** `qwen/qwen3.8-27b` has an undocumented limit of 1,000 output tokens per minute and rejects `max_tokens` above 1,000. The limiter now keeps an output bucket for capped models (`LLM_OUTPUT_CAPS`), skips them for requests they cannot serve, and treats Groq's "Request too large" 429 as a reason to move to the next model, not to retry. A request reserves 40% of `max_tokens` up front and settles to the real usage afterwards.

**D-04 · Overview runs alongside stories.** Both depend only on the classified requirements and issues, so they run concurrently. The stepper still shows "Summarizing" last.

**D-05 · Quote rules tightened.** Models shortened quotes with "..." and sometimes translated them, so verification failed on real matches. The extract prompt now requires one contiguous, untranslated piece of the input. Verification also splits a quote on "..." or "…" and requires every part to match (≥ 0.9).

**D-06 · Deferred features are requirements with priority Won't.** Clients often say "this later" ("baad mein", "phase 2"). Those were extracted as constraints or dropped. Now they are kept as "The system shall…" with priority Won't, which is what MoSCoW means.

**D-07 · Currency.** "Rupay", "Rs" and "lakh" are read as Pakistani rupees (PKR) in extraction.

**D-08 · One ambiguity issue per requirement.** The lexicon and the ambiguity prompt flagged the same requirement several times for different vague words. Issues are now de-duplicated per requirement, keeping the highest severity and merging the quotes.

## Backend and data

**D-09 · Background tasks in the API process, with startup recovery.** The spec allows a queue later. On the free tier, FastAPI background tasks are enough. If the process restarts mid-run, startup marks orphaned runs as failed and resets the project status, so users can retry.

**D-10 · JWT verification through JWKS first.** New Supabase projects sign tokens with asymmetric keys (ES256). The backend verifies against the project's JWKS and accepts HS256 only when a legacy `SUPABASE_JWT_SECRET` is set.

**D-11 · New Supabase key types.** The project uses `sb_publishable_…` (browser) and `sb_secret_…` (backend) keys instead of the legacy `anon` / `service_role` JWTs. The backend sends the secret key as both `apikey` and `Bearer`, which Storage and the Admin API accept.

**D-12 · Account deletion also deletes the auth user.** Deleting the org's rows was not enough: the Supabase auth user remained. `DELETE /me` now also calls the Admin API (a 404 counts as already deleted).

**D-13 · Migration runner.** `scripts/migrate.py` records applied files in an `app_meta` schema that the Data API does not expose, and baselines a database that was migrated by hand.

**D-14 · PDF export needs the Docker image.** WeasyPrint needs Pango, which native Windows lacks. The API answers with a clear 503 there, and the other formats keep working. The Docker image (used on Render) includes Pango and Noto fonts, so PDFs render Urdu names correctly.

**D-19 · 60-second clock tolerance on tokens.** A laptop clock 3.5 minutes behind made every fresh Supabase token look "issued in the future", and sign-in failed with "Invalid session token". Token time checks now allow 60 seconds of drift (`JWT_LEEWAY_SECONDS`, capped at 300). Larger drift is still rejected; fix the clock instead (Windows: Settings → Time & language → Sync now).

## Frontend

**D-15 · Next.js 16 conventions.** `proxy.ts` instead of middleware; async `params`. `cacheComponents` and Partial Prerendering are on, so request-time hooks sit inside `<Suspense>`.

**D-16 · Hand-written shadcn-style primitives.** Instead of generating components with the shadcn CLI and restyling them, the few primitives needed (button, inputs, badges, dialog and sheet, menu, tabs, switch, tooltip) are written in the same pattern (Radix + class variants) directly against our tokens. This means less generated code, and no second color system to keep in sync.

**D-17 · Static Content-Security-Policy.** A nonce-based CSP forces every page to render dynamically and disables Partial Prerendering. The static policy still blocks framing, plugins, foreign form targets and connections to anything but the site, the Supabase project and the API.

**D-18 · Generated types require defaulted fields.** Response models set `json_schema_serialization_defaults_required`, so fields with defaults are required in the generated TypeScript types. The overview therefore has separate input and output schemas.

## Changelog

| Date | Change |
| --- | --- |
| 2026-11-23 | v1 of the master build prompt. |
| 2026-12-14 | D-19: JWT clock tolerance. |
| 2026-12-08 | Backend, pipeline, database and frontend built. D-01 to D-18 recorded. Migrations applied to the live Supabase project. CI green on GitHub. Startup recovery fix (enum cast), CSP header, migration runner, docs. |
