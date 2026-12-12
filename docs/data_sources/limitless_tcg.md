# Limitless TCG Phase 0.2.1

The [later offline profile](limitless_data_quality.md) rechecked the original H1 hashes, reconciled the Top 16 results below, and extended analysis to all standings and decklists.

**Conditional GO** for further investigation of competitive results on
Limitless Play. Completion semantics, retention and redistribution rights,
and coverage for the intended competition population remain open. The
[endpoint inventory and observed schema](limitless_api_schema.md) records
the access and field details.

## Source and data rights

The main Limitless site curates results including Regionals, International
Championships and Worlds. Limitless Play hosts organizer-run online and
in-person events. The documented API serves Play events. Coverage of the
main site's major physical tournaments is unverified.
[Main results database](https://limitlesstcg.com/tournaments) ·
[Official developer guide](https://docs.limitlesstcg.com/developer.html)

Reviewed the developer documentation, Play terms and privacy policy on
2026-12-10. The docs invite API use and document anonymous access for
tournament data. Higher quotas and deck rules require an approved key for a
legitimate public-facing project. The terms describe rights in contributed
content. No general downstream redistribution license or API-specific
retention period was identified, and no prohibition on this bounded local
inspection was identified. The project keeps original responses and derived
rows in ignored local directories for reproducibility. Raw standings contain
personal information. Confirm applicable retention and sharing rights before
broader use. [Developer guide](https://docs.limitlesstcg.com/developer.html) ·
[Play terms](https://play.limitlesstcg.com/tos) ·
[Privacy policy](https://play.limitlesstcg.com/privacy)

## Live sample

Run `20261210T142049Z-f8e714e7` started at **2026-12-10 14:20:49 UTC**.
It requested the game catalog, one page with `game=PTCG&limit=10`, and
details and standings for each of the 10 returned entries. The API returned
descending scheduled starts with one tie. No format filter was used.

**Sample label** — latest returned PTCG entries in API order, completion
unverified. The first entry already included standings even though its
scheduled start was after collection. Neither the docs nor the payload
confirmed that the list is restricted to completed events. Play can update
standings during an event. Additional pages cannot establish completion
without independent evidence, so only the first page was requested.
[Tournament API docs](https://docs.limitlesstcg.com/developer/tournaments.html) ·
[Organizer procedures](https://docs.limitlesstcg.com/organizer/procedures.html)

All 22 live requests returned HTTP 200 with validated JSON and no retries.
The anonymous policy advertised 50 requests per 300 seconds. Observed
remaining counts ranged from 36 to 49 and the time field from 280 to 300
seconds. Counter values did not decrease monotonically, so bucket behavior
remains unverified. No 429 or Retry-After appeared. An earlier sandboxed
attempt failed to establish a connection and produced a separate failed-run
manifest. Pairings and deck rules were excluded.

## Data quality

- 10 retrieved of 10 requested, with 7 online and 3 in-person events.
  Tournament location fields were absent in all 10. Verified geographic
  coverage is unavailable. The observed formats were 9 Standard and 1 GLC.
- 479 reported participants and 479 standings rows. No event had a count
  mismatch. There were no duplicate discovery IDs, duplicate eligible
  placements, or missing expected Top 16 positions. There were 24 explicitly
  null placements outside the eligible rows across all standings.
- 128 expected and 128 observed Top 16 rows. 97 had decklists
  (75.78% of observed eligible standings). The 31 missing decklists were
  from the three sampled in-person events. All 97 available lists were from
  Standard events and summed to 60 cards. Deck totals measure quantity
  completeness, with legality untested.
- 324 distinct card names and 342 distinct set/collector-number pairs across
  2,407 card entries. Set and number each appeared in 100% of sampled card
  entries. Stable card IDs and prices were unavailable.

The coverage figures describe this sample. Scaling to 300 Play entries is
technically plausible if pagination and historical availability support it.
At 50 entries per page, the working estimate is 607 calls for a game catalog,
six list pages and 600 details/standings requests, before retries. At the
advertised allowance this requires roughly an hour or more with conservative
pacing. Validate historical access, completion evidence, and data rights
before scaling. Major physical events and location-based analysis need
separately verified source coverage.

## Reproducibility

Use `uv run python scripts/investigate_limitless_api.py --limit 10`. The
script creates raw and interim run directories, preserves and hashes validated
JSON bytes, captures failed attempts and response rate limits, and writes the
five inspection outputs. It makes sequential calls at least one second apart,
with a 30-second timeout, at most one retry on selected transient 5xx errors,
and a total budget of 40 attempts. Authentication, denial and 429 responses
terminate the run. The matching `--reuse-run` option replays local validated
responses after checking hashes, with zero network calls.

Ruff lint and format checks passed. All 17 pytest cases passed offline with a
fresh workspace temporary directory after the sandbox denied pytest's
temporary-file operations. The collected run was also replayed successfully
without network requests.

## Tournament sample

Dates below are scheduled starts in UTC. Complete means 60 cards by quantity.

| Tournament ID | Name | Scheduled start (UTC) | Format | Participants | Event mode | Location | Top 16 | Decklists | Complete |
| --- | --- | --- | --- | ---: | --- | --- | ---: | ---: | ---: |
| `6b0ef167e0b5cca158bc19f1` | Rare Candy Club Showdown #55 DELTA REIGN LEGAL | 2026-12-11 01:00 | STANDARD | 218 | Online | Unavailable | 16 | 16 | 16 |
| `6b1a35bc13afd1a674547ca1` | Regular Pods @ BK Secret Shop 12/10/2026 | 2026-12-10 11:00 | STANDARD | 8 | In-person | Unavailable | 8 | 0 | 0 |
| `6b1a005a10f9412be58b99f4` | 🪎Vault Of Games \| 🤯💥Midweek MAYHEM #9 \| FREE | 2026-12-10 03:15 | STANDARD | 46 | Online | Unavailable | 16 | 16 | 16 |
| `6b16e85a10f9412be58b7dec` | REFINE Winter Series Session 2: Happy Honda Days | 2026-12-10 00:30 | STANDARD | 128 | Online | Unavailable | 16 | 16 | 16 |
| `6b16228010f9412be58b79fd` | 🏆 Domino Arena Cup\| T 03 \| Week 13 [CL] | 2026-12-10 00:00 | STANDARD | 11 | Online | Unavailable | 11 | 11 | 11 |
| `6b1427d575e96b8a5f61fe61` | 🇧🇷 Hit Challenge #79 \| TCG Live | 2026-12-09 23:00 | STANDARD | 21 | Online | Unavailable | 16 | 16 | 16 |
| `6b173a9b13afd1a674546534` | Zard-Pokénight #030 | 2026-12-09 22:30 | STANDARD | 9 | Online | Unavailable | 9 | 9 | 9 |
| `6b19ae6810f9412be58b94c4` | 49º Semanal Season 1 GLC | 2026-12-09 22:30 | GLC | 7 | In-person | Unavailable | 7 | 0 | 0 |
| `6b19bc1713afd1a674547799` | Torneo Pebeton #15 | 2026-12-09 21:00 | STANDARD | 18 | In-person | Unavailable | 16 | 0 | 0 |
| `6b19783910f9412be58b9206` | TAVERNA LEAGUE - OFFSEASON #1 | 2026-12-09 20:10 | STANDARD | 13 | Online | Unavailable | 13 | 13 | 13 |
