# Limitless Play API endpoint inventory

Reviewed on 2026-12-10. All routes below use GET and are relative to
`https://play.limitlesstcg.com/api`. Optional authentication for public data uses
`X-Access-Key` or the `key` query parameter. Phase 0.2.1 used neither.
[Authentication guide](https://docs.limitlesstcg.com/developer.html)

| Route | Access | Parameters and pagination | Response and project use | Live validation |
| --- | --- | --- | --- | --- |
| `/games` | Anonymous | No endpoint-specific filters or pagination documented | Array of game records with ID, display name, format and platform maps, and metagame support. Resolves identifiers. | 1 response |
| `/tournaments` | Anonymous | Optional `game`, `format`, `organizerId`, `limit`, `page`. Default limit 50. | Array with tournament ID, game, format, title, scheduled start and participant count. Also returned `organizerId`. Used for discovery. | 1 response |
| `/tournaments/{id}/details` | Anonymous | Tournament ID path parameter. No pagination or endpoint-specific query parameters documented. | Object with list information plus organizer ID/name/optional logo, platform, visibility, event mode, submission flag, multideck flag, phases with number/type/rounds/match mode, and optional bans and rules. | 10 responses |
| `/tournaments/{id}/standings` | Anonymous | Tournament ID path parameter. No pagination or endpoint-specific query parameters documented. | Array with player ID/name/country, placement, W/L/T record, archetype, game-specific decklist, drop round, and optional multideck fields. Supplies Top 16 and decklists. | 10 responses |
| `/tournaments/{id}/pairings` | Anonymous | Tournament ID path parameter. No pagination or endpoint-specific query parameters documented. | Match array with round, phase, table or bracket match label, player IDs, winner, optional individual games and multideck bans. Relevant to future matchup analysis. | Documentation only |
| `/games/{id}/decks` | Approved key | Game ID path parameter. No pagination or endpoint-specific filters documented. | Array of mutable archetype rules with identifier, name, card criteria, priority, variants, icons and generation. Relevant to future archetype work. | Documentation only |

[Official tournament routes](https://docs.limitlesstcg.com/developer/tournaments.html) ·
[Official game routes](https://docs.limitlesstcg.com/developer/games)

The docs direct callers to rate-limit response headers. For every tested route
the advertised anonymous quota was 50 requests per 300 seconds. Bucket sharing
and limits on the two untested routes are unverified.

## Observed PTCG structures

The game catalog confirmed `PTCG` as Pokémon TCG. Its formats include Standard,
Expanded, Gym Leader Challenge and historical formats. Platforms were `PTCGL`
(Pokémon TCG Live), `PTCGO` (Pokémon TCG Online), `SIM` (Simulator) and `CAM`
(Webcam & Discord).

All ten details objects had tournament ID, title, game, format, scheduled
start, participation count, organizer ID/name, phases, visibility, event mode,
and decklist submission flag. All 13 phase records had a phase number, type,
round count and mode. Online entries had `platform: "PTCGL"` and all three
in-person entries had an explicit null platform. Completion status, end time,
tournament country, city and venue were absent. Every entry was publicly listed.

In the 479 standings records, `placing` was an integer in 455 and explicitly
null in 24. The docs describe placing as final placement. The sample's event
completion and the interpretation of null placements remain unverified.
`record.wins`, `record.losses`, and `record.ties` were integers on every row.
Archetype ID and name were present on 454 rows. Player country was a string
on 460 rows and null on 19. It is the player's selected country. Player
identifiers and display names are omitted from derived outputs.

Observed decklist shape with card values omitted. Each category contains an
array of objects and may contain multiple entries.

```text
{
  "pokemon": [{ "count": integer, "set": string, "number": string, "name": string }],
  "trainer": [{ "count": integer, "set": string, "number": string, "name": string }],
  "energy":  [{ "count": integer, "set": string, "number": string, "name": string }]
}
```

All 2,407 observed Top 16 card entries had these four fields. Card rows had
no dedicated stable identifier or price. The 342 observed set/number pairs
are useful printing keys within this sample. Their stability across sources
is unverified. Preserve collector numbers as strings and accommodate missing
set codes and collector numbers in later samples.
