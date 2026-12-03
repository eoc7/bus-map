# Limerick Bus Map

An interactive map to help people in greater Limerick estimate the walk to a city bus stop. The current prototype shows validated city routes and stops with route selection, stop search and boarding information. Walking accessibility is a later milestone.

- [Product requirements](docs/requirements.md)
- [Roadmap](docs/roadmap.md)
- [Data sources and attribution](docs/data_sources.md)
- [First GTFS exploration](docs/gtfs_exploration.md)
- [Working decisions](docs/decisions.md)

## Run the routes-and-stops map

Generate website data from a reviewed extract, then serve the static files locally. The commands below use the extract from the example in the next section.

```bash
python3 scripts/export_map.py data/processed/limerick-review
python3 -m http.server 3000 --bind 127.0.0.1 --directory website
```

Open [localhost:3000](http://localhost:3000/). Select a route to isolate it and see scheduled headsigns. Use **Stops** to search the current selection by name or stop ID. Stop details show every qualifying route at that stop and whether it allows boarding in the observation window. The map uses Leaflet 1.9.4 and loads OpenStreetMap tiles on demand.

## Reproduce the GTFS exploration

Use Python 3.10+ and curl. The inspection and extraction script uses the Python standard library. Run from the repository root. Skip the download if the archive you want to inspect is already cached.

```bash
mkdir -p data/raw data/processed
curl --fail --location --show-error --dump-header data/raw/GTFS_Bus_Eireann.headers \
  --output data/raw/GTFS_Bus_Eireann.zip.part \
  https://www.transportforireland.ie/transitData/Data/GTFS_Bus_Eireann.zip &&
mv data/raw/GTFS_Bus_Eireann.zip.part data/raw/GTFS_Bus_Eireann.zip

python3 scripts/explore_gtfs.py data/raw/GTFS_Bus_Eireann.zip \
  --start 2026-12-03 --days 14 --output data/processed/limerick-review \
  --source-url https://www.transportforireland.ie/transitData/Data/GTFS_Bus_Eireann.zip
```

The example dates match the first investigation. For a fresh download, use a start date within the new timetable period and a new output directory. Review `summary.json` for service dates and coverage before using the extract. The optional `--source-url` records the download URL in the summary.

The same command accepts the national archive. Its larger tables take longer to scan and provide a national cross-check. If shell downloads are unavailable, download either ZIP from the [official TFI data page](https://www.transportforireland.ie/transitData/PT_Data.html) in a browser and place it in `data/raw/`. Keep the ZIP intact. Raw archives and processed outputs are ignored by Git.

The map exporter expects a current extract with active shape IDs in its summary. If you have an older extract, rerun the inspection command to a new directory first.
