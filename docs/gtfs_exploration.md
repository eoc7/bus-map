# GTFS exploration, 3 December 2026

The official national archive, Bus Éireann archive and operator index all returned HTTP 200 without credentials. Both archives opened successfully and their GTFS tables were read. The shell's default sandbox could not reach the Cloud proxy. The approved retry reached TFI. The original investigation stored its copies under `data/raw/`. The operator index lists the same URL for Bus Éireann and Bus Éireann Waterford. [TFI transport data](https://www.transportforireland.ie/transitData/PT_Data.html) · [Operator index](https://www.transportforireland.ie/transitData/Data/GTFS%20Operator%20Files.csv)

## Snapshot and archive sizes

| Download | Bytes downloaded | Source HTTP time (UTC, 3 Dec) | HTTP Last-Modified (UTC, 2 Dec) |
| --- | ---: | --- | --- |
| [National ZIP](https://www.transportforireland.ie/transitData/Data/GTFS_All.zip) | 157,803,513 | 21:56:02 | 23:13:48 |
| [Bus Éireann ZIP](https://www.transportforireland.ie/transitData/Data/GTFS_Bus_Eireann.zip) | 50,864,095 | 21:56:14 | 23:13:52 |
| [Operator index CSV](https://www.transportforireland.ie/transitData/Data/GTFS%20Operator%20Files.csv) | 34,773 | 21:56 minute | — |

SHA-256 hashes

- National ZIP: `5f33974b6d645801a221105048a384d2ebbe58dfd7508951f589fd9a2d5b2074`
- Bus Éireann ZIP: `48fd5bea78152645fffaf86f1ac7537411c79714ab74aeaaaa3c311d1c7ef9d1`
- Operator index: `601c285a03bbc2c4b45a6fe6d5262d6e5bcab8b76fd103dc80888c65315479be`

Both feeds declare version `77EDAF30-FE78-4300-BE18-F3C25F5ECB3B` and a feed period of 2 December 2026 through 2 December 2027. The city calendars and exceptions resolve to actual scheduled dates from 1 December 2026 through 24 April 2027 in this snapshot. Use the calendar dates for schedule analysis and the declared feed period for snapshot metadata.

| Archive member | National rows | National uncompressed bytes | Operator rows | Operator uncompressed bytes |
| --- | ---: | ---: | ---: | ---: |
| `agency.txt` | 102 | 7,212 | 2 | 171 |
| `routes.txt` | 831 | 42,793 | 201 | 10,451 |
| `stops.txt` | 14,194 | 868,379 | 4,914 | 306,571 |
| `trips.txt` | 259,314 | 20,982,834 | 119,728 | 10,042,845 |
| `stop_times.txt` | 8,936,600 | 469,593,474 | 3,106,757 | 163,472,835 |
| `calendar.txt` | 343 | 12,674 | 33 | 1,293 |
| `calendar_dates.txt` | 2,401 | 37,575 | 58 | 949 |
| `shapes.txt` | 7,021,900 | 326,199,110 | 2,379,681 | 111,036,219 |
| `feed_info.txt` | 1 | 266 | 1 | 266 |
| `translations.txt` | 14,004 | 705,602 | 4,910 | 245,834 |

The schemas provide the expected joins and also include direction, headsign, pickup/drop-off restrictions and shape sequence. Both feeds lack `frequencies.txt` and supply explicit scheduled trips. The generated JSON records the column names and sizes for every table above. No translations are required for these initial English map labels.

## Recommended city scope

Use the ten routes published in the Bus Éireann city listing as the initial baseline. All ten appear in the TFI schematic and had scheduled city service in the 3–16 December 2026 window. TFI's web text omits 305A, which appears in the schematic and the feed. Keep 313 because the operator lists it as a city route and its Ardnacrusha terminus is within the intended outer coverage. [Bus Éireann city services](https://www.buseireann.ie/routes-pages/limerick-city-services) · [TFI city services](https://www.transportforireland.ie/plan-a-journey/network-maps/limerick-city-bus-services/) · [TFI schematic](https://www.transportforireland.ie/wp-content/uploads/2026/07/Limerick-Leap-Card-A4-Map-ENGLISH-Web.pdf)

| Route | Feed route ID | Trip rows in snapshot | Stops served in window | Stops allowing pickup in window |
| --- | --- | ---: | ---: | ---: |
| 301 | `2_301_c_a` | 1,364 | 73 | 72 |
| 302 | `2_302_c_a` | 835 | 19 | 18 |
| 303 | `2_303_d_b` | 2,246 | 59 | 59 |
| 304 | `2_304_c_b` | 2,369 | 75 | 74 |
| 304A | `2_304A_c_b` | 1,444 | 62 | 61 |
| 305 | `2_305_c_a` | 187 | 21 | 20 |
| 305A | `2_305A_c_a` | 219 | 16 | 15 |
| 306 | `2_306_c_c` | 604 | 31 | 31 |
| 310 | `2_310` | 1,330 | 51 | 49 |
| 313 | `2_313_d_a` | 167 | 27 | 24 |

All ten joined to `agency_id=2` (Bus Éireann) and had `route_type=3`. The national scan found a single match for each of the twelve reviewed labels, including 323 and 343. Future refreshes should keep the operator and route type in the selector, since a route label is a public identifier and the internal ID belongs to a particular snapshot. Stop and shape extent provide independent checks on the match.

Exclude 323 and 343 from the initial city layer. TFI's city page includes 323, and its schematic marks 343. Operator timetables show 323 running to Nenagh or Killaloe and 343 running toward Shannon via Bunratty. In the observation window, 323 had 65 served stops, 50 outside the city stop set. Route 343 had 62, with 58 outside the city stop set. A national scan by shared stop ID also surfaced other regional, airport and intercity routes. Documenting these boundary cases keeps the city-only rule consistent as the network changes. [Bus Éireann 323 timetable](https://www.buseireann.ie/routes-and-timetables/323) · [Bus Éireann 343 timetable](https://www.buseireann.ie/routes-and-timetables/343)

## Extract and coverage checks

- The city extract contains **299 distinct served stop IDs**, all active in the window, across 434 route–stop pairs. All 299 stop IDs have distinct exact coordinate pairs in this snapshot. Keep separate stop IDs for opposite directions.
- **296 distinct stops allow pickup** on at least one qualifying trip in the window. Three are drop-off-only on all their qualifying trips in the window. They are Mungret Park (`8410B0603611`), Father Russell Rd (`8410B311691`) and Tech Park East (`8410B609831`). The city extract has regular and prohibited pickup codes. Show served stops on the transport map and flag pickup restrictions. Use boarding-capable stops as walking destinations.
- **10,765 trip rows and 309,158 stop-time rows** are retained, plus 19 calendar rows and 48 exceptions. In the observation window, 5,097 trip templates operate on at least one date and account for 7,838 trip runs. This counts a trip once on each eligible service date after applying exceptions. The full extract includes 1,768 stop-time rows with at least one time at or after 24:00. Keep those times as GTFS service-day values.
- All selected trips reference one of **85 shapes**. The two archives produced matching city extracts by row, including all 31,469 shape points. The shape member used a different row order, so sort each line by numeric `shape_pt_sequence` when exporting it.
- Active served stops span **52.623752–52.709833°N** and **8.685951–8.538450°W**. Stop names and active route references confirm coverage at Raheen, Dooradoyle, Castletroy, Corbally, Westbury and Ardnacrusha. The stop extent is a starting point for the analysis area.
- Route 304 has an active `Annacotty Ind Est` headsign and qualifying stops reach Tech Park East. The stop IDs named `Annacotty` and `Annacotty Br` are on 323 and absent from the ten-route extract. Review the village and industrial estate on the map before drawing accessibility conclusions.
- A national shared-stop scan also found Bus Feda's route row labelled Galway–Croithlí linked to city stop IDs, with a mix of trip headsigns. The operator advertises a separate Donegal–Limerick timetable. Check trips and stop patterns as well as route names when screening other operators. The shared-stop scan cannot discover a service whose stops share no IDs with the city extract. [Bus Feda timetables](https://busfeda.ie/)
- National route, trip and stop primary keys were unique in the checked snapshot. Selected trip-to-stop-time, stop and service references resolved, as did selected city shape IDs. This is a targeted inspection of one snapshot. Pedestrian access, stop positions in the field and the shapes' fit to the basemap are still unverified.

## Reproduce and build the first map

Use the [pipeline guide](pipeline.md) to reproduce an archived snapshot. For the original exploratory run with either cached ZIP, call `python3 scripts/explore_gtfs.py path/to/feed.zip --start 2026-12-03 --days 14 --output data/processed/first-review --source-url URL`, supplying the matching official archive URL. The script writes the filtered timetable tables plus `route_stops.csv`, which marks active service and pickup eligibility for each route–stop pair. `summary.json` includes the source URL when supplied, archive hash, schemas, matches, trip and stop counts, and review-window dates. The script exits for missing or ambiguous configured city route matches so a refresh cannot silently drop or expand a route. The generated extract is about 18.4 MB on disk.

Use the smaller operator feed for routine local development and repeat the national cross-check when reviewing route scope. For the visual milestone, generate GeoJSON for stops and active trip shapes, group lines by public route, and order shape points by sequence. Show pickup information in stop popups, record the feed date and review the map against published timetables. Check suburban stops, direction variants and the Annacotty boundary before choosing the pedestrian-network extent.
