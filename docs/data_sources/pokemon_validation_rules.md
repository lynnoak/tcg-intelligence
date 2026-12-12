# Initial Pokémon deck validation

The Pokémon-specific checks apply to source game code `PTCG`. The observed categories are `pokemon`, `trainer` and `energy`. A populated Pokémon deck object must expose each category as an array of objects. A category may be empty. An empty object or fully empty array set is classified as an empty deck. Malformed structures are quarantined. Unexpected categories receive warnings and preserve their entries for review.

All deck-card quantities must be positive native integers in BSON range. Booleans, numeric strings, floats, null and nonpositive values are unusable. Missing names or source-printing components yield warnings. No identifier or quantity is synthesized. Duplicate source-printing tuples within one deck produce warnings and separate entry rows. Missing or invalid quantities make totals incomplete. `total_valid_quantity` sums usable quantities where an observed subtotal can be determined.

The 60-card expectation is applied only to confirmed `PTCG`/`STANDARD` cohorts. A size result requires complete quantities, valid structure and no unknown categories. Other formats and games are outside this size rule. An unexpected size can be retained as a qualified observation. A missing or null decklist creates no deck entity.

H1 had 446 expected-size decks, 26,760 card copies, and 11,325 positively quantified entries. Game legality stays unknown for every deck. Copy limits, rotation, bans and card legality require independently verified rules and catalog identity. Completion eligibility is assessed separately. [Normalized contracts](../architecture/normalized_entity_contracts.md)

