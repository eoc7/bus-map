"""Download versioned inputs, rebuild Limerick datasets, and validate a cached build."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from urllib.request import Request, urlopen
from uuid import uuid4
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from scripts import accessibility, explore_gtfs, pedestrian, walking_image


FILENAMES = {"gtfs": "GTFS_Bus_Eireann.zip", "osm": "ireland-and-northern-ireland.osm.pbf"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data, compact=False):
    with path.open("w", encoding="utf-8") as stream:
        options = {"separators": (",", ":")} if compact else {"indent": 2}
        json.dump(data, stream, ensure_ascii=False, allow_nan=False, **options)
        stream.write("\n")


def new_snapshot(root):
    root.mkdir(parents=True, exist_ok=True)
    label = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return Path(mkdtemp(prefix=f"{label}-", dir=root))


def point_latest(root, directory):
    link = root / f".latest-{uuid4().hex}"
    try:
        link.symlink_to(directory.name, target_is_directory=True)
        link.replace(root / "latest")
    finally:
        link.unlink(missing_ok=True)


def osm_info(osmium, path):
    return json.loads(subprocess.check_output([osmium, "fileinfo", "-j", path]))


def acquire(raw, config, osmium, import_dir=None):
    """Keep complete downloads together and switch latest only when both inputs pass."""
    directory = new_snapshot(raw)
    retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sources = {}
    try:
        for kind, name in FILENAMES.items():
            path = directory / name
            url = config["sources"][kind]
            metadata = {"name": name, "source_url": url, "retrieved_utc": retrieved}
            if import_dir:
                shutil.copyfile(import_dir / name, path)
                metadata["retrieved_utc"] = None
                metadata["imported_utc"] = retrieved
            else:
                print(f"Downloading {url}", flush=True)
                request = Request(url, headers={"User-Agent": "LimerickBusMap/1.0"})
                with urlopen(request, timeout=120) as response, path.open("wb") as stream:
                    size = response.headers.get("Content-Length")
                    shutil.copyfileobj(response, stream)
                    if size is not None and path.stat().st_size != int(size):
                        raise ValueError(f"Incomplete download of {name}")
                    metadata["effective_url"] = response.geturl()
                    metadata["last_modified"] = response.headers.get("Last-Modified")
            if kind == "gtfs":
                with ZipFile(path) as archive:
                    required = {"agency.txt", "routes.txt", "stops.txt", "trips.txt", "stop_times.txt"}
                    if not required.issubset(archive.namelist()):
                        raise ValueError("GTFS archive is missing required tables")
            else:
                options = osm_info(osmium, path)["header"]["option"]
                metadata["osm_timestamp"] = options.get("osmosis_replication_timestamp") or options.get("timestamp")
                metadata["replication_sequence"] = options.get("osmosis_replication_sequence_number")
            metadata.update(bytes=path.stat().st_size, sha256=explore_gtfs.archive_hash(path))
            sources[kind] = metadata
        write_json(directory / "sources.json", sources)
        point_latest(raw, directory)
    except Exception:
        shutil.rmtree(directory)
        raise
    print(f"Cached sources in {directory}")


def crop_osm(source, dest, cache, source_hash, bbox, osmium, tool_version):
    bounds = ",".join(map(str, bbox))
    key = hashlib.sha256(f"{source_hash}|{tool_version}|smart|{bounds}".encode()).hexdigest()
    cached = cache / f"{key}.osm.pbf"
    if not cached.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=cache) as temp:
            regional = Path(temp) / "crop.osm.pbf"
            subprocess.run(
                [osmium, "extract", "-s", "smart", "-b", bounds, "-o", regional, source], check=True,
            )
            regional.replace(cached)
    else:
        print("Reusing the cached regional OSM extract", flush=True)
    dest.hardlink_to(cached)


def build(raw, work, config, osmium, start, snapshot=None):
    accessibility.parameters(config)
    source_dir = snapshot or (raw / "latest").resolve()
    sources = read_json(source_dir / "sources.json")
    for kind, name in FILENAMES.items():
        path = source_dir / name
        if explore_gtfs.archive_hash(path) != sources[kind]["sha256"]:
            raise ValueError(f"Cached {name} differs from its manifest")
    if not start:
        retrieved = sources["gtfs"]["retrieved_utc"]
        if retrieved is None:
            raise ValueError("Imported GTFS requires an explicit START date")
        start = datetime.fromisoformat(retrieved).astimezone(ZoneInfo("Europe/Dublin")).date().isoformat()
    directory = new_snapshot(work)
    try:
        extract = directory / "gtfs"
        subprocess.run(
            [sys.executable, "-m", "scripts.explore_gtfs", source_dir / FILENAMES["gtfs"],
             "--config", config["routes_config"], "--start", start, "--days", str(config["service_days"]),
             "--output", extract, "--source-url", sources["gtfs"]["source_url"]], check=True,
        )
        summary = read_json(extract / "summary.json")
        missing = [row["route_short_name"] for row in summary["city_routes"]
                   if not row["active_trip_templates"]]
        if missing:
            raise ValueError(f"Configured city routes with no trips in the service window: {missing}")
        if summary["missing_shape_ids"]:
            raise ValueError(f"Missing GTFS shapes: {summary['missing_shape_ids']}")
        network = directory / "network.json"
        subprocess.run([sys.executable, "-m", "scripts.export_map", extract,
                        "--output", network], check=True)
        project, inverse = accessibility.projections(config["metric_crs"])
        stops = accessibility.stop_points(extract, project)
        if len(stops) != summary["city_counts"]["unique_active_pickup_stops"]:
            raise ValueError("Boarding stop count differs from GTFS extraction summary")
        # Fail before an expensive OSM crop if a route unexpectedly leaves greater Limerick.
        city_bounds = config["stop_extent_guard_wgs84"]
        west, south, east, north = summary["city_active_stop_bounds_wgs84"]
        if not (city_bounds[0] <= west <= east <= city_bounds[2]
                and city_bounds[1] <= south <= north <= city_bounds[3]):
            raise ValueError(f"Review active stop extent outside greater Limerick: {[west, south, east, north]}")
        display, bbox = accessibility.extents(stops, config, inverse)
        regional = directory / "limerick.osm.pbf"
        tool_version = subprocess.check_output([osmium, "--version"], text=True).splitlines()[0]
        crop_osm(source_dir / FILENAMES["osm"], regional, work / "osm-cache",
                 sources["osm"]["sha256"], bbox, osmium, tool_version)
        print(f"Routing extent WGS84 (west, south, east, north): {bbox}", flush=True)
        graph = pedestrian.read_graph(regional, config["metric_crs"])
        print(f"Routing on {graph.node_count:,} nodes and {len(graph.edges):,} segments", flush=True)
        grid, report = accessibility.analyse(graph, stops, display, project, config, directory)
        grid["provenance"] = {
            "osm": {**sources["osm"], "attribution": "© OpenStreetMap contributors",
                    "licence": "https://www.openstreetmap.org/copyright"},
            "gtfs": {**sources["gtfs"], "feed_info": summary["feed_info"],
                     "service_window": summary["service_window"],
                     "route_scope": summary["config"],
                     "attribution": "National Transport Authority, GTFS Schedule (via Transport for Ireland)",
                     "licence": "https://creativecommons.org/licenses/by/4.0/"},
            "routing_bbox_wgs84": bbox,
            "model": {key: config[key] for key in ("walking_speed_kmh", "stop_snap_m", "origin_snap_m",
                                                   "routing_buffer_m", "display_extra_m")},
        }
        image = directory / "walking.png"
        grid["web_overlay"] = walking_image.render(grid, image)
        grid_path = directory / "accessibility.json"
        write_json(grid_path, grid, compact=True)
        report.update(
            provenance=grid["provenance"],
            config=config,
            tools={
                "osmium_tool": tool_version,
                **{name: version(name) for name in ("numpy", "scipy", "shapely", "pyproj", "osmium")},
            },
            gtfs_counts=summary["city_counts"],
            gtfs_active_stop_bounds_wgs84=summary["city_active_stop_bounds_wgs84"],
            regional_osm_sha256=explore_gtfs.archive_hash(regional),
            web_outputs={
                path.name: {"bytes": path.stat().st_size, "sha256": explore_gtfs.archive_hash(path)}
                for path in (grid_path, network, image)
            },
        )
        write_json(directory / "quality.json", report)
        validate(directory)
        point_latest(work, directory)
    except Exception:
        print(f"Build did not pass. Outputs available so far in {directory}", flush=True)
        raise
    print(f"Validated outputs in {directory}")


def validate_grid(grid, report):
    width, height = grid["width"], grid["height"]
    rows = grid["rows_south_to_north"]
    if grid["schema_version"] != 1 or width <= 0 or height <= 0 or len(rows) != height:
        raise ValueError("Invalid web grid dimensions or schema version")
    config = report["config"]
    for field in ("cell_size_m", "band_minutes", "metric_crs"):
        key = {"band_minutes": "band_upper_minutes", "metric_crs": "crs"}.get(field, field)
        if grid[key] != config[field]:
            raise ValueError(f"Grid metadata differs from build configuration: {field}")
    counts = [0] * (len(grid["band_upper_minutes"]) + 2)
    for row in rows:
        last, total = None, 0
        for code, length in row:
            if (not isinstance(code, int) or not 0 <= code < len(counts)
                    or not isinstance(length, int) or length <= 0 or code == last):
                raise ValueError("Invalid grid run")
            counts[code] += length
            total += length
            last = code
        if total != width:
            raise ValueError("Grid row has incorrect width")
    stats = report["grid"]
    if counts != stats["cells_by_code"] or counts[0] != sum(stats["unknown_reasons"].values()):
        raise ValueError("Grid counts differ from quality report")
    if not counts[1] or not counts[-1]:
        raise ValueError("Grid needs both nearby access and known walks beyond the last band")
    if config["display_extra_m"] >= grid["cell_size_m"] / 2:
        outer = rows[0] + rows[-1] + [run for row in rows[1:-1] for run in (row[0], row[-1])]
        if any(0 < code < len(counts) - 1 for code, _ in outer):
            raise ValueError("A within-band estimate reaches the outer display cells")


def validate(directory):
    report = read_json(directory / "quality.json")
    grid = read_json(directory / "accessibility.json")
    validate_grid(grid, report)
    for name in ("accessibility.json", "network.json", "walking.png"):
        path = directory / name
        metadata = report["web_outputs"][name]
        if path.stat().st_size != metadata["bytes"] or explore_gtfs.archive_hash(path) != metadata["sha256"]:
            raise ValueError(f"Output differs from quality report: {name}")
    stops = report["stops"]
    audit = stops["audit"]
    offsets = [row["offset_m"] for row in audit if row["offset_m"] is not None]
    network = read_json(directory / "network.json")
    boarding = {row["properties"]["id"] for row in network["stops"]["features"]
                if any(row["properties"]["pickup_by_route"].values())}
    if len(audit) != stops["eligible"] or boarding != {row["id"] for row in audit}:
        raise ValueError("Stop audit does not match boarding-eligible GTFS stops")
    if len(offsets) != stops["linked"] or any(
        not 0 <= offset <= report["config"]["stop_snap_m"] + 0.005 for offset in offsets
    ):
        raise ValueError("Stop connector audit outside configured limits")
    if stops["linked"] / stops["eligible"] < report["config"]["stop_connection_min_fraction"]:
        raise ValueError("Too many boarding stops lack usable connections")
    checks = report["geographic_checks"]
    failed = [check["name"] for check in checks if not check["passed"]]
    if failed:
        raise ValueError(f"Geographic checks failed: {', '.join(failed)}")
    print(f"{stops['linked']}/{stops['eligible']} stops linked, "
          f"{grid['width']} × {grid['height']} cells, {len(checks)} geographic checks passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/accessibility.json"))
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--work", type=Path, default=Path("data/processed"))
    parser.add_argument("--osmium", default="osmium")
    commands = parser.add_subparsers(dest="command", required=True)
    download = commands.add_parser("download")
    download.add_argument("--import-dir", type=Path, help="copy manually acquired archives into the cache")
    rebuild = commands.add_parser("build")
    rebuild.add_argument("--start", help="ISO date overriding the GTFS retrieval date in Ireland")
    rebuild.add_argument("--snapshot", type=Path, help="use a specific raw snapshot directory")
    check = commands.add_parser("validate")
    check.add_argument("directory", nargs="?", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "validate":
            validate(args.directory or args.work / "latest")
        else:
            config = read_json(args.config)
            if args.command == "download":
                acquire(args.raw, config, args.osmium, args.import_dir)
            else:
                build(args.raw, args.work, config, args.osmium, args.start, args.snapshot)
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Pipeline {args.command} failed: {error}\n")


if __name__ == "__main__":
    main()
