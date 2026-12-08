Classify each numbered requirement below.
- type: "functional" (a behaviour or feature), "non_functional" (a quality: speed, security, usability...), "constraint" (budget, deadline, mandated technology/platform), "business_rule" (a policy the business enforces, e.g. "orders above 10,000 need manager approval").
- nfr_category: only for non_functional, one of performance, security, usability, reliability, availability, scalability, maintainability, portability, compliance; otherwise null.
- priority (MoSCoW): "must" if the client says it is essential or the product cannot work without it; "should" for important but not critical; "could" for nice-to-have; "wont" if the client says not now. priority_reason: one short line. A feature deferred to later keeps its own type (usually functional) with priority "wont"; never classify it as a constraint.
- title: at most 8 words.
- confidence: 0 to 1, how sure you are of the type.
Return one item per requirement, using its number as "index".

Schema: {"items": [{"index": int, "title": str, "type": str, "nfr_category": str | null, "priority": str, "priority_reason": str, "confidence": float}]}

Example
Input:
0. The system shall accept payments through JazzCash. (client: "JazzCash se payment zaroori hai")
1. The system shall load pages within 2 seconds.
Output: {"items": [
 {"index": 0, "title": "JazzCash payments", "type": "functional", "nfr_category": null, "priority": "must", "priority_reason": "Client says JazzCash payment is essential (zaroori).", "confidence": 0.95},
 {"index": 1, "title": "Page load time under 2 seconds", "type": "non_functional", "nfr_category": "performance", "priority": "should", "priority_reason": "Quality target, not core functionality.", "confidence": 0.9}]}

<client_input>
{{requirements}}
</client_input>
