"""Measure walking accessibility and encode a compact web grid."""

from bisect import bisect_left
from collections import Counter
from itertools import groupby
from math import ceil, floor, isfinite
from pathlib import Path

import numpy as np
from pyproj import CRS, Transformer
from shapely import Point, points

from scripts import export_map


def projections(crs):
    return (
        Transformer.from_crs("EPSG:4326", crs, always_xy=True),
        Transformer.from_crs(crs, "EPSG:4326", always_xy=True),
    )


def parameters(config):
    for key in ("walking_speed_kmh", "cell_size_m", "stop_snap_m", "origin_snap_m"):
        if not isfinite(config[key]) or config[key] <= 0:
            raise ValueError(f"{key} must be positive and finite")
    if not isfinite(config["display_extra_m"]) or config["display_extra_m"] < 0:
        raise ValueError("display_extra_m must be finite and nonnegative")
    bands = config["band_minutes"]
    if not bands or bands != sorted(set(bands)) or not all(isfinite(b) and b > 0 for b in bands):
        raise ValueError("band_minutes must be finite, positive and strictly increasing")
    if len(bands) >= 254:
        raise ValueError("At most 253 walking bands are supported")
    crs = CRS.from_user_input(config["metric_crs"])
    if not crs.is_projected or any(axis.unit_name != "metre" for axis in crs.axis_info):
        raise ValueError("metric_crs must be a projected CRS in metres")
    if not 0 < config["stop_connection_min_fraction"] <= 1:
        raise ValueError("stop_connection_min_fraction must be between zero and one")
    if not isinstance(config["service_days"], int) or config["service_days"] < 1:
        raise ValueError("service_days must be a positive integer")
    speed = config["walking_speed_kmh"] * 1000 / 60
    reach = speed * bands[-1]
    if not isfinite(config["routing_buffer_m"]) or config["routing_buffer_m"] < reach:
        raise ValueError("routing_buffer_m must cover the longest walking band")
    return speed, reach


def stop_points(extract, projection):
    route_stops = export_map.read_table(extract, "route_stops.csv")
    ids = {row["stop_id"] for row in route_stops
           if row["active_in_window"] == "1" and row["pickup_in_window"] == "1"}
    stops = {}
    for row in export_map.read_table(extract, "stops.txt"):
        if row["stop_id"] in ids:
            lon, lat = float(row["stop_lon"]), float(row["stop_lat"])
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError(f"Invalid coordinate for {row['stop_id']}")
            stops[row["stop_id"]] = (row["stop_name"], Point(projection.transform(lon, lat)))
    if not stops or set(stops) != ids:
        raise ValueError("Missing boarding stop coordinates")
    return stops


def extents(stops, config, inverse):
    _, reach = parameters(config)
    cell = config["cell_size_m"]
    margin = reach + config["display_extra_m"]
    xs = [point.x for _, point in stops.values()]
    ys = [point.y for _, point in stops.values()]
    left = floor((min(xs) - margin) / cell) * cell
    bottom = floor((min(ys) - margin) / cell) * cell
    right = ceil((max(xs) + margin) / cell) * cell
    top = ceil((max(ys) + margin) / cell) * cell
    pad = config["routing_buffer_m"]
    bbox = inverse.transform_bounds(left - pad, bottom - pad, right + pad, top + pad)
    # Round outwards to keep the crop at least as large as the projected extent.
    west, south, east, north = bbox
    bbox = (floor(west * 1e6) / 1e6, floor(south * 1e6) / 1e6,
            ceil(east * 1e6) / 1e6, ceil(north * 1e6) / 1e6)
    return (left, bottom, right, top), bbox


def band(minutes, thresholds):
    return 0 if not isfinite(minutes) else bisect_left(thresholds, minutes) + 1


def encode_row(row):
    return [[int(value), sum(1 for _ in run)] for value, run in groupby(row)]


def geographic_checks(stops, graph, distances, project, display, config, speed):
    def locate(lonlat):
        return Point(project.transform(*lonlat))

    def inside(point):
        return display[0] <= point.x < display[2] and display[1] <= point.y < display[3]

    results = []
    for check in config["places"]:
        point = locate(check["lonlat"])
        wet = bool(graph.water.query(point, predicate="intersects").size)
        if check.get("expect_water"):
            results.append({
                **check, "inside_display": inside(point), "mapped_water": wet,
                "passed": inside(point) and wet and graph.snap(point, config["origin_snap_m"]) is None,
            })
            continue
        nearest_id = min(stops, key=lambda key: point.distance(stops[key][1]))
        snap = graph.snap(point, config["origin_snap_m"])
        minutes = distances.at(snap) / speed if snap is not None else np.inf
        results.append({
            **check, "nearest_boarding_stop_id_by_air": nearest_id,
            "nearest_boarding_stop_m_by_air": round(point.distance(stops[nearest_id][1]), 1),
            "minutes": round(minutes, 2) if isfinite(minutes) else None,
            "inside_display": inside(point),
            "passed": bool(inside(point) and minutes <= check["max_minutes"]),
        })
    for check in config["walk_checks"]:
        start, end = locate(check["from"]), locate(check["to"])
        origin = graph.snap(start, config["origin_snap_m"])
        destination = graph.snap(end, config["origin_snap_m"])
        metres = graph.labels([destination]).at(origin) if origin and destination else np.inf
        ratio = metres / start.distance(end)
        results.append({
            **check, "minutes": round(metres / speed, 2) if isfinite(metres) else None,
            "detour_ratio": round(ratio, 2) if isfinite(ratio) else None,
            "passed": bool(inside(start) and inside(end)
                           and ratio >= check["min_detour_ratio"]
                           and metres / speed <= check["max_minutes"]),
        })
    return results


def analyse(graph, stops, display, project, config, output: Path):
    speed, _ = parameters(config)
    limit = config["stop_snap_m"]
    connections = {key: graph.snap(point, limit) for key, (_, point) in stops.items()}
    linked = {key: snap for key, snap in connections.items() if snap is not None}
    if not linked:
        raise ValueError("No boarding stops can connect to the pedestrian network")
    distances = graph.labels(linked.values())
    main_component = int(graph.component_sizes.argmax())
    audits = []
    for key, snap in connections.items():
        name, point = stops[key]
        item = {"id": key, "name": name, "xy": list(point.coords[0]), "offset_m": None}
        if snap is not None:
            edge = graph.edges[snap.edge]
            component = int(graph.components[edge.tail])
            item.update(
                offset_m=round(snap.offset, 2), component=component,
                component_nodes=int(graph.component_sizes[component]),
                snap_xy=list(edge.line.interpolate(snap.along).coords[0]),
                edge=snap.edge,
            )
        audits.append(item)

    left, bottom, right, top = display
    cell = config["cell_size_m"]
    width, height = round((right - left) / cell), round((top - bottom) / cell)
    minutes = np.full((height, width), np.nan)
    codes = np.zeros((height, width), dtype=np.uint8)
    reasons = Counter({"water": 0, "no_connection": 0, "no_path": 0})
    xs = left + (np.arange(width) + 0.5) * cell
    for row in range(height):
        origins = points(xs, bottom + (row + 0.5) * cell)
        wet = set(graph.water.query(origins, predicate="intersects")[0])
        reasons["water"] += len(wet)
        for column, point in enumerate(origins):
            if column in wet:
                continue
            snap = graph.snap(point, config["origin_snap_m"], check_water=False)
            if snap is None:
                reasons["no_connection"] += 1
                continue
            time = distances.at(snap) / speed
            if not isfinite(time):
                reasons["no_path"] += 1
            minutes[row, column] = time
            codes[row, column] = band(time, config["band_minutes"])
    np.savez_compressed(output / "grid.npz", minutes=minutes, codes=codes)
    np.savez_compressed(
        output / "graph.npz",
        nodes=np.array([(e.tail, e.head) for e in graph.edges]),
        coordinates=np.array([list(e.line.coords) for e in graph.edges]),
        direction=np.array([(e.forward, e.backward) for e in graph.edges]),
        surface_snap=np.array([e.surface_snap for e in graph.edges]),
        bridge=np.array([e.bridge for e in graph.edges]),
        components=graph.components,
    )

    checks = geographic_checks(stops, graph, distances, project, display, config, speed)
    counts = np.bincount(codes.ravel(), minlength=len(config["band_minutes"]) + 2).tolist()
    report = {
        "graph": {
            "nodes": graph.node_count, "segments": len(graph.edges),
            "water_areas": len(graph.water.geometries),
            "barrier_segments": len(graph.barriers.geometries),
            "bridge_segments": sum(e.bridge for e in graph.edges),
            "components": len(graph.component_sizes),
            "largest_component_nodes": int(graph.component_sizes[main_component]),
        },
        "stops": {
            "eligible": len(stops), "linked": len(linked),
            "linked_on_largest_component": sum(s["offset_m"] is not None
                                               and s["component"] == main_component for s in audits),
            "offset_percentiles_m": {
                str(p): round(float(np.percentile([snap.offset for snap in linked.values()], p)), 2)
                for p in (50, 95, 100)
            },
            "audit": audits,
        },
        "grid": {"cells_by_code": counts, "unknown_reasons": dict(reasons)},
        "geographic_checks": checks,
    }
    grid = {
        "schema_version": 1,
        "crs": config["metric_crs"],
        "southwest_m": [left, bottom],
        "cell_size_m": cell,
        "width": width,
        "height": height,
        "band_upper_minutes": config["band_minutes"],
        "rows_south_to_north": [encode_row(row) for row in codes],
    }
    return grid, report
