# Working decisions

| Topic | Initial approach |
| --- | --- |
| City route scope | Start from the operator's city list. Confirm both the operator and the public route label in the feed, then review the resulting route IDs, patterns and termini. See the [exploration](gtfs_exploration.md) for exceptions. |
| Timetable storage | Keep the downloaded ZIP and extract filtered relational CSV for early exploration. Keep source fields and IDs. Evaluate Parquet only if the workflow needs it. |
| Observation window | Use a configurable 14-day window to summarize active coverage. Preserve all selected timetable rows for future analysis, including service exceptions and times after midnight. |
| Website | Serve a static Leaflet page with one generated JSON file containing route and stop GeoJSON. Sort points by numeric shape sequence and retain every active shape variant. Use standard OpenStreetMap raster tiles on demand during development and revisit the provider before a public launch. |
| Accessibility | Prototype multi-source shortest paths on a pedestrian graph. Assess an Irish metric CRS, roughly 25–50 m sampling and a provisional walking speed of 4.8 km/h against real journeys before committing to them. |
