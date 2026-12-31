# Data sources

## National Transport Authority static GTFS

TFI publishes a public static timetable. The linked downloads require no API key. The national open-data catalogue lists a daily update frequency. The NTA says static updates may occur daily and GTFS IDs can change between generations. Record the snapshot hash and service window at each refresh. [TFI transport data](https://www.transportforireland.ie/transitData/PT_Data.html) · [Irish open-data catalogue](https://data.gov.ie/dataset/nta-gtfs) · [NTA feed update notes](https://www.nationaltransport.ie/news/attention-developers-upgrade-to-gtfs-realtime-api/)

| Download | Use |
| --- | --- |
| [All operators ZIP](https://www.transportforireland.ie/transitData/Data/GTFS_All.zip) | Cross-operator coverage and route-number collision checks |
| [Operator index CSV](https://www.transportforireland.ie/transitData/Data/GTFS%20Operator%20Files.csv) | Discover official operator feeds |
| [Bus Éireann ZIP](https://www.transportforireland.ie/transitData/Data/GTFS_Bus_Eireann.zip) | Smaller input for the proposed initial scope |

The static data is licensed under CC BY 4.0 with attribution to the National Transport Authority. For map exports, credit “National Transport Authority, GTFS Schedule (via Transport for Ireland)”, provide the source and licence links, and indicate that the feed was filtered for Limerick and transformed for display. [TFI conditions of use](https://www.transportforireland.ie/transitData/PT_Data.html) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Use the [Bus Éireann city listing](https://www.buseireann.ie/routes-pages/limerick-city-services) and [TFI Limerick network page](https://www.transportforireland.ie/plan-a-journey/network-maps/limerick-city-bus-services/) to review scope and service patterns. The registered [NTA developer portal](https://developer.nationaltransport.ie/) supports real-time data, a separate source outside the initial milestone.

## Pedestrian network and basemap

The routing pipeline downloads the Ireland and Northern Ireland PBF from Geofabrik and uses osmium-tool to retain a buffered greater Limerick extract. The raw manifest records the requested and resolved URLs, timestamp and sequence of the OSM replication snapshot, retrieval time, file size and SHA-256. The walking grid is derived from OpenStreetMap and GTFS. Credit “© OpenStreetMap contributors” and link to ODbL attribution and licensing information when presenting it, alongside the NTA credit. Before publishing the walking layer, confirm the applicable ODbL distribution obligations and how the corresponding source or database alterations will be made available to recipients. Preserve the actual input PBF since Geofabrik rotates historical downloads. [OSM copyright and licence](https://www.openstreetmap.org/copyright) · [OSM tile policy](https://operations.osmfoundation.org/policies/tiles/) · [Geofabrik Ireland and Northern Ireland](https://download.geofabrik.de/europe/ireland-and-northern-ireland.html)

The routes-and-stops prototype uses the standard OpenStreetMap raster endpoint with visible attribution and regular browser caching. The route and stop layers come from NTA GTFS and remain available if the basemap fails. Leaflet 1.9.4 is served locally with its BSD licence in the vendor directory. [OSM tile policy](https://operations.osmfoundation.org/policies/tiles/) · [Leaflet licence](https://github.com/Leaflet/Leaflet/blob/v1.9.4/LICENSE)
