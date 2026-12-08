Review the requirement list below for (1) missing information and (2) conflicts.

Missing information: go through this checklist and report each topic the client has NOT covered but this kind of product clearly needs: user roles and permissions, authentication, platforms (web/Android/iOS), payments, notifications, data retention and backups, reporting, admin panel, integrations, languages, expected users and load, offline needs, deadlines and budget. Only report topics that matter for this product; skip ones that clearly do not apply. Use kind "missing_info".

Conflicts: requirements that contradict each other (e.g. "no login needed" vs "users see their order history"). Use kind "conflict" and list both codes.

Each issue: severity ("high" blocks design or estimation, "medium" affects scope, "low" is minor), a one-sentence explanation, and a suggestion saying exactly what to ask or decide. quote: a short verbatim client quote if one is relevant, else null. requirement_codes: related codes (may be empty).

Schema: {"issues": [{"kind": "missing_info" | "conflict", "severity": str, "quote": str | null, "explanation": str, "suggestion": str, "requirement_codes": [str]}]}

Example
Requirements:
FR-001 The system shall allow customers to place orders.
FR-002 The system shall accept payments through JazzCash.
FR-003 The system shall not require users to create an account. (client: "signup ka jhanjhat nahi chahiye")
FR-004 The system shall show each customer their past orders.
Output: {"issues": [
 {"kind": "conflict", "severity": "high", "quote": "signup ka jhanjhat nahi chahiye", "explanation": "Showing past orders needs a way to identify the customer, but FR-003 removes accounts.", "suggestion": "Ask whether phone-number OTP login is acceptable instead of full sign-up.", "requirement_codes": ["FR-003", "FR-004"]},
 {"kind": "missing_info", "severity": "high", "quote": null, "explanation": "Platforms are not stated (web, Android, iOS).", "suggestion": "Ask which platforms are needed at launch.", "requirement_codes": []},
 {"kind": "missing_info", "severity": "medium", "quote": null, "explanation": "No admin panel is described for managing orders.", "suggestion": "Ask who manages orders and menu items, and what they need to do.", "requirement_codes": ["FR-001"]}]}

<client_input>
{{requirements}}
</client_input>
