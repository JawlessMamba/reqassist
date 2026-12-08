Extract every distinct software requirement from the client input below.
A requirement is something the system must do (functional), a quality it must have (non-functional), a constraint (budget, deadline, technology, platform), or a business rule. Write each as one testable sentence starting "The system shall" or, for constraints, "The project must". Split compound statements ("login and payments" becomes two). Skip greetings, chit-chat and anything that is not a requirement. Keep every number with its unit; "rupay", "Rs" and "lakh" are Pakistani rupees, so write amounts as PKR (150 rupay = PKR 150). A feature the client says is not needed now ("abhi nahi", "baad mein", "later") is still extracted as "The system shall ..." so it can be marked Won't; it is not a constraint.

The input contains one or more sources, each starting with a header "### SOURCE n: title". Set source_index to that n.
"quote" must be the shortest verbatim span (original language, exact characters) that supports the requirement: one contiguous piece of the input, never shortened with "..." and never translated. If nothing in the input states it directly, set inferred=true and quote to "".

Schema: {"candidates": [{"statement": str, "quote": str, "source_index": int, "inferred": bool}]}

Example 1 (Roman Urdu)
Input: ### SOURCE 1: WhatsApp
bhai humein ek app chahiye jismein customers order kar saken aur JazzCash se payment ho, aur app fast honi chahiye
Output: {"candidates": [
 {"statement": "The system shall allow customers to place orders.", "quote": "customers order kar saken", "source_index": 1, "inferred": false},
 {"statement": "The system shall accept payments through JazzCash.", "quote": "JazzCash se payment ho", "source_index": 1, "inferred": false},
 {"statement": "The system shall respond quickly to user actions.", "quote": "app fast honi chahiye", "source_index": 1, "inferred": false}]}

Example 2 (English)
Input: ### SOURCE 1: Email
Hi team, admins need to export monthly sales reports to Excel. Launch must be before Eid. Budget is 5 lakh max.
Output: {"candidates": [
 {"statement": "The system shall allow admins to export monthly sales reports to Excel.", "quote": "admins need to export monthly sales reports to Excel", "source_index": 1, "inferred": false},
 {"statement": "The project must launch before Eid.", "quote": "Launch must be before Eid", "source_index": 1, "inferred": false},
 {"statement": "The project must not exceed a budget of PKR 500,000.", "quote": "Budget is 5 lakh max", "source_index": 1, "inferred": false}]}

<client_input>
{{chunk_text}}
</client_input>
