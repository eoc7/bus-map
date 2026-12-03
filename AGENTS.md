# Working on Limerick Bus Map

- Read the [requirements](docs/requirements.md), [roadmap](docs/roadmap.md) and [working decisions](docs/decisions.md) before changing scope.
- Validate route scope against official references and a dated GTFS snapshot. Treat IDs as strings scoped to their feed and version. Review route match failures and stop extent before publishing refreshed data.
- Keep source archives and generated data out of Git. Record source URLs, dates, hashes and the settings used to produce any published data.
- Preserve route, trip, stop-time, stop, calendar and shape relationships as available. Keep directional stop IDs even when names or coordinates are shared.
- Keep the data pipeline independent of the map UI. Prefer a reproducible local command and discuss substantial product or architecture choices with the user.
- When changing extraction logic, run the documented command against a real cached feed when available. Check the report for scope, service dates and references. Describe any verification gaps.
