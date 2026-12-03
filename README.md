# Limerick Bus Map

An interactive map to help people in greater Limerick estimate the walk to a city bus stop. The current prototype shows validated city routes and stops with route selection, stop search and boarding information. Walking accessibility is a later milestone.

- [Product requirements](docs/requirements.md)
- [Roadmap](docs/roadmap.md)
- [Data sources and attribution](docs/data_sources.md)
- [First GTFS exploration](docs/gtfs_exploration.md)
- [Working decisions](docs/decisions.md)

## Review the routes-and-stops map

Use [the GitHub Pages review URL](https://eoc7.github.io/bus-map/) once Pages has deployed. Changes to `website/` on `feature/limerick-city-bus-map` trigger a deployment to this same URL. Check [GitHub Actions](https://github.com/eoc7/bus-map/actions/workflows/pages.yml) for deployment status.

Select a route to isolate it and see scheduled headsigns. Use **Stops** to search the current selection by name or stop ID. Stop details show every qualifying route at that stop and whether it allows boarding in the observation window. The site serves its own scripts, styles, Leaflet 1.9.4 and map data. It loads OpenStreetMap tiles on demand.

Repository setup requires **Settings → Pages → Build and deployment → Source → GitHub Actions**. If the `github-pages` environment restricts deployment branches, allow `feature/limerick-city-bus-map` in its deployment branch policy. The source repository is private. GitHub Pages hosting from a private personal repository requires an eligible plan, such as GitHub Pro, and the published site is ordinarily public. [GitHub Pages publishing settings](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [GitHub Pages and site visibility](https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages)

## Local checks and debugging

The committed `website/data/network.json` contains the reviewed snapshot. Run these commands from a checkout to test or debug the site without downloading GTFS.

```bash
node --check website/app.js
python3 -m json.tool website/data/network.json > /dev/null
python3 -m http.server 3000 --bind 127.0.0.1 --directory website
```

The debug server serves [localhost:3000](http://localhost:3000/).

## Refresh the map data separately

Use Python 3.10+ and curl. The inspection and extraction scripts use the Python standard library. Run from the repository root. Reuse a cached archive for reproducing the same snapshot. For a fresh snapshot, download the source again. Caches may be absent in a new Codex session.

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

The example dates match the first investigation. For a fresh download, use a start date within the new timetable period and a new output directory. Review `summary.json` for service dates and coverage before using the extract. Supply `--source-url` so the final export carries the source URL alongside the archive SHA-256, feed version and dates.

The same command accepts the national archive. Its larger tables take longer to scan and provide a national cross-check. If shell downloads are unavailable, download either ZIP from the [official TFI data page](https://www.transportforireland.ie/transitData/PT_Data.html) in a browser and place it in `data/raw/`. Keep the ZIP intact. Raw archives and processed outputs are ignored by Git.

After reviewing the extract, regenerate `website/data/network.json` and commit it as the data refresh.

```bash
python3 scripts/export_map.py data/processed/limerick-review
```

The map exporter expects an extract with active shape IDs in its summary. If you have an older extract, rerun the inspection command to a new directory first.
