# Limitless normalization mapping

The workflow uses verified snapshot records with their source namespaces and provenance. The source values below are field names only. [Observed data dictionary](limitless_data_dictionary.md)

| Normalized entity | Source mapping | Rules |
| --- | --- | --- |
| Tournament | Detail `id`, `game`, `name`, `format`, `date`, `players`, `isOnline`, `isPublic`, `platform`, `decklists`, `organizer.{id,name}`, `phases` | Listing and detail identity must agree. Prefer detail for shared fields, including valid explicit null. Fallback only for absent shared detail fields. A malformed detail value is an issue with no silent fallback. Organizer listing `organizerId` can supply absent detail ID only. Convert native organizer ID to text, scheduled time to UTC, and `isOnline` to an event-mode string. Distinguish reported participants and observed standings. No verified location or actual event dates. |
| Standing | Standing `placing`, `record.{wins,losses,ties}`, `drop`, `deck.{id,name}`, and presence/shape of `decklist` | Preserve all standing rows and snapshot positions. Positive native placements or explicit null, with omission when absent. Counters and drop marker remain source observations. Decklist states are missing, null, empty, invalid or present. Player fields are omitted. |
| Deck | Present non-null `decklist` node from the standing | Use standing snapshot and deck-node location for identity. Retain malformed or empty nodes. Counts summarize observed array categories. Structural, quantity, size and legality checks remain separate. |
| Deck card | Each element under a deck category array, with `name`, `set`, `number`, `count` | Preserve even malformed elements as typed observations with an exact pointer. Keep name/set/number strings unchanged. Validate quantity as a positive native integer without coercion. No merging of repeated entries. |
| Source printing | Eligible card entries with usable set + collector number, scoped by provider and game | Keep a deterministic representative evidence reference, count of observations and names, and up to five exact distinct labels in deterministic order. Conflicting labels remain a warning. The full lineage remains available through referring cards. |

Non-identity conflicts generate issue evidence references to both endpoints, retaining independent acquisition timestamps. Future reconciliation can inspect raw values and timing. Unknown completion is informational. Scheduled timestamps, configured phases, standings and deck submissions do not establish finality. Source games, format and platform codes remain exact strings rather than global identifiers. Multilingual values in normalized source fields are preserved.

The H1 run reconciled the five entity counts and 489 distinct card labels to the previous profile. It preserved 24 explicit-null placements and 33 unavailable lists, consisting of eight missing fields and 25 explicit nulls. The 446 lists came from online events. No identity conflicts, non-identity endpoint conflicts or printing name conflicts occurred. [Data-quality findings](limitless_data_quality.md)

