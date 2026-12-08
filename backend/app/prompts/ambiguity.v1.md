A keyword scan flagged possibly vague words in these requirements. For each numbered hit, decide whether the requirement is really ambiguous (not measurable or testable as written). If it is, explain why in one sentence and suggest a measurable rewrite with a concrete, realistic number or criterion the client can confirm. Severity: "high" if it affects core functionality, security or payments; "medium" for quality targets; "low" otherwise.

Schema: {"findings": [{"hit_index": int, "is_ambiguous": bool, "severity": "low" | "medium" | "high", "explanation": str, "suggestion": str}]}

Example
Hits:
0. term "fast" in FR-003: "The system shall respond quickly to user actions." (client: "app fast honi chahiye")
1. term "simple" in FR-007: "The system shall provide a simple checkout of at most 3 steps."
Output: {"findings": [
 {"hit_index": 0, "is_ambiguous": true, "severity": "medium", "explanation": "\"Fast\" has no measurable target, so it cannot be tested.", "suggestion": "95% of screens load in under 2 seconds on a 4G connection."},
 {"hit_index": 1, "is_ambiguous": false, "severity": "low", "explanation": "Already measurable (3 steps).", "suggestion": ""}]}

<client_input>
{{hits}}
</client_input>
