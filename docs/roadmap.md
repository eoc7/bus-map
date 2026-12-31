# Roadmap

| Milestone | Outcome | Status and checks |
| --- | --- | --- |
| 1. Transport data | Download and inspect national and Bus Éireann GTFS, document the scope and produce a repeatable extract | Reconcile route listings, check service dates, stop counts, shapes and references |
| 2. Routes and stops map | Interactive static map with route lines, clickable stops and automatic GitHub Pages review deployment | Check phone and desktop behavior and compare outer termini with the operator map and timetables, especially Annacotty, Corbally and Ardnacrusha |
| 3. Pedestrian network | Cached walk graph and audited stop connections | Built from real OSM data with 295 of 296 eligible stops linked. Connected components and stop exceptions documented |
| 4. Accessibility | Network travel times and a prototype grid or surface | Built and validated a 50 m grid against the real GTFS and OSM snapshots. Independent journey and field checks remain due |
| 5. Accessibility website | Combine the validated layers with a legend, data dates and attribution | Walking layer, legend and data dates added to the existing map review. Wider publication follows field review |
| Later | Route selection, timetable frequency and destination accessibility, followed by population coverage and network planning | Agree definitions and evaluate each feature independently |

Run milestones 3 and 4 locally from versioned source archives. Keep data refresh and review separate from web deployment. The review map serves a projected walking image, with the grid and sources available for inspection.

The [31 December 2026 validation snapshot](accessibility.md#31-december-2026-validation-snapshot) records the first real-data results.
