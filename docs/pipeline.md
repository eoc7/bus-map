# Run the data pipeline on Ubuntu

Ubuntu 24.04 LTS provides Python 3.12. Install the system tools, then clone and enter the feature branch.

```bash
sudo apt update
sudo apt install git make python3 python3-venv osmium-tool
git clone --branch feature/limerick-city-bus-map https://github.com/eoc7/bus-map.git
cd bus-map
make setup
```

`make setup` installs pinned Python packages into `.venv` and checks for osmium-tool. Internet access is needed for setup and fresh downloads. Allow at least 2 GB of free disk space for setup, a pair of source archives and working outputs. Retaining multiple fresh snapshots uses about 0.5 GB per pair of downloads. The full-island OSM crop can use several GB of RAM. An 8 GB laptop is a reasonable starting point.

## Download and rebuild

```bash
make download
make rebuild
make validate
```

`make download` downloads the current public TFI Bus Éireann timetable and the Geofabrik Ireland and Northern Ireland OSM extract. Each pair gets a dated directory under `data/raw/` and a `sources.json` manifest. The pipeline switches `data/raw/latest` only when both inputs have been acquired and inspected.

`make rebuild` reads the cached pair and defaults to the GTFS retrieval date in Ireland, including when rebuilding later. Use an explicit `START=YYYY-MM-DD` if reviewing a different window. Pick a date with active service inside the timetable; the default run inspects 14 days. The regional crop is reused for identical OSM archives, crop bounds and osmium-tool versions. The result goes in a dated directory under `data/processed/`. Review `data/processed/latest/quality.json` alongside `gtfs/summary.json` within that run. A failed build prints its directory so you can inspect any results it reached.

To reproduce earlier results, preserve the complete source directory and use its original config and service window. The public URLs serve changing snapshots. Back up the input pair and manifest if you need to repeat a particular run after the upstream files rotate.

```bash
ls -ld data/raw/latest data/raw/20*
make rebuild SNAPSHOT=data/raw/20261231T093444Z-w2674htf START=2026-12-31
make validate
```

Use the directory name from your own cache in the build command. If you have legitimate copies of the upstream files, use the filenames `GTFS_Bus_Eireann.zip` and `ireland-and-northern-ireland.osm.pbf`, then import and rebuild. Match the configured source URLs to the actual files. Specify the service date for imported files because the retrieval date is unknown.

```bash
.venv/bin/python -m scripts.pipeline download --import-dir /path/to/archives
make rebuild START=2026-12-31
```

## Change parameters

Edit [config/accessibility.json](../config/accessibility.json), or pass `CONFIG=path/to/copy.json` to Make. It sets the sources, observation window, walking speed, projected CRS, cell size, bands, buffer sizes, maximum connection distances, minimum stop connection rate and geographic checks. [config/limerick_routes.json](../config/limerick_routes.json) controls city route selection. Keep the routing buffer at least the longest band distance at the chosen speed. Rebuild from cache after changing any processing parameter. If you change input URLs, run `make download` to acquire the new sources.

`RAW`, `WORK`, `VENV`, `PYTHON` and `OSMIUM` can override paths and executables. Keep any custom data/cache paths outside Git. `make test` runs offline synthetic checks without a built dataset. `make validate` also verifies the latest successful real build. To inspect an older run or a failed build with a report, use `.venv/bin/python -m scripts.pipeline validate path/to/run`.

## Inspect and promote outputs

- `gtfs/` contains the relational tables, feed summary and service dates. `limerick.osm.pbf` is the regional extract. `graph.npz` contains edge coordinates, endpoint indices, direction, bridge flags and weak component labels. Line coordinates are EPSG:2157 easting/northing by default.
- `grid.npz` stores unrounded minutes and band codes by cell, with NaN for no usable connector (including water) and positive infinity for a usable connection with no route to a stop. `quality.json` records aggregate and per-stop QA, geographic checks, provenance and output hashes.
- `accessibility.json`, `walking.png` and `network.json` are the compact website files. Check provenance, calendar dates, bounds, stop changes, snap outliers, isolated components and geographic results before copying reviewed files into `website/data/`. Keep the accessibility and stop layers on the same GTFS snapshot when displaying them together. Tap **Walking access** in the preview to show the grid as a projected image. See [the grid format and method](accessibility.md).
- Raw sources, the regional extract, QA working files and analysis intermediates belong under ignored `data/raw/` and `data/processed/`. Commit reviewed website data explicitly. No download or rebuild writes into the website.

`make preview` serves the static site at [localhost:3000](http://localhost:3000/). Change `PORT` to use another local port. Stop the server with Ctrl+C. Basemap tiles still use the configured OpenStreetMap tile service.

## Optional runner for restricted download environments

The Cloud verification completed with the same Make targets used on Ubuntu after enabling outbound access for setup and downloads. A GitHub-hosted Ubuntu runner could run `make setup`, `make download`, `make rebuild` and `make validate`, then attach the website data files and quality report as review artifacts. GitHub requires a manually triggered `workflow_dispatch` workflow to be registered on the default branch. The current workflow is for Pages deployment. [GitHub manual workflow runs](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/manually-running-a-workflow)
