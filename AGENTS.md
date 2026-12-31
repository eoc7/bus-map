# Working on Limerick Bus Map

- Read the [requirements](docs/requirements.md), [roadmap](docs/roadmap.md) and [working decisions](docs/decisions.md) before changing scope.
- Validate route scope against official references and a dated GTFS snapshot. Treat IDs as strings scoped to their feed and version. Review route match failures and stop extent before publishing refreshed data.
- Keep raw source archives and intermediate extracts out of Git. Commit only the generated website-ready data under `website/data/`. Keep its source URL, snapshot and service dates, archive hash and reproducible export scripts.
- Reuse local data caches when available. Assume a fresh checkout or Codex session has only tracked files. Routine website changes, checks and deployment must work with the committed map data.
- Preserve route, trip, stop-time, stop, calendar and shape relationships as available. Keep directional stop IDs even when names or coordinates are shared.
- Keep the data pipeline independent of the map UI. Prefer a reproducible local command and discuss substantial product or architecture choices with the user.
- When changing extraction logic, run the documented command against a real cached feed when available. Run `make validate` for a pedestrian or accessibility rebuild and review its geographic checks and stop audit. Check the report for scope, service dates and references. Describe any verification gaps.
- Keep data refreshes separate from website changes. Refresh the committed export explicitly after reviewing changes in stops, routes and coverage.
- Use the GitHub Pages review URL as the primary handoff. Keep the site self-contained apart from necessary services such as basemap tiles. Check mobile layout, touch navigation, search and stop details when changing the interface.
