# Walking grid method and quality review

This grid estimates the walk from each 50 m cell centre to any stop with scheduled city-bus pickup in the selected GTFS window. It uses a constant 4.8 km/h speed. Directional GTFS stops keep their own IDs. Routes and stops have equal weight regardless of timetable frequency.

## Routing

1. Filter the Bus Éireann timetable using the existing city-route, calendar and pickup logic. Project eligible stop positions to Irish Transverse Mercator (EPSG:2157).
2. Pad the stop bounding rectangle on each side by the longest walking-band distance (2,400 m) plus 500 m for display. Round outwards to the grid. Extract OSM for that rectangle plus a 2,600 m routing buffer. A walk within 30 minutes from the display cannot travel far enough to leave the buffered rectangle. Some paths longer than 30 minutes could leave it and return.
3. Build the graph from adjacent nodes along OSM ways. A junction requires a shared OSM node. Bridge and tunnel segments are traversable if foot access allows it. Ground-level connectors cannot snap directly to them. Exclude motorways, motorroads, private or foot-prohibited ways, fords and pedestrian-area outlines. Retain foot-directed ways and detached components. Split nodes with mapped pedestrian closures and locked gates. The model accepts ordinary gates where access is unspecified. Dedicated cycleways and bridleways require explicit public foot access. Walking speed is uniform on all eligible segment types.
4. For each stop, find the nearest usable point on a surface segment within 60 m. Repeat for cell centres within 85 m. Reject straight connectors through mapped water, rivers, canals, streams, drains, ditches, at-grade motorway/trunk roads, rail lines, walls and fences. A connector may touch a linear barrier at the network junction it reaches. Pay each connector's full length.
5. Seed a reverse shortest-path run at both reachable endpoints of each linked stop segment with its partial-edge and connector cost. Add each origin's distance along its edge plus its connector cost. Compare direct travel between positions on the same segment as well. A finite path over 30 minutes is distinct from an unusable connection or a component with no route to a stop.

Conditional access, opening hours, slope, traffic and crossing delays, sidewalk side, surface condition and individual mobility needs are outside the model. The short off-network connectors are estimates drawn from mapped features. Property boundaries and building access are incomplete. An origin with sparse OSM coverage can have no result even where a walk exists. Separately mapped path or plaza crossings require explicit connected ways. Field-review barrier crossings and unusually long stop links before interpreting individual cells.

## Website JSON format

`accessibility.json` schema version 1 defines the grid in projected metres. Use `crs`, `southwest_m` (the outer southwest corner), `cell_size_m`, `width` and `height`. Row zero is the southernmost row. Column zero is the westernmost cell. Every row contains `[code, run_length]` pairs in west-to-east order. A cell centre sits half a cell in from its edges. Transform the projected coordinates to WGS84 for the map.

Code 0 means unknown or unusable. Codes 1–6 default to [0,5], (5,10], (10,15], (15,20], (20,25] and (25,30] minutes. Code 7 means a known path over 30 minutes. For custom bands, read the inclusive upper limits from `band_upper_minutes` and use the next integer for a known path above the final limit. The matching indexed PNG is resampled by nearest cell in Web Mercator and drawn behind the routes and stops. A cell outside the projected extent is transparent. The `web_overlay` object gives the image bounds and legend colors. The `provenance` object records GTFS service dates and feed version, OSM timestamp and archive hashes, source and attribution links, the routing extent and walking parameters.

## Quality report

The pipeline guide and routing source code provide the method for recreating the transformed pedestrian data from the OpenStreetMap snapshot under ODbL. [Pipeline guide](pipeline.md) · [Graph construction](../scripts/pedestrian.py)

Each build writes `quality.json` with the GTFS and graph counts, coverage and reasons for unknown cells, connector distance percentiles, every eligible stop and its snap position or exclusion, geographic check results, and output sizes and hashes. The validation command also checks the row encoding, consistency with GTFS boarding eligibility, configured connection limits and minimum stop connection rate. Check the report for the longest connectors and connections outside the largest network component. The geographic checks are repeatable model checks at representative locations. Independent journey measurements and field checks remain due.

## 31 December 2026 validation snapshot

This run used Geofabrik OSM replication sequence 5010 from 30 December 2026 at 21:21 UTC and TFI GTFS service from 31 December 2026 through 13 January 2027 inclusive. The two archive hashes and resolved source URLs are in the grid. The ten route labels and all 299 stop features match the earlier site snapshot. The refreshed active route shapes increased from 85 to 96.

| Check | Result |
| --- | ---: |
| Walk nodes / segments | 96,733 / 104,853 |
| Tagged bridge segments | 347 |
| Weak components / nodes in largest | 141 / 95,082 |
| Boarding stops linked / eligible | 295 / 296 |
| Linked boarding stops in largest component | 295 |
| Stop connector length, median / 95th percentile / maximum | 3.67 m / 10.03 m / 26.87 m |
| Land or water with no usable estimate | 57,472 cells |
| Known walk up to 30 minutes | 23,600 cells |
| Known walk over 30 minutes | 16,564 cells |
| Geographic checks passed | 11 / 11 |
| Web grid size | 317 × 308 cells, about 88 KB of JSON and an 18 KB map image |

Of the 57,472 cells without an estimate, 1,584 are mapped water, 54,786 have no usable connector, and 1,102 connect to the graph but have no path to a linked boarding stop. This rectangular study extent includes rural land beyond the city. The counts describe sampled cell centres across that whole extent.

One boarding stop, Knockalisheen Rd (`8400B6073601`), has no usable connector in this build. A mapped linear barrier lies within 1 m of the GTFS point. Keep the stop in the transit layer and review its real boarding position and access on the ground. The opposite-direction stop `8400B6074201` is a separate stop.

The model estimates 5.62 minutes for the King John's Castle to Clancy Strand check (1.65 times the straight-line distance). The representative Annacotty village point is 8.72 estimated walking minutes from qualifying city service. The closest city boarding stop by straight-line distance is 548 m away.

A second build from the same raw archives and the cached regional crop reproduced both website JSON files byte for byte. The Cloud run used Python 3.12 and osmium-tool 1.18.0. The uncached build took about 95 seconds and the cached build took about 52 seconds on that machine.
