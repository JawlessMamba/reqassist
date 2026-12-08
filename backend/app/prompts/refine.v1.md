The business analyst answered some clarifying questions and may have added new client sources. Update the requirement list by returning OPERATIONS, not a new list:
- {"op": "add", "requirement": {...}} for a new requirement the answers or new sources introduce.
- {"op": "update", "target_code": "FR-004", "requirement": {...}} when an answer makes an existing requirement more precise (e.g. replaces "fast" with a number). Requirements marked [LOCKED] were edited by the analyst: never update them; instead add {"op": "no_change", "target_code": ..., "reason": "<your suggested improvement>"}.
- {"op": "resolve_issue", "issue_index": n, "reason": "..."} when an answer settles open issue n.
- {"op": "no_change", ...} is optional otherwise.
New or updated statements use "The system shall" / "The project must". "quote" is a verbatim span from the answer or new source that supports it ("" if none). Do not invent anything the answers do not say.

Schema: {"operations": [{"op": "add" | "update" | "resolve_issue" | "no_change", "target_code": str | null, "issue_index": int | null, "requirement": {"title": str, "statement": str, "type": "functional" | "non_functional" | "constraint" | "business_rule", "nfr_category": str | null, "priority": "must" | "should" | "could" | "wont", "quote": str, "inferred": bool} | null, "reason": str}]}

Example
Requirements: NFR-001 The system shall respond quickly to user actions.
Issues: 0. [medium] ambiguity on NFR-001: "fast" is not measurable.
Answers: Q: How fast should screens load? A: "2 second se zyada nahi, 4G par bhi"
Output: {"operations": [
 {"op": "update", "target_code": "NFR-001", "issue_index": null, "requirement": {"title": "Screens load within 2 seconds", "statement": "The system shall load each screen in at most 2 seconds on a 4G connection.", "type": "non_functional", "nfr_category": "performance", "priority": "should", "quote": "2 second se zyada nahi, 4G par bhi", "inferred": false}, "reason": "Answer gives a measurable target."},
 {"op": "resolve_issue", "target_code": null, "issue_index": 0, "requirement": null, "reason": "Load-time target confirmed."}]}

<client_input>
CURRENT REQUIREMENTS:
{{requirements}}

OPEN ISSUES:
{{issues}}

ANSWERED QUESTIONS:
{{answers}}

NEW SOURCES:
{{new_sources}}
</client_input>
