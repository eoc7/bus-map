"""Inspect a static GTFS snapshot and write a relational Limerick extract."""

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile


CONFIG = Path(__file__).resolve().parents[1] / "config/limerick_routes.json"
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def label(value):
    return value.strip().casefold()


def gtfs_date(value):
    return date(int(value[:4]), int(value[4:6]), int(value[6:8]))


def archive_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Feed:
    def __init__(self, archive):
        self.archive = archive
        self.inventory = {
            entry.filename: {
                "bytes": entry.file_size,
                "compressed_bytes": entry.compress_size,
            }
            for entry in archive.infolist()
            if not entry.is_dir()
        }

    def read(self, name, key=None, ids=None):
        """Read selected rows while counting all records in the table."""
        with self.archive.open(name) as member:
            lines = csv.reader(io.TextIOWrapper(member, encoding="utf-8-sig", newline=""))
            columns = next(lines)
            index = columns.index(key) if key else None
            rows = []
            count = 0
            for values in lines:
                if not values:
                    continue
                count += 1
                if len(values) != len(columns):
                    raise ValueError(f"{name}, CSV line {lines.line_num}: wrong column count")
                if index is None or values[index] in ids:
                    rows.append(dict(zip(columns, values)))
        self.inventory[name].update(columns=columns, rows=count)
        return rows

    def optional(self, name, key=None, ids=None):
        if name in self.inventory:
            return self.read(name, key, ids)
        return []


def write_table(output, name, columns, rows):
    with (output / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def operating_dates(calendar, exceptions, service_ids, days):
    service_days = {service_id: set() for service_id in service_ids}
    for row in calendar:
        start, end = gtfs_date(row["start_date"]), gtfs_date(row["end_date"])
        service_days[row["service_id"]].update(
            day for day in days if start <= day <= end and row[WEEKDAYS[day.weekday()]] == "1"
        )
    for row in exceptions:
        day = gtfs_date(row["date"])
        if day not in days:
            continue
        service_day = service_days[row["service_id"]]
        if row["exception_type"] == "1":
            service_day.add(day)
        elif row["exception_type"] == "2":
            service_day.discard(day)
        else:
            raise ValueError(f"Unknown calendar exception type {row['exception_type']}")
    return service_days


def select_routes(routes, agencies, config):
    wanted = {label(name) for name in config["city_routes"]}
    candidates = wanted | {label(name) for name in config.get("comparison_routes", [])}
    matches = [
        dict(route, agency_name=agencies[route["agency_id"]]["agency_name"])
        for route in routes
        if label(route["route_short_name"]) in candidates
    ]
    eligible = [
        route for route in matches
        if label(route["agency_name"]) == label(config["agency_name"])
        and route["route_type"] == config["route_type"]
    ]
    counts = Counter(label(route["route_short_name"]) for route in eligible)
    issues = [name for name in sorted(wanted) if counts[name] != 1]
    if issues:
        details = ", ".join(f"{name.upper()} ({counts[name]} matches)" for name in issues)
        raise ValueError(f"Review missing or ambiguous configured route labels: {details}")
    return matches, eligible


def describe_routes(routes, trips, stop_times, stops, service_days):
    by_route = {row["route_id"]: [] for row in routes}
    served_by_trip = {row["trip_id"]: set() for row in trips}
    pickups_by_trip = {row["trip_id"]: set() for row in trips}
    for row in trips:
        by_route[row["route_id"]].append(row)
    for row in stop_times:
        served_by_trip[row["trip_id"]].add(row["stop_id"])
        if row.get("pickup_type", "") != "1":
            pickups_by_trip[row["trip_id"]].add(row["stop_id"])

    for route in routes:
        route_trips = by_route[route["route_id"]]
        active = [trip for trip in route_trips if service_days[trip["service_id"]]]
        stop_ids = set().union(*(served_by_trip[trip["trip_id"]] for trip in route_trips))
        active_stops = set().union(*(served_by_trip[trip["trip_id"]] for trip in active))
        pickup_stops = set().union(*(pickups_by_trip[trip["trip_id"]] for trip in active))
        headsigns = sorted({trip.get("trip_headsign", "") for trip in active} - {""})
        yield dict(
            route,
            trips=len(route_trips),
            active_trip_templates=len(active),
            scheduled_trip_runs=sum(len(service_days[trip["service_id"]]) for trip in active),
            stop_ids=sorted(stop_ids),
            active_stop_ids=sorted(active_stops),
            active_pickup_stop_ids=sorted(pickup_stops),
            active_headsigns=headsigns,
            shapes=len({trip.get("shape_id", "") for trip in route_trips} - {""}),
            active_shape_ids=sorted({trip.get("shape_id", "") for trip in active} - {""}),
            stops_with_annacotty_in_name=sorted(
                {stops[stop_id]["stop_name"] for stop_id in stop_ids
                 if "annacotty" in label(stops[stop_id]["stop_name"])}
            ),
        )


def relevant_stops(stops, stop_ids):
    selected = {}
    pending = set(stop_ids)
    while pending:
        stop_id = pending.pop()
        stop = stops[stop_id]
        selected[stop_id] = stop
        parent = stop.get("parent_station")
        if parent and parent not in selected:
            pending.add(parent)
    return [selected[key] for key in sorted(selected)]


def bounds(stops):
    latitudes = [float(row["stop_lat"]) for row in stops]
    longitudes = [float(row["stop_lon"]) for row in stops]
    if not latitudes:
        return None
    return [min(longitudes), min(latitudes), max(longitudes), max(latitudes)]


def explore(feed, output, config, days):
    agencies = {row["agency_id"]: row for row in feed.read("agency.txt")}
    routes = feed.read("routes.txt")
    wanted = {label(name) for name in config["city_routes"]}
    matches, eligible = select_routes(routes, agencies, config)
    city_routes = [row for row in eligible if label(row["route_short_name"]) in wanted]
    city_route_ids = {row["route_id"] for row in city_routes}
    trips = feed.read("trips.txt", "route_id", {row["route_id"] for row in eligible})
    trip_ids = {row["trip_id"] for row in trips}
    stop_times = feed.read("stop_times.txt", "trip_id", trip_ids)
    if trip_ids != {row["trip_id"] for row in stop_times}:
        raise ValueError("A candidate trip has no stop times")

    stops = {row["stop_id"]: row for row in feed.read("stops.txt")}
    service_ids = {row["service_id"] for row in trips}
    calendar = feed.optional("calendar.txt", "service_id", service_ids)
    exceptions = feed.optional("calendar_dates.txt", "service_id", service_ids)
    known_services = {row["service_id"] for row in calendar + exceptions}
    if service_ids - known_services:
        raise ValueError(f"Missing calendar references: {sorted(service_ids - known_services)}")
    service_days = operating_dates(calendar, exceptions, service_ids, days)
    details = list(describe_routes(eligible, trips, stop_times, stops, service_days))
    city_details = [row for row in details if row["route_id"] in city_route_ids]

    city_trips = [row for row in trips if row["route_id"] in city_route_ids]
    city_trip_ids = {row["trip_id"] for row in city_trips}
    city_service_ids = {row["service_id"] for row in city_trips}
    city_stop_times = [row for row in stop_times if row["trip_id"] in city_trip_ids]
    city_stop_ids = {row["stop_id"] for row in city_stop_times}
    active_stop_ids = set().union(*(row["active_stop_ids"] for row in city_details))
    pickup_stop_ids = set().union(*(row["active_pickup_stop_ids"] for row in city_details))
    city_stops = relevant_stops(stops, city_stop_ids)
    shape_ids = {row.get("shape_id", "") for row in city_trips} - {""}
    shapes = feed.optional("shapes.txt", "shape_id", shape_ids)
    missing_shapes = shape_ids - {row["shape_id"] for row in shapes}
    shape_less_trips = sum(not row.get("shape_id") for row in city_trips)
    frequencies = feed.optional("frequencies.txt", "trip_id", city_trip_ids)
    feed_info = feed.optional("feed_info.txt")
    # Translations are inventoried only. Their record keys can refer to several tables.
    feed.optional("translations.txt")
    city_agency_ids = {row["agency_id"] for row in city_routes}
    tables = {
        "agency.txt": [agencies[key] for key in sorted(city_agency_ids)],
        "routes.txt": [row for row in routes if row["route_id"] in city_route_ids],
        "trips.txt": city_trips,
        "stop_times.txt": city_stop_times,
        "stops.txt": city_stops,
        "calendar.txt": [row for row in calendar if row["service_id"] in city_service_ids],
        "calendar_dates.txt": [row for row in exceptions if row["service_id"] in city_service_ids],
        "shapes.txt": shapes,
        "frequencies.txt": frequencies,
        "feed_info.txt": feed_info,
    }
    for name in list(tables):
        if name not in feed.inventory:
            del tables[name]
    for name, rows in tables.items():
        write_table(output, name, feed.inventory[name]["columns"], rows)

    columns = ["route_id", "stop_id", "active_in_window", "pickup_in_window"]
    route_stops = []
    for row in city_details:
        active = set(row["active_stop_ids"])
        pickup = set(row["active_pickup_stop_ids"])
        route_stops.extend(
            dict(route_id=row["route_id"], stop_id=stop_id,
                 active_in_window=int(stop_id in active), pickup_in_window=int(stop_id in pickup))
            for stop_id in row["stop_ids"]
        )
    write_table(output, "route_stops.csv", columns, route_stops)
    return {
        "feed_info": feed_info,
        "feed_inventory": feed.inventory,
        "all_agencies": list(agencies.values()),
        "candidate_label_matches": matches,
        "city_routes": city_details,
        "comparison_routes": [row for row in details if row["route_id"] not in city_route_ids],
        "city_counts": dict(
            {name: len(rows) for name, rows in tables.items()},
            unique_served_stops=len(city_stop_ids),
            unique_active_stops=len(active_stop_ids),
            unique_active_pickup_stops=len(pickup_stop_ids),
            active_trip_templates=sum(row["active_trip_templates"] for row in city_details),
            scheduled_trip_runs=sum(row["scheduled_trip_runs"] for row in city_details),
            route_stop_pairs=len(route_stops),
            shape_ids=len(shape_ids),
            trips_without_shape_id=shape_less_trips,
            stop_time_rows_at_or_after_24=sum(
                any(int(row[field].split(":")[0]) >= 24 for field in ("arrival_time", "departure_time")
                    if row[field]) for row in city_stop_times
            ),
        ),
        "missing_shape_ids": sorted(missing_shapes),
        "service_window": {"start": days[0].isoformat(), "end_inclusive": days[-1].isoformat()},
        "city_active_stop_bounds_wgs84": bounds([stops[key] for key in active_stop_ids]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-url")
    args = parser.parse_args()
    if args.days < 1:
        parser.error("--days must be positive")
    if args.output.exists() or args.output.is_symlink():
        parser.error("--output must be a new directory")

    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        days = [args.start + timedelta(days=offset) for offset in range(args.days)]
        with ZipFile(args.archive) as archive, TemporaryDirectory(dir=args.output.parent) as temp:
            staging = Path(temp) / "extract"
            staging.mkdir()
            summary = explore(Feed(archive), staging, config, days)
            summary["config"] = config
            summary["archive"] = {
                "name": args.archive.name,
                "bytes": args.archive.stat().st_size,
                "sha256": archive_hash(args.archive),
                "source_url": args.source_url,
            }
            (staging / "summary.json").write_text(
                json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            staging.rename(args.output)
    except (OSError, ValueError, OverflowError, KeyError, StopIteration, BadZipFile, csv.Error) as error:
        parser.exit(1, f"GTFS exploration failed: {error}\n")

    counts = summary["city_counts"]
    print(f"{counts['routes.txt']} city routes, {counts['unique_active_stops']} active stops.")
    print(args.output / "summary.json")


if __name__ == "__main__":
    main()
