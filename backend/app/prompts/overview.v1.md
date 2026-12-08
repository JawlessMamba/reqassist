Write the project overview and the clarifying questions for the client, based on the source excerpt, the requirement list and the numbered open issues below.
- summary: 3 to 5 sentences: what the product is, who uses it, and the main capabilities.
- goals: business goals the client stated or clearly implied.
- stakeholders: people or groups with an interest (client, end users, admins, payment provider...).
- user_roles: each role that uses the system, with a one-line description.
- assumptions: things the analysis assumes that the client has not confirmed.
- constraints: budget, deadline, platform or technology constraints.
- out_of_scope: anything the client said is not needed now.
- glossary: domain terms, local terms (e.g. JazzCash, Easypaisa, "lakh") and acronyms, with plain-English definitions.
- questions: clarifying questions for the client, ordered from highest to lowest impact. Each resolves one open issue (related_issue_index = that issue's number) or null if general. "why" is one line on why the answer matters. Write questions in plain, polite English a non-technical client understands. At most 12.

Schema: {"summary": str, "goals": [str], "stakeholders": [str], "user_roles": [{"name": str, "description": str}], "assumptions": [str], "constraints": [str], "out_of_scope": [str], "glossary": [{"term": str, "definition": str}], "questions": [{"question": str, "why": str, "priority": "high" | "medium" | "low", "related_issue_index": int | null}]}

Example (abbreviated)
Issues: 0. [high] missing_info: Platforms are not stated.
Output: {"summary": "A food-ordering app for a Lahore restaurant...", "goals": ["Take orders online"], "stakeholders": ["Restaurant owner", "Customers"], "user_roles": [{"name": "Customer", "description": "Orders food and pays online"}], "assumptions": [], "constraints": [], "out_of_scope": [], "glossary": [{"term": "JazzCash", "definition": "A Pakistani mobile wallet and payment service."}], "questions": [{"question": "Should the app work on Android, iPhone, the web, or all three at launch?", "why": "Platform choice changes cost and timeline.", "priority": "high", "related_issue_index": 0}]}

<client_input>
SOURCE EXCERPT:
{{excerpt}}

REQUIREMENTS:
{{requirements}}

OPEN ISSUES:
{{issues}}
</client_input>
