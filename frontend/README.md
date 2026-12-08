# ReqAssist web app

Next.js 16 (App Router) front end for ReqAssist. Setup, environment variables and deployment are in the [root README](../README.md); coding rules are in [CLAUDE.md](../CLAUDE.md) and the design tokens in [docs/design-system.md](../docs/design-system.md).

```bash
npm install
npm run dev          # http://localhost:3000 (needs .env.local and the API on :8000)
npm run lint && npm run format:check && npm run typecheck && npm test
npm run gen:api      # regenerate lib/api/schema.d.ts after a backend schema change
```

| Folder                 | Contents                                                                                                        |
| ---------------------- | --------------------------------------------------------------------------------------------------------------- |
| `app/`                 | Routes: landing, `(auth)` login/signup, `(app)` projects, workspace and settings, `auth/callback`, `dev/tokens` |
| `components/ui/`       | Primitives (button, inputs, badges, dialog/sheet, menu, tabs, switch, tooltip)                                  |
| `components/features/` | Screens by area: auth, shell, projects, sources, analysis, spec, export, settings                               |
| `lib/api/`             | API client, TanStack Query hooks, generated OpenAPI types                                                       |
| `lib/supabase/`        | Browser and server Supabase clients                                                                             |
| `styles/globals.css`   | Design tokens and Tailwind theme                                                                                |
| `proxy.ts`             | Session refresh and route protection                                                                            |
| `tests/`               | Vitest + Testing Library                                                                                        |
