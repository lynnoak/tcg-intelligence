# Metric data requirements

Use [observed Limitless Play paths](../data_sources/limitless_api_schema.md) as evidence for source fields. Paths are relative to the named entity, with deck item fields relative to each category item. A dash marks an unverified, external or internally derived value. Normalized field names describe a future design. R means required for a calculation when applicable, O means optional enrichment. Nullable fields can still be required data dependencies. Group IDs link each field to the corresponding KPI set below. Bundles describe scope and may contain alternate or conditional fields.

| KPI | Required field bundles |
| --- | --- |
| B1-001 | [T](#t) |
| B1-002 | [T](#t), [N](#n) |
| B1-003 | [T](#t), [N](#n) |
| B1-004 | [T](#t), [N](#n) |
| B1-005 | [T](#t), [N](#n) |
| B1-006 | [T](#t), [N](#n) |
| B1-007 | [T](#t), [H](#h) |
| B1-008 | [T](#t), [N](#n), [H](#h) |
| B1-009 | [T](#t), [I](#i) |
| B1-010 | [T](#t), [I](#i), [H](#h) |
| B2-001 | [T](#t), [I](#i), [H](#h) |
| B2-002 | [T](#t), [I](#i), [H](#h) |
| B2-003 | [T](#t), [I](#i), [H](#h) |
| B2-004 | [T](#t), [I](#i), [H](#h) |
| B2-005 | [T](#t), [I](#i), [H](#h) |
| B2-006 | [T](#t), [I](#i), [H](#h) |
| B2-007 | [T](#t), [I](#i), [H](#h) |
| B2-008 | [T](#t), [I](#i), [H](#h) |
| B2-009 | [T](#t), [I](#i), [H](#h) |
| B3-001 | [T](#t), [F](#f) |
| B3-002 | [T](#t), [F](#f), [N](#n) |
| B3-003 | [T](#t), [F](#f), [H](#h) |
| B3-004 | [T](#t), [M](#m) |
| B3-005 | [T](#t), [M](#m), [N](#n) |
| B3-006 | [T](#t), [O](#o) |
| B3-007 | [T](#t), [O](#o), [N](#n) |
| B3-008 | [T](#t), [O](#o) |
| B3-009 | [T](#t), [O](#o) |
| B3-010 | [T](#t), [M](#m) |
| B3-011 | [T](#t), [G](#g) |
| B3-012 | [T](#t), [G](#g) |
| B3-013 | [T](#t), [G](#g), [H](#h) |
| B3-014 | [T](#t), [G](#g), [N](#n) |
| B4-001 | [T](#t), [S](#s) |
| B4-002 | [T](#t), [S](#s) |
| B4-003 | [T](#t), [S](#s), [J](#j) |
| B4-004 | [T](#t), [S](#s), [J](#j) |
| B4-005 | [T](#t), [S](#s), [J](#j) |
| B4-006 | [T](#t), [S](#s) |
| B4-007 | [T](#t), [S](#s) |
| B4-008 | [T](#t), [S](#s) |
| B4-009 | [T](#t), [S](#s), [H](#h) |
| B4-010 | [T](#t), [S](#s), [H](#h) |
| B5-001 | [T](#t), [S](#s), [J](#j), [N](#n) |
| B5-002 | [T](#t), [S](#s), [J](#j), [N](#n) |
| B5-003 | [T](#t), [S](#s), [J](#j), [N](#n) |
| B5-004 | [T](#t), [S](#s), [J](#j), [N](#n) |
| B5-005 | [T](#t), [S](#s), [J](#j), [R](#r) |
| B5-006 | [T](#t), [S](#s), [J](#j), [R](#r) |
| B5-007 | [T](#t), [S](#s), [J](#j), [N](#n), [H](#h) |
| B5-008 | [T](#t), [S](#s), [J](#j), [X](#x) |
| B5-009 | [T](#t), [S](#s), [J](#j), [X](#x) |
| B5-010 | [T](#t), [S](#s), [J](#j), [X](#x), [H](#h) |
| B5-011 | [T](#t), [S](#s), [J](#j), [X](#x), [I](#i), [H](#h) |
| B6-001 | [T](#t), [N](#n), [H](#h), [L](#l) |
| B6-002 | [T](#t), [H](#h), [L](#l) |
| B6-003 | [T](#t), [I](#i), [H](#h), [L](#l) |
| B6-004 | [T](#t), [S](#s), [H](#h), [L](#l) |
| B6-005 | [T](#t), [S](#s), [H](#h), [L](#l) |
| B6-006 | [T](#t), [S](#s), [H](#h), [L](#l) |
| B6-007 | [T](#t), [N](#n), [H](#h), [L](#l) |
| B6-008 | [T](#t), [N](#n), [H](#h), [L](#l) |
| C1-001 | [T](#t), [D](#d), [K](#k) |
| C1-002 | [T](#t), [D](#d), [K](#k) |
| C1-003 | [T](#t), [D](#d), [K](#k) |
| C1-004 | [T](#t), [D](#d), [K](#k) |
| C1-005 | [T](#t), [D](#d), [K](#k), [J](#j) |
| C1-006 | [T](#t), [D](#d), [K](#k), [J](#j) |
| C1-007 | [T](#t), [D](#d), [K](#k), [S](#s) |
| C1-008 | [T](#t), [D](#d) |
| C1-009 | [T](#t), [D](#d), [K](#k), [H](#h) |
| C1-010 | [T](#t), [D](#d), [K](#k), [H](#h) |
| C2-001 | [T](#t), [D](#d), [K](#k) |
| C2-002 | [T](#t), [D](#d), [K](#k) |
| C2-003 | [T](#t), [D](#d), [K](#k), [J](#j) |
| C2-004 | [T](#t), [D](#d), [K](#k) |
| C2-005 | [T](#t), [D](#d), [K](#k), [C](#c) |
| C2-006 | [T](#t), [D](#d), [K](#k), [H](#h), [L](#l) |
| C2-007 | [T](#t), [D](#d), [K](#k), [H](#h), [L](#l) |
| C2-008 | [T](#t), [D](#d), [K](#k), [C](#c), [H](#h), [L](#l) |
| C2-009 | [T](#t), [D](#d), [K](#k), [H](#h), [L](#l) |
| C2-010 | [T](#t), [D](#d), [K](#k), [H](#h), [L](#l) |
| C2-011 | [T](#t), [D](#d), [K](#k), [H](#h), [L](#l) |
| C2-012 | [T](#t), [D](#d), [K](#k), [H](#h), [L](#l) |
| C3-001 | [C](#c), [V](#v) |
| C3-002 | [C](#c), [V](#v), [H](#h) |
| C3-003 | [C](#c), [V](#v), [H](#h) |
| C3-004 | [C](#c), [V](#v), [H](#h) |
| C3-005 | [C](#c), [V](#v) |
| C3-006 | [C](#c), [V](#v) |
| C3-007 | [C](#c), [V](#v) |
| C3-008 | [C](#c), [V](#v) |
| C3-009 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v), [H](#h) |
| C3-010 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v), [H](#h) |
| C3-011 | [C](#c), [V](#v), [H](#h), [L](#l) |
| C3-012 | [C](#c), [V](#v), [H](#h) |
| C3-013 | [C](#c), [V](#v), [H](#h) |
| C3-014 | [C](#c), [V](#v), [Y](#y) |
| C3-015 | [C](#c), [V](#v), [Y](#y), [H](#h) |
| C3-016 | [C](#c), [Y](#y), [H](#h) |
| C3-017 | [C](#c), [Y](#y), [H](#h) |
| C3-018 | [C](#c), [Y](#y), [H](#h) |
| C4-001 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v) |
| C4-002 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v), [L](#l) |
| C4-003 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v) |
| C4-004 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v) |
| C4-005 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v) |
| C4-006 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v) |
| C4-007 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v), [S](#s) |
| C4-008 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v), [J](#j) |
| C4-009 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v) |
| C4-010 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v) |
| C4-011 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v), [J](#j), [S](#s) |
| C4-012 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v), [L](#l) |
| C4-013 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v), [H](#h), [L](#l) |
| C4-014 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v), [J](#j), [S](#s), [L](#l) |
| C5-001 | [T](#t), [D](#d), [K](#k), [S](#s) |
| C5-002 | [T](#t), [D](#d), [K](#k), [S](#s) |
| C5-003 | [T](#t), [D](#d), [K](#k), [S](#s) |
| C5-004 | [T](#t), [D](#d), [K](#k), [S](#s) |
| C5-005 | [T](#t), [D](#d), [K](#k), [S](#s) |
| C5-006 | [T](#t), [D](#d), [K](#k) |
| C5-007 | [T](#t), [D](#d), [K](#k), [S](#s) |
| C5-008 | [T](#t), [D](#d), [K](#k), [S](#s), [H](#h) |
| C5-009 | [T](#t), [D](#d), [K](#k), [S](#s) |
| C5-010 | [T](#t), [D](#d), [K](#k), [S](#s), [H](#h) |
| C5-011 | [T](#t), [D](#d), [K](#k), [S](#s) |
| C5-012 | [T](#t), [D](#d), [K](#k), [S](#s), [H](#h) |
| C6-001 | [T](#t), [D](#d), [K](#k), [H](#h) |
| C6-002 | [T](#t), [D](#d), [K](#k), [H](#h) |
| C6-003 | [T](#t), [D](#d), [K](#k), [H](#h) |
| C6-004 | [T](#t), [D](#d), [K](#k), [H](#h) |
| C6-005 | [T](#t), [D](#d), [K](#k), [H](#h) |
| C6-006 | [T](#t), [D](#d), [K](#k), [C](#c), [H](#h), [L](#l) |
| C6-007 | [T](#t), [D](#d), [K](#k), [C](#c), [H](#h), [L](#l) |
| C6-008 | [T](#t), [D](#d), [K](#k), [C](#c), [H](#h), [L](#l) |
| C6-009 | [T](#t), [D](#d), [K](#k), [H](#h) |
| C7-001 | [T](#t), [D](#d), [K](#k) |
| C7-002 | [T](#t), [D](#d), [K](#k), [C](#c) |
| C7-003 | [T](#t), [D](#d), [K](#k), [C](#c), [L](#l) |
| C7-004 | [C](#c), [V](#v) |
| C7-005 | [T](#t), [D](#d), [K](#k), [J](#j), [S](#s) |
| C7-006 | [T](#t), [D](#d), [K](#k), [C](#c) |
| C7-007 | [T](#t), [D](#d), [K](#k), [S](#s), [H](#h) |
| C7-008 | [T](#t), [D](#d), [K](#k), [C](#c), [H](#h), [L](#l) |
| C7-009 | [T](#t), [D](#d), [K](#k), [C](#c), [S](#s), [H](#h), [L](#l) |
| C8-001 | [T](#t), [D](#d), [J](#j) |
| C8-002 | [T](#t), [D](#d), [K](#k), [C](#c), [V](#v) |

## T

Tournament, run and source lineage · date, game, event key, cohort status. Related KPIs B1-001, B1-002, B1-003, B1-004, B1-005, B1-006, B1-007, B1-008, B1-009, B1-010, B2-001, B2-002, B2-003, B2-004, B2-005, B2-006, B2-007, B2-008, B2-009, B3-001, B3-002, B3-003, B3-004, B3-005, B3-006, B3-007, B3-008, B3-009, B3-010, B3-011, B3-012, B3-013, B3-014, B4-001, B4-002, B4-003, B4-004, B4-005, B4-006, B4-007, B4-008, B4-009, B4-010, B5-001, B5-002, B5-003, B5-004, B5-005, B5-006, B5-007, B5-008, B5-009, B5-010, B5-011, B6-001, B6-002, B6-003, B6-004, B6-005, B6-006, B6-007, B6-008, C1-001, C1-002, C1-003, C1-004, C1-005, C1-006, C1-007, C1-008, C1-009, C1-010, C2-001, C2-002, C2-003, C2-004, C2-005, C2-006, C2-007, C2-008, C2-009, C2-010, C2-011, C2-012, C3-009, C3-010, C4-001, C4-002, C4-003, C4-004, C4-005, C4-006, C4-007, C4-008, C4-009, C4-010, C4-011, C4-012, C4-013, C4-014, C5-001, C5-002, C5-003, C5-004, C5-005, C5-006, C5-007, C5-008, C5-009, C5-010, C5-011, C5-012, C6-001, C6-002, C6-003, C6-004, C6-005, C6-006, C6-007, C6-008, C6-009, C7-001, C7-002, C7-003, C7-005, C7-006, C7-007, C7-008, C7-009, C8-001, C8-002.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Tournament details | `id` | String | `source_tournament_id` | Text | No/R | AVAILABLE | Scope to provider and game |
| Tournament details | `name` | String | `tournament_name` | Text | Yes/O | AVAILABLE | Display label |
| Tournament details | `game` | String | `game_id` | Text | No/R | AVAILABLE | Map provider game |
| Tournament details | `format` | String | `format_id` | Text | Yes/O | AVAILABLE | Format is required for format cohorts |
| Tournament details | `date` | String | `scheduled_start_at` | Timestamp UTC | Yes/R | AVAILABLE | Parse offset. A scheduled start supplies no completion evidence |
| Completion evidence | — | — | `actual_end_at` | Timestamp UTC | Yes/O | UNVERIFIED | Require independently verified evidence |
| Completion evidence | — | — | `completion_status` | Enum | No/R | UNVERIFIED | Default unknown. Preserve scheduled, ongoing, completed and cancelled when verified |
| Completion evidence | — | — | `completion_evidence` | Evidence reference | Yes/O | UNVERIFIED | Store provenance, observed time and evidence type |
| Run manifest and lineage | — | — | `source_run_id` | Text | No/R | AVAILABLE | From local manifest run_id |
| Request provenance | — | — | `collected_at` | Timestamp UTC | No/R | AVAILABLE | Response-specific collection time from manifest request utc |
| Local snapshot lineage | — | — | `source_provider` | Text | No/R | AVAILABLE | Configured provider namespace |
| Local snapshot lineage | — | — | `content_hash` | Text | No/R | AVAILABLE | SHA-256 of original bytes for evidence and idempotence |
| Tournament details | `isPublic` | Boolean | `public_visibility` | Boolean | Yes/O | AVAILABLE | Preserve source policy flag |

## N

Reported participant count. Related KPIs B1-002, B1-003, B1-004, B1-005, B1-006, B1-008, B3-002, B3-005, B3-007, B3-014, B5-001, B5-002, B5-003, B5-004, B5-007, B6-001, B6-007, B6-008.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Tournament details | `players` | Integer | `reported_participant_count` | Integer | Yes/R | AVAILABLE | Nonnegative, compare with standing count and retain differences |

## F

Format identifier and game mapping. Related KPIs B3-001, B3-002, B3-003.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Game catalog | `id` | String | `source_game_code` | Text | No/R | AVAILABLE | Resolve observed PTCG |
| Game catalog | `formats` | Object | `format_label` | Text | Yes/O | AVAILABLE | Map format code within game |

## M

Online flag, platform and verified timezone if available. Related KPIs B3-004, B3-005, B3-010.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Tournament details | `isOnline` | Boolean | `event_mode` | Enum | Yes/R | AVAILABLE | True online, false in-person, absent or null unknown |
| Tournament details | `platform` | String or null | `platform` | Text | Yes/O | AVAILABLE | Map catalog platforms. Retain null |
| Time and geography evidence | — | — | `event_timezone` | IANA zone | Yes/O | EXTERNAL_REQUIRED | Use UTC when unavailable |

## O

Organizer key and name. Related KPIs B3-006, B3-007, B3-008, B3-009.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Tournament details | `organizer.id` | Integer | `organizer_id` | Text | Yes/R | AVAILABLE | Provider-scoped identifier |
| Tournament details | `organizer.name` | String | `organizer_name` | Text | Yes/O | AVAILABLE | Display label may change |

## I

Standing and permissioned longitudinal player key. Related KPIs B1-009, B1-010, B2-001, B2-002, B2-003, B2-004, B2-005, B2-006, B2-007, B2-008, B2-009, B5-011, B6-003.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Standings | `player` | String | `player_key` | Key | Yes/R | UNVERIFIED | Permissioned versioned provider-to-canonical mapping. No name matching by default |

## H

Comparable historical windows, coverage and timestamp boundaries. Related KPIs B1-007, B1-008, B1-010, B2-001, B2-002, B2-003, B2-004, B2-005, B2-006, B2-007, B2-008, B2-009, B3-003, B3-013, B4-009, B4-010, B5-007, B5-010, B5-011, B6-001, B6-002, B6-003, B6-004, B6-005, B6-006, B6-007, B6-008, C1-009, C1-010, C2-006, C2-007, C2-008, C2-009, C2-010, C2-011, C2-012, C3-002, C3-003, C3-004, C3-009, C3-010, C3-011, C3-012, C3-013, C3-015, C3-016, C3-017, C3-018, C4-013, C5-008, C5-010, C5-012, C6-001, C6-002, C6-003, C6-004, C6-005, C6-006, C6-007, C6-008, C6-009, C7-007, C7-008, C7-009.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Run and event coverage | — | — | `coverage_window` | Timestamp interval | Yes/R | PARTIAL | Build from verified acquisition boundaries, detect gaps and censoring |

## G

Verified event or regional geography. Related KPIs B3-011, B3-012, B3-013, B3-014.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Authorized location evidence | — | — | `country` | Text | Yes/O | ACCESS_BLOCKED | Tournament ISO country. Player country has different meaning |
| Authorized location evidence | — | — | `city` | Text | Yes/O | ACCESS_BLOCKED | Normalize within verified country |
| Authorized location evidence | — | — | `venue` | Text | Yes/O | ACCESS_BLOCKED | Optional verified venue |

## S

Standing and mapped archetype. Related KPIs B4-001, B4-002, B4-003, B4-004, B4-005, B4-006, B4-007, B4-008, B4-009, B4-010, B5-001, B5-002, B5-003, B5-004, B5-005, B5-006, B5-007, B5-008, B5-009, B5-010, B5-011, B6-004, B6-005, B6-006, C1-007, C4-007, C4-011, C4-014, C5-001, C5-002, C5-003, C5-004, C5-005, C5-007, C5-008, C5-009, C5-010, C5-011, C5-012, C7-005, C7-007, C7-009.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Standing snapshot | — | — | `standing_id` | Key | No/R | PARTIAL | Surrogate with provider/event, source row locator and snapshot lineage |
| Standings | `deck.id` | String | `archetype_id` | Text | Yes/R | PARTIAL | Map versioned classification within provider, game and format |
| Standings | `deck.name` | String | `archetype_name` | Text | Yes/O | PARTIAL | Label separate from identity |

## J

Placement, event completion evidence and event-size cohort. Related KPIs B4-003, B4-004, B4-005, B5-001, B5-002, B5-003, B5-004, B5-005, B5-006, B5-007, B5-008, B5-009, B5-010, B5-011, C1-005, C1-006, C2-003, C4-008, C4-011, C4-014, C7-005, C8-001.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Standings | `placing` | Integer or null | `placement` | Integer | Yes/R | PARTIAL | Accept valid positive rank. Preserve null and flag duplicates |
| Completion evidence | — | — | `verified_result_snapshot` | Key | Yes/R | UNVERIFIED | Refer to completed-event snapshot with provenance |

## R

Match record counters and verified result semantics. Related KPIs B5-005, B5-006.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Standings | `record.wins` | Integer | `wins` | Integer | Yes/R | UNVERIFIED | Verify match versus game, bye and double-loss semantics |
| Standings | `record.losses` | Integer | `losses` | Integer | Yes/R | UNVERIFIED | Verify match result semantics |
| Standings | `record.ties` | Integer | `ties` | Integer | Yes/R | UNVERIFIED | Verify match result semantics |

## X

Match facts, both standings and outcome semantics. Related KPIs B5-008, B5-009, B5-010, B5-011.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Future pairings | — | — | `match_key` | Key | No/R | UNVERIFIED | Require verified match grain and duplicate policy |
| Future pairings | — | — | `participant_standing_keys` | Key pair | Yes/R | UNVERIFIED | Map both sides to event standings |
| Future pairings | — | — | `match_outcome` | Enum | Yes/R | UNVERIFIED | Represent wins, draws, byes and double losses separately |

## L

Product release, platform availability or legality timeline. Related KPIs B6-001, B6-002, B6-003, B6-004, B6-005, B6-006, B6-007, B6-008, C2-006, C2-007, C2-008, C2-009, C2-010, C2-011, C2-012, C3-011, C4-002, C4-012, C4-013, C4-014, C6-006, C6-007, C6-008, C7-003, C7-008, C7-009.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Set and product timeline | — | — | `release_date` | Date | Yes/R | EXTERNAL_REQUIRED | Scope to release type and region |
| Set and platform timeline | — | — | `online_available_from` | Date or timestamp | Yes/O | EXTERNAL_REQUIRED | Scope to platform and region |
| Format legality rules | — | — | `competitive_legal_from` | Date or timestamp | Yes/R | EXTERNAL_REQUIRED | Time-bounded by game, format and region |
| Format legality rules | — | — | `competitive_legal_until` | Date or timestamp | Yes/O | EXTERNAL_REQUIRED | Open-ended for current verified periods |
| Format legality rules | — | — | `legality_status` | Enum | Yes/R | EXTERNAL_REQUIRED | As-of evaluation based on explicit rule evidence |
| Card catalog | — | — | `reprint_relationship` | Key relationship | Yes/O | EXTERNAL_REQUIRED | Verify equivalence and release timeline |

## D

Deck and card entries, availability, category, quantity and completeness. Related KPIs C1-001, C1-002, C1-003, C1-004, C1-005, C1-006, C1-007, C1-008, C1-009, C1-010, C2-001, C2-002, C2-003, C2-004, C2-005, C2-006, C2-007, C2-008, C2-009, C2-010, C2-011, C2-012, C3-009, C3-010, C4-001, C4-002, C4-003, C4-004, C4-005, C4-006, C4-007, C4-008, C4-009, C4-010, C4-011, C4-012, C4-013, C4-014, C5-001, C5-002, C5-003, C5-004, C5-005, C5-006, C5-007, C5-008, C5-009, C5-010, C5-011, C5-012, C6-001, C6-002, C6-003, C6-004, C6-005, C6-006, C6-007, C6-008, C6-009, C7-001, C7-002, C7-003, C7-005, C7-006, C7-007, C7-008, C7-009, C8-001, C8-002.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Standings | `decklist` | Object or null | `decklist_available` | Boolean | Yes/R | AVAILABLE | Derived from present usable list. Preserve missing and malformed states |
| Deck snapshot | — | — | `deck_id` | Key | No/R | AVAILABLE | Surrogate by standing snapshot and deck slot |
| Deck snapshot | — | — | `tournament_id` | Key | No/R | AVAILABLE | Reach via standing. No duplicated event fact |
| Entry snapshot | — | — | `card_entry_id` | Key | No/R | AVAILABLE | Use deck snapshot, array category and entry ordinal |
| Standings | `decklist.pokemon[], decklist.trainer[], decklist.energy[]` | Arrays | `card_category` | Enum | Yes/R | AVAILABLE | Derive from group name |
| Deck category item | `name` | String | `card_name` | Text | Yes/O | AVAILABLE | Display label only |
| Deck category item | `count` | Integer | `quantity` | Integer | Yes/R | AVAILABLE | Positive integer |
| Deck entries | — | — | `total_deck_quantity` | Integer | Yes/R | AVAILABLE | Sum valid quantities |
| Deck and format rules | — | — | `decklist_completeness` | Enum | No/R | AVAILABLE | Distinguish unavailable, incomplete, unassessable and quantity-complete |

## K

Source printing and set keys, canonical equivalence when selected. Related KPIs C1-001, C1-002, C1-003, C1-004, C1-005, C1-006, C1-007, C1-009, C1-010, C2-001, C2-002, C2-003, C2-004, C2-005, C2-006, C2-007, C2-008, C2-009, C2-010, C2-011, C2-012, C3-009, C3-010, C4-001, C4-002, C4-003, C4-004, C4-005, C4-006, C4-007, C4-008, C4-009, C4-010, C4-011, C4-012, C4-013, C4-014, C5-001, C5-002, C5-003, C5-004, C5-005, C5-006, C5-007, C5-008, C5-009, C5-010, C5-011, C5-012, C6-001, C6-002, C6-003, C6-004, C6-005, C6-006, C6-007, C6-008, C6-009, C7-001, C7-002, C7-003, C7-005, C7-006, C7-007, C7-008, C7-009, C8-002.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Deck category item | `set` | String | `source_set_code` | Text | Yes/R | AVAILABLE | Preserve namespace and original value |
| Deck category item | `number` | String | `source_collector_number` | Text | Yes/R | AVAILABLE | Keep string, including leading zeroes and suffixes |
| Deck category item | `set and number` | Strings | `source_printing_key` | Composite key | Yes/R | AVAILABLE | Add provider and game. Candidate source identity only |
| Deck category item | `set` | String | `source_set_key` | Composite key | Yes/R | AVAILABLE | Provider, game and set namespace for exploratory use |

## C

Verified card catalog, eligible card pool or canonical printing mapping. Related KPIs C2-005, C2-008, C3-001, C3-002, C3-003, C3-004, C3-005, C3-006, C3-007, C3-008, C3-009, C3-010, C3-011, C3-012, C3-013, C3-014, C3-015, C3-016, C3-017, C3-018, C4-001, C4-002, C4-003, C4-004, C4-005, C4-006, C4-007, C4-008, C4-009, C4-010, C4-011, C4-012, C4-013, C4-014, C6-006, C6-007, C6-008, C7-002, C7-003, C7-004, C7-006, C7-008, C7-009, C8-002.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Catalog and identity crosswalk | — | — | `canonical_printing_id` | Key | Yes/R | EXTERNAL_REQUIRED | Require validated mapping with confidence, evidence and revision |
| Catalog and identity crosswalk | — | — | `gameplay_card_id` | Key | Yes/R | EXTERNAL_REQUIRED | Map printings to verified gameplay-equivalent identity |
| Card catalog | — | — | `card_set_id` | Key | Yes/R | EXTERNAL_REQUIRED | Map to canonical set dimension |
| Card catalog | — | — | `set_name` | Text | Yes/O | EXTERNAL_REQUIRED | Version labels |
| Card catalog | — | — | `collector_number` | Text | Yes/O | EXTERNAL_REQUIRED | Keep string at canonical printing grain |
| Card catalog | — | — | `catalog_card_name` | Text | Yes/O | EXTERNAL_REQUIRED | Version canonical display label and language |
| Card catalog | — | — | `catalog_card_category` | Enum | Yes/R | EXTERNAL_REQUIRED | Map game-specific category |
| Card catalog | — | — | `rarity` | Text | Yes/O | EXTERNAL_REQUIRED | Printing-level property |
| Card catalog | — | — | `mechanic` | Tag set | Yes/O | EXTERNAL_REQUIRED | Explicit multi-tag policy and taxonomy version |
| Card catalog | — | — | `regulation_mark` | Text | Yes/O | EXTERNAL_REQUIRED | Requires format-specific legality translation |
| Card catalog | — | — | `language` | Text | Yes/O | EXTERNAL_REQUIRED | Distinguish variants |

## V

Market product, comparable price observations and price coverage. Related KPIs C3-001, C3-002, C3-003, C3-004, C3-005, C3-006, C3-007, C3-008, C3-009, C3-010, C3-011, C3-012, C3-013, C3-014, C3-015, C4-001, C4-002, C4-003, C4-004, C4-005, C4-006, C4-007, C4-008, C4-009, C4-010, C4-011, C4-012, C4-013, C4-014, C7-004, C8-002.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Market product mapping | — | — | `market_product_id` | Key | Yes/R | EXTERNAL_REQUIRED | Scope to marketplace and provider |
| Market product mapping | — | — | `canonical_printing_id` | Key | Yes/R | EXTERNAL_REQUIRED | Validate printing variant match |
| Authorized pricing feed | — | — | `marketplace` | Text | No/R | EXTERNAL_REQUIRED | Keep observed market separate |
| Authorized pricing feed | — | — | `price` | Decimal | Yes/R | EXTERNAL_REQUIRED | Absent remains unknown. Reject invalid observations |
| Authorized pricing feed | — | — | `currency` | Currency code | No/R | EXTERNAL_REQUIRED | Require as-of FX evidence if converting |
| Authorized pricing feed | — | — | `price_type` | Enum | No/R | EXTERNAL_REQUIRED | Separate listing, reference and realized prices |
| Authorized pricing feed | — | — | `observed_at` | Timestamp UTC | No/R | EXTERNAL_REQUIRED | Quote time for as-of join. Preserve ingestion timestamp separately |
| Market product mapping | — | — | `card_condition` | Text | Yes/R | EXTERNAL_REQUIRED | Explicit unknown category or exclude from comparable strata |
| Market product mapping | — | — | `market_language` | Text | Yes/R | EXTERNAL_REQUIRED | Require eligible language according to policy |
| Market product mapping | — | — | `variant` | Text | Yes/R | EXTERNAL_REQUIRED | Separate treatment, foil and alternate art |
| Authorized pricing feed | — | — | `source_url` | URL | Yes/O | EXTERNAL_REQUIRED | Evidence reference with secrets removed |

## Y

Authorized commercial quantities or transaction and inventory history. Related KPIs C3-014, C3-015, C3-016, C3-017, C3-018.

| Source entity | Observed path | Observed type | Proposed field | Normalized type | Nullable / need | Readiness | Mapping and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Commercial dataset | — | — | `transaction_volume` | Integer | Yes/O | ACCESS_BLOCKED | Optional verified completed quantity |
| Commercial dataset | — | — | `listing_count` | Integer | Yes/O | ACCESS_BLOCKED | Optional observed inventory offers, distinct from units |
| Commercial dataset | — | — | `commercial_activity` | Typed record | Yes/R | ACCESS_BLOCKED | Sealed SKU, inventory position, offer lifecycle, returns and unmet demand as applicable |
