"""Generate the static route and stop layers from a reviewed GTFS extract."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile


def read_table(directory, filename):
    with (directory / filename).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def coordinates(row, longitude, latitude):
    lon = float(row[longitude])
    lat = float(row[latitude])
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError(f"Invalid coordinate pair: {(lon, lat)}")
    return [round(lon, 6), round(lat, 6)]


def feature(geometry_type, coords, **properties):
    return {
        "type": "Feature",
        "geometry": {"type": geometry_type, "coordinates": coords},
        "properties": properties,
    }


def export_network(extract):
    summary = json.loads((extract / "summary.json").read_text(encoding="utf-8"))
    active_routes = [row for row in summary["city_routes"] if row["active_trip_templates"]]
    if not active_routes:
        raise ValueError("The chosen service window has no active city routes")
    routes = {
        row["route_id"]: {
            "id": row["route_id"],
            "label": row["route_short_name"],
            "name": row["route_long_name"],
            "headsigns": row["active_headsigns"],
        }
        for row in active_routes
    }
    shape_ids = {shape_id for row in active_routes for shape_id in row["active_shape_ids"]}
    points = defaultdict(list)
    shape_rows = read_table(extract, "shapes.txt") if shape_ids else []
    for row in shape_rows:
        if row["shape_id"] in shape_ids:
            points[row["shape_id"]].append(
                (int(row["shape_pt_sequence"]), coordinates(row, "shape_pt_lon", "shape_pt_lat"))
            )
    shapes = {}
    for shape_id in sorted(shape_ids):
        ordered = [point for _, point in sorted(points[shape_id])]
        if len(ordered) < 2:
            raise ValueError(f"Missing or incomplete active shape {shape_id}")
        shapes[shape_id] = ordered

    lines = []
    for row in active_routes:
        shape_list = [shapes[shape_id] for shape_id in row["active_shape_ids"]]
        if shape_list:
            lines.append(feature("MultiLineString", shape_list, route_id=row["route_id"]))

    service = defaultdict(dict)
    for row in read_table(extract, "route_stops.csv"):
        if row["active_in_window"] == "1" and row["route_id"] in routes:
            service[row["stop_id"]][row["route_id"]] = row["pickup_in_window"] == "1"
    stops = [
        feature(
            "Point",
            coordinates(row, "stop_lon", "stop_lat"),
            id=row["stop_id"],
            code=row.get("stop_code", ""),
            name=row["stop_name"],
            pickup_by_route=service[row["stop_id"]],
        )
        for row in read_table(extract, "stops.txt")
        if row["stop_id"] in service
    ]
    if len(stops) != len(service):
        raise ValueError("Active stop references are missing or duplicated")
    if len(stops) != summary["city_counts"]["unique_active_stops"]:
        raise ValueError("Active stop count differs from the inspection summary")

    return {
        "routes": list(routes.values()),
        "lines": {"type": "FeatureCollection", "features": lines},
        "stops": {"type": "FeatureCollection", "features": stops},
        "snapshot": {
            "service_window": summary["service_window"],
            "feed_start_date": (summary["feed_info"] or [{}])[0].get("feed_start_date", ""),
            "feed_version": (summary["feed_info"] or [{}])[0].get("feed_version", ""),
            "archive": summary["archive"],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("extract", type=Path)
    parser.add_argument("--output", type=Path, default=Path("website/data/network.json"))
    args = parser.parse_args()
    temporary_path = None
    try:
        network = export_network(args.extract)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=args.output.parent, delete=False
        ) as stream:
            temporary_path = Path(stream.name)
            json.dump(network, stream, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            stream.write("\n")
        temporary_path.replace(args.output)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Map export failed: {error}\n")
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    print(
        f"{len(network['routes'])} routes, {len(network['stops']['features'])} stops "
        f"and {args.output.stat().st_size:,} bytes in {args.output}"
    )


if __name__ == "__main__":
    main()
