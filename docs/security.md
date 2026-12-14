# Security

## Threat model (STRIDE)

| Threat | Example | Control | Test |
| --- | --- | --- | --- |
| Spoofing | Forged or expired JWT | The backend checks signature (Supabase JWKS, ES256/RS256), issuer, audience and expiry on every request | `test_missing_token_is_401`, `test_tampered_token_is_401`, `test_expired_wrong_audience_wrong_issuer_are_401`; live check: a tampered real token returns 401 |
| Tampering | Editing another org's requirement by guessing its id | Every query filters by the caller's `org_id`; RLS is a second wall; ids are random UUIDs | `test_cross_tenant_access_is_404`; RLS tests in `database/tests/test_rls.py` |
| Repudiation | "I never deleted that project" | `audit_log` rows for project create/delete, analysis start, export and account deletion; Supabase Auth logs sign-ins | `test_project_crud_and_audit` |
| Information disclosure | Client data sent to a provider that trains on it; secrets in the frontend bundle; verbose errors | Confidential mode (default) = Groq only; service-role and LLM keys only on the backend; generic 500 messages, details only in server logs; private storage bucket with server-side access only; no client text in logs | `test_confidential_project_never_falls_back`; bundle grep for key prefixes (below) |
| Denial of service | Huge files, zip-bomb DOCX, spamming Analyze to burn the shared quota | Size caps (text 50K chars, documents 10 MB, audio 25 MB, DOCX uncompressed 50 MB); daily analysis quota per user; per-IP rate limits (60 requests/min, 5 uploads/min); one active run per project | `test_upload_abuse_is_rejected`, `test_text_over_limit_reports_count`, `test_daily_quota`, `test_second_concurrent_run_is_409` |
| Elevation of privilege | A member deletes a project; prompt injection makes the model do something else | Role checks on destructive actions (RLS: only owner/admin delete); the LLM has no tools or write access and only returns schema-validated JSON | `test_member_role_cannot_delete_project`; injection test set ([evaluation.md](evaluation.md#security-tests)) |

## Controls

**Authentication.** Supabase Auth with email verification and passwords of at least 8 characters. Google OAuth redirect URLs are locked to the production and localhost callbacks. `proxy.ts` refreshes sessions and guards `/projects` and `/settings`; the backend never trusts the frontend's view of who is signed in.

**Authorization.**
- A single FastAPI dependency (`current_member`) resolves the caller's org membership and is used by every router. Anything outside the caller's org returns 404, not 403.
- RLS is enabled on all 14 tables, with policies through `is_org_member()` and `has_org_role()`.
- The `anon` role can read nothing.

**Secrets.**
- `.env` files are gitignored; the `.env.example` files list every variable.
- Production secrets live in the Render and Vercel dashboards.
- Only `NEXT_PUBLIC_SUPABASE_URL`, the publishable (anon) key and the API URL reach the browser.

**Uploads.** Each upload is checked by:
- extension and magic bytes, not the browser's MIME type;
- size before reading, plus the DOCX uncompressed size (zip bombs).

Rejected outright:
- macro-enabled documents (`vbaProject.bin`);
- documents with embedded OLE objects;
- scanned PDFs with no text layer (marked failed with a clear message).

Files get random storage names in a private bucket and are never executed or rendered.

**Prompt injection.**
- Client text is always wrapped in `<client_input>` tags, and the system prompt says it is data, not instructions.
- Every output must pass its Pydantic schema; invalid output gets one repair call, then the stage fails.
- Quotes are verified against the source (fuzzy ≥ 0.9) or the item is marked inferred.
- The model never sees secrets, other projects or system data.

**Output safety.** AI text is rendered as plain text in React (no `dangerouslySetInnerHTML`). Export templates escape HTML; the Markdown export escapes Markdown control characters.

**Transport and headers.**
- HTTPS on Vercel and Render. CORS on the API allows only `FRONTEND_ORIGINS`, with `Authorization` and `Content-Type` headers.
- The web app sends:
  - `Content-Security-Policy`: `default-src 'self'`; connections only to the site, the Supabase project and the API; `frame-ancestors 'none'`; `object-src 'none'`
  - `X-Frame-Options: DENY`
  - `X-Content-Type-Options: nosniff`
  - `Referrer-Policy: strict-origin-when-cross-origin`
  - `Permissions-Policy` (camera, microphone and geolocation off)
- The API sends `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` and an `X-Request-ID`. `/docs` is hidden in production.

**Privacy.**
- Confidential mode is on by default. The History tab names the provider that processed each run.
- Deleting an account removes the org's data, the stored files and the Supabase auth user.
- Logs carry ids, sizes, timings and token counts, never client text.

**Dependencies.** `pip-audit` and `npm audit` run in CI. Enable Dependabot alerts and secret scanning in the GitHub repository settings.

## Test evidence

| Check | Result | Date |
| --- | --- | --- |
| Backend API tests (auth, cross-tenant, uploads, quota, concurrency, confidential mode) | 38 passed | 2026-12-08 |
| RLS tests (cross-tenant select/update/delete/insert, member role, anon) | 11 passed | 2026-12-08 |
| `pip-audit --strict` / `npm audit` | 0 known vulnerabilities | 2026-12-08 |
| Live: real Supabase ES256 token accepted; tampered token rejected with 401 | Pass | 2026-12-08 |
| Live: account deletion removes the Supabase auth user | Pass | 2026-12-08 |
| Live: CSP and security headers served by the web app | Pass | 2026-12-08 |
| Production: CORS allows only https://reqassist.vercel.app (a foreign origin gets 400) | Pass | 2026-12-14 |
| Production: tampered token 401, upload to private bucket, account deletion removes the auth user | Pass | 2026-12-14 |
| Prompt-injection set (10 cases) | Pending, see [evaluation.md](evaluation.md#security-tests) | |
| Production bundle grep for `sb_secret_`, `service_role`, `gsk_` | Pending (run after deploy) | |

To reproduce the bundle check after `npm run build`:

```bash
grep -rEl "sb_secret_|service_role|gsk_" frontend/.next/static && echo "LEAK" || echo "clean"
```

## Data flow

| Data | Goes to | Stored | Retention and deletion |
| --- | --- | --- | --- |
| Account email, name | Supabase Auth | `auth.users`, `profiles` | Until the account is deleted |
| Pasted text, extracted document text, transcripts | Groq (or Gemini, only for non-confidential projects) for analysis | `sources.raw_text` | Until the source, project or account is deleted |
| Uploaded files | Groq Whisper (audio only) | Private Supabase Storage bucket | Deleted with the source, project or account |
| Generated requirements, stories, issues, questions | – | Postgres | Until the project or account is deleted |
| Usage counters, audit rows | – | Postgres | Removed with the org on account deletion |
| Logs | Render log stream | Ids, sizes, timings, token counts only | Render's log retention |

Groq's API terms say API inputs are not used to train models. Gemini's free tier may use inputs to improve products, so ReqAssist never sends confidential projects there.
