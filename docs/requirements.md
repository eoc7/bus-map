# Product requirements

## Walking accessibility MVP

- Show estimated walking time to the nearest qualifying city bus stop across the greater Limerick urban area. Include the city centre, Castletroy, Annacotty, Raheen, Dooradoyle, Corbally and other areas reached by the qualifying services. Check actual qualifying coverage in each area.
- Derive the analysis extent from qualifying service stops, including termini outside the city boundary. Cover reachable areas up to 30 minutes and show areas beyond that threshold within the display extent. Include extra routing coverage where needed near the edges.
- Follow actual pedestrian routes, including paths, crossings and bridges. Account for the distance from each origin and stop to its connection with the pedestrian network. Preserve barriers and distinguish insufficient data or an unusable network connection from a known walk of more than 30 minutes.
- Present bands of 0–5, 5–10, 10–15, 15–20, 20–25, 25–30 and over 30 minutes. Use clearly defined band boundaries and label times as estimates. A sufficiently detailed grid is acceptable.
- Provide zoom, pan, a readable legend and clickable stops with names and serving routes. Show data freshness and attribution. Keep the walking toggle and collapsible key outside the map, and retain street detail under the walking colours. Support desktop and mobile.
- Limit eligibility to regular local city bus services. Treat qualifying stops equally in the initial calculation, regardless of frequency.

## Data pipeline

- Support independent operation on a personal Ubuntu laptop using local files, Python and Make. Document setup, fresh downloads, cached rebuilds, validation and local website preview.
- Keep source archives, regional OSM extracts, GTFS tables, graph and analysis intermediates outside Git. Keep reproducible source, configuration, documentation and compact website data in Git.
- Use Irish Transverse Mercator (EPSG:2157), 50 m cell centres and a baseline walking speed of 4.8 km/h. Maintain configurable defaults for the walking model, grid, network padding, stop and origin connection limits, and GTFS service window.
- Validate scope, link distances, connectivity and geographic checkpoints. Record input hashes, source dates, licence and attribution, processing parameters and known limitations with each build.

## First visual milestone

Build an interactive map of the validated city services with clickable stops and distinct routes. Use feed shapes where available and verify city-centre, suburban and outer-terminus coverage before adding the walking layer. Deploy the review branch to a consistent GitHub Pages URL. Make it possible to review the map on a phone without running a local server. Check touch navigation, stop details, search and route selection at a narrow viewport.

## Follow-on priorities

1. Recalculate access for selected routes or route combinations.
2. Filter by scheduled service frequency by day and time.
3. Estimate total journey time to selected destinations, covering walking, waiting, ride time and transfers.
4. Calculate population coverage by area, route and service frequency.
5. Explore how changes in stops and routes affect coverage.
