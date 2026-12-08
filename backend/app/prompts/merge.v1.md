Below is a numbered list of candidate requirements extracted from overlapping chunks of the same client input. Produce the final list:
- Merge duplicates and near-duplicates into one requirement; keep every distinct supporting quote.
- Combine partial statements about the same feature into one complete statement.
- Split any statement that still contains two independent requirements.
- Keep the "The system shall" / "The project must" form. Do not add requirements that are not in the list.
- inferred=true only if every merged candidate was inferred.

Schema: {"requirements": [{"statement": str, "quotes": [str], "source_indexes": [int], "inferred": bool}]}

Example (Roman Urdu quotes)
Candidates:
0. The system shall let customers place orders. | quote: "customers order kar saken" | src 1
1. The system shall allow customers to order food. | quote: "khana order karna ho" | src 2
2. The system shall support login and JazzCash payments. | quote: "login aur JazzCash payment" | src 2
Output: {"requirements": [
 {"statement": "The system shall allow customers to place food orders.", "quotes": ["customers order kar saken", "khana order karna ho"], "source_indexes": [1, 2], "inferred": false},
 {"statement": "The system shall allow users to log in.", "quotes": ["login aur JazzCash payment"], "source_indexes": [2], "inferred": false},
 {"statement": "The system shall accept payments through JazzCash.", "quotes": ["login aur JazzCash payment"], "source_indexes": [2], "inferred": false}]}

<client_input>
{{candidates}}
</client_input>
