# Data source investigation

[Limitless H1 data quality](limitless_data_quality.md) · [Data dictionary](limitless_data_dictionary.md)

The primary tournament source is [Limitless TCG](limitless_tcg.md). Its
[endpoint and schema inventory](limitless_api_schema.md) records the current
findings. Routine ingestion is disabled in the source registry.

The shift to Pokémon TCG and documented API access defers the Riftbound
investigations. The original notes are preserved for
[RiftDecks](riftdecks.md), [Riftools](riftools.md), [OpenRift](openrift.md),
and [RiftHunt](rifthunt.md).

Confirmed access covers anonymous documented Play calls tested for the recent
10-entry sample. The advertised quota was 50 requests per 300 seconds.
Historical pagination, event completion and wider championship coverage
remain unverified. The main Limitless results database is a separate
collection. Long-term retention and redistribution rights remain unresolved.
The [acquisition strategy](../architecture/acquisition_extension_strategy.md)
defines the up-to-300-entry pilot and conditional historical expansion. Card
catalogs and market prices remain external dependencies awaiting source review.
## Focused card adoption sources

Use the [focused source confirmation](card_adoption_sources.md) for active catalog, decklist and optional price decisions.
