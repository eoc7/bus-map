# Working decisions

| Topic | Initial approach |
| --- | --- |
| City route scope | Start from the operator's city list. Confirm both the operator and the public route label in the feed, then review the resulting route IDs, patterns and termini. See the [exploration](gtfs_exploration.md) for exceptions. |
| Timetable storage | Cache downloaded ZIPs and filtered relational CSV outside Git. Retain dated raw snapshots and relational extracts locally. Back up any snapshot that must remain reproducible. Preserve fields and relationships in the reproducible pipeline. Commit only the website-ready JSON with feed metadata and provenance. The file-based pipeline needs no database or external storage at the current scale. |
| Observation window | Use a configurable 14-day window to summarize active coverage. Preserve all selected timetable rows for future analysis, including service exceptions and times after midnight. |
| Website | Serve a static Leaflet page with committed route and stop GeoJSON bundled in one JSON file. Sort points by numeric shape sequence and retain every active shape variant. Use standard OpenStreetMap raster tiles on demand for the prototype. Check the provider's suitability before wider distribution. |
| Review and deployment | GitHub Actions packages the existing `website/` directory on changes to the current review branch. GitHub Pages serves a single project URL for mobile review before merge. Only the selected review branch deploys while this workflow is in use. Revisit the publishing branch when promoting the reviewed site to `main`. |
| Data refreshes | Acquire and review a new feed explicitly. Regenerate and commit the website export in a data refresh. Website checks and deployment read the committed file directly. |
| Local operation | Use Make, a Python virtual environment and osmium-tool on Ubuntu. Store each download/build in a dated local directory. Advance its `latest` link only after checks pass. Cache builds run offline. |
| Pedestrian data | Use a Geofabrik OSM PBF snapshot and a buffered local osmium extract. Retain OSM node topology, parallel ways, directions and disconnected components. Keep the PBF, graph arrays and stop audit locally. |
| Accessibility | Route towards boarding-eligible stops with one reverse multi-source Dijkstra run. Use EPSG:2157, 50 m cells and 4.8 km/h as configurable defaults. Restrict connectors with mapped barriers and distance limits. Store band codes in a row-encoded JSON grid and exact estimates locally. |
