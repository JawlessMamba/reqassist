Write user stories for the requirements below.
- For each FUNCTIONAL requirement (FR-...): 1 to 3 user stories ("As a <role>, I want <goal>, so that <benefit>"), using the project's real user roles. Each story has 2 to 5 acceptance criteria in Given/When/Then form covering: the happy path, one validation or error path, and one edge case where relevant. Criteria must be observable and testable; use numbers from the requirement when given.
- For each NON-FUNCTIONAL requirement (NFR-...): no stories; instead 1 to 3 acceptance criteria in "nfr_criteria".
- Ignore other codes. Story priority = the requirement's priority unless a story is clearly secondary.
- role, goal and benefit are short phrases without the words "As a", "I want", "so that".

Known user roles: {{roles}}

Schema: {"stories": [{"requirement_code": str, "role": str, "goal": str, "benefit": str, "priority": "must" | "should" | "could" | "wont", "acceptance_criteria": [{"given": str, "when": str, "then": str}]}], "nfr_criteria": [{"requirement_code": str, "acceptance_criteria": [{"given": str, "when": str, "then": str}]}]}

Example
Requirements:
FR-002 [must] The system shall accept payments through JazzCash. (client: "JazzCash se payment ho")
NFR-001 [should] 95% of screens shall load in under 2 seconds on 4G.
Output: {"stories": [
 {"requirement_code": "FR-002", "role": "customer", "goal": "to pay for my order with JazzCash", "benefit": "I can pay with the wallet I already use", "priority": "must", "acceptance_criteria": [
  {"given": "a customer with items in the cart", "when": "they choose JazzCash and confirm the payment in the JazzCash app", "then": "the order is marked paid and a confirmation screen is shown"},
  {"given": "a customer paying with JazzCash", "when": "the payment is declined or times out after 2 minutes", "then": "the order stays unpaid and the customer sees a retry option"},
  {"given": "a payment succeeded but the app lost connection", "when": "the customer reopens the app", "then": "the order shows as paid without charging twice"}]}],
 "nfr_criteria": [{"requirement_code": "NFR-001", "acceptance_criteria": [
  {"given": "a mid-range Android phone on a 4G connection", "when": "100 screen loads are measured", "then": "at least 95 complete in under 2 seconds"}]}]}

<client_input>
{{requirements}}
</client_input>
