# Working decisions

| Topic | Initial approach |
| --- | --- |
| City route scope | Start from the operator's city list. Confirm both the operator and the public route label in the feed, then review the resulting route IDs, patterns and termini. See the [exploration](gtfs_exploration.md) for exceptions. |
| Timetable storage | Cache downloaded ZIPs and filtered relational CSV outside Git. Treat the cache as disposable across sessions. Preserve fields and relationships in the reproducible pipeline. Commit only the website-ready JSON with feed metadata and provenance. The file-based pipeline needs no database or external storage at the current scale. |
| Observation window | Use a configurable 14-day window to summarize active coverage. Preserve all selected timetable rows for future analysis, including service exceptions and times after midnight. |
| Website | Serve a static Leaflet page with committed route and stop GeoJSON bundled in one JSON file. Sort points by numeric shape sequence and retain every active shape variant. Use standard OpenStreetMap raster tiles on demand for the prototype. Check the provider's suitability before wider distribution. |
| Review and deployment | GitHub Actions packages the existing `website/` directory on changes to the current review branch. GitHub Pages serves a single project URL for mobile review before merge. Only the selected review branch deploys while this workflow is in use. Revisit the publishing branch when promoting the reviewed site to `main`. |
| Data refreshes | Acquire and review a new feed explicitly. Regenerate and commit the website export in a data refresh. Website checks and deployment read the committed file directly. |
| Accessibility | Prototype multi-source shortest paths on a pedestrian graph. Assess an Irish metric CRS, roughly 25–50 m sampling and a provisional walking speed of 4.8 km/h against real journeys before committing to them. |
