import csv
import tempfile
import unittest
from pathlib import Path

import numpy as np
from shapely import LineString, Point, box

from scripts.accessibility import band, encode_row, extents, projections, stop_points
from scripts.pedestrian import Edge, WalkGraph, foot_access, read_graph
from scripts.pipeline import read_json, validate_grid
from scripts.walking_image import palette, render


def edge(tail, head, start, end, **kwargs):
    return Edge(tail, head, LineString([start, end]), **kwargs)


class RoutingTests(unittest.TestCase):
    def test_partial_segments_and_both_connector_costs(self):
        graph = WalkGraph([edge(0, 1, (0, 0), (100, 0)), edge(1, 2, (100, 0), (150, 0))])
        stop = graph.snap(Point(70, 5), 10)
        labels = graph.labels([stop])
        self.assertAlmostEqual(labels.at(graph.snap(Point(30, 2), 10)), 47)
        self.assertAlmostEqual(labels.at(graph.snap(Point(130, 2), 10)), 67)

    def test_exact_endpoint_zero_seed_and_directed_paths(self):
        graph = WalkGraph([
            edge(0, 1, (0, 0), (100, 0), backward=False),
            edge(1, 2, (100, 0), (100, 50), backward=False),
        ])
        labels = graph.labels([graph.snap(Point(100, 0), 5)])
        self.assertAlmostEqual(labels.at(graph.snap(Point(40, 0), 5)), 60)
        self.assertTrue(np.isinf(labels.at(graph.snap(Point(100, 30), 5))))
        labels = graph.labels([graph.snap(Point(60, 0), 5)])
        self.assertTrue(np.isinf(labels.at(graph.snap(Point(80, 0), 5))))
        self.assertAlmostEqual(labels.at(graph.snap(Point(20, 0), 5)), 40)

    def test_nearest_stop_uses_network_and_disconnected_is_unknown(self):
        graph = WalkGraph([
            edge(0, 1, (0, 0), (4, 0)), edge(1, 2, (4, 0), (4, 5)),
            edge(3, 4, (0, 1), (3, 1)), edge(5, 6, (0, 10), (6, 10)),
        ])
        labels = graph.labels([graph.snap(Point(x, y), 0.1) for x, y in [(1, 1), (4, 2)]])
        self.assertAlmostEqual(labels.at(graph.snap(Point(1, 0), 0.1)), 5)
        self.assertTrue(np.isinf(labels.at(graph.snap(Point(1, 10), 0.1))))

    def test_connectors_respect_water_barriers_grade_and_distance(self):
        graph = WalkGraph(
            [edge(0, 1, (0, 0), (20, 0)), edge(2, 3, (0, 8), (20, 8)),
             edge(4, 5, (0, 5), (20, 5), surface_snap=False)],
            barriers=[LineString([(0, 2), (20, 2)])],
            water=[box(0, 3, 5, 6)],
        )
        self.assertIsNone(graph.snap(Point(4, 4), 10))
        self.assertIsNone(graph.snap(Point(10, 4), 3))
        self.assertEqual(graph.snap(Point(10, 4), 5).edge, 1)
        self.assertIsNone(graph.snap(Point(4, 2.5), 8))

    def test_real_osm_topology_rules_on_small_fixture(self):
        fixture = """<osm version="0.6" generator="test">
          <node id="1" lat="52.66" lon="-8.64"/>
          <node id="2" lat="52.66" lon="-8.63"><tag k="barrier" v="gate"/><tag k="locked" v="yes"/></node>
          <node id="3" lat="52.66" lon="-8.62"/>
          <node id="4" lat="52.65" lon="-8.625"/>
          <node id="5" lat="52.67" lon="-8.625"/>
          <way id="10"><nd ref="1"/><nd ref="2"/><nd ref="3"/><tag k="highway" v="footway"/></way>
          <way id="11"><nd ref="4"/><nd ref="5"/><tag k="highway" v="footway"/><tag k="bridge" v="yes"/></way>
        </osm>"""
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "network.osm"
            path.write_text(fixture, encoding="utf-8")
            graph = read_graph(path, "EPSG:2157")
        self.assertEqual(len(graph.edges), 3)
        self.assertEqual(graph.component_sizes.tolist(), [2, 2, 2])
        self.assertEqual(graph.snap_ids, [0, 1])
        self.assertTrue(graph.edges[-1].bridge)

    def test_access_overrides_and_foot_direction(self):
        self.assertEqual(foot_access({"highway": "motorway", "foot": "yes"}), (False, False))
        self.assertEqual(foot_access({"highway": "service", "access": "private"}), (False, False))
        self.assertEqual(
            foot_access({"highway": "service", "access": "private", "foot": "yes", "oneway": "yes"}),
            (True, True),
        )
        self.assertEqual(foot_access({"highway": "path", "oneway:foot": "-1"}), (False, True))


class GridTests(unittest.TestCase):
    def test_band_boundaries_and_encoding(self):
        limits = [5, 10, 15, 20, 25, 30]
        self.assertEqual([band(t, limits) for t in (0, 5, 5.0001, 15, 30, 30.0001, np.inf, np.nan)],
                         [1, 1, 2, 3, 6, 7, 0, 0])
        self.assertEqual(encode_row([0, 0, 1, 2, 2]), [[0, 2], [1, 1], [2, 2]])

    def test_bounds_cover_termini_with_routing_margin(self):
        config = read_json(Path("config/accessibility.json"))
        project, inverse = projections(config["metric_crs"])
        stops = {"west": ("Raheen", Point(project.transform(-8.68, 52.62))),
                 "north": ("Ardnacrusha", Point(project.transform(-8.61, 52.71)))}
        display, bbox = extents(stops, config, inverse)
        self.assertGreater(stops["west"][1].x - display[0], 2900)
        self.assertGreater(display[3] - stops["north"][1].y, 2900)
        self.assertLess(bbox[0], inverse.transform(display[0], display[1])[0])
        self.assertGreater(bbox[3], inverse.transform(display[2], display[3])[1])

    def test_web_grid_validation_detects_incorrect_run_width(self):
        grid = {
            "schema_version": 1, "width": 3, "height": 1, "crs": "EPSG:2157",
            "cell_size_m": 50, "band_upper_minutes": [30],
            "rows_south_to_north": [[[0, 1], [1, 1], [2, 1]]],
        }
        report = {"config": {"metric_crs": "EPSG:2157", "cell_size_m": 50, "band_minutes": [30],
                             "display_extra_m": 0},
                  "grid": {"cells_by_code": [1, 1, 1], "unknown_reasons": {"no_connection": 1}}}
        validate_grid(grid, report)
        grid["rows_south_to_north"][0][-1][1] = 2
        with self.assertRaisesRegex(ValueError, "incorrect width"):
            validate_grid(grid, report)

    def test_projected_png_uses_the_same_rgb_palette_as_the_legend(self):
        grid = {
            "width": 2, "height": 2, "crs": "EPSG:3857", "southwest_m": [0, 0],
            "cell_size_m": 50, "band_upper_minutes": [30],
            "rows_south_to_north": [[[0, 1], [1, 1]], [[2, 1], [1, 1]]],
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "walking.png"
            overlay = render(grid, path)
            image = path.read_bytes()
        colors = ["#767f7d", "#086c62", "#a74971"]
        self.assertEqual(palette(1), colors)
        self.assertEqual(overlay["colors_by_code"], colors)
        offset = image.index(b"PLTE")
        self.assertEqual(int.from_bytes(image[offset - 4:offset], "big"), 12)
        self.assertEqual(image[offset + 4:offset + 16], bytes.fromhex("000000767f7d086c62a74971"))

    def test_only_active_boarding_ids_are_destinations(self):
        with tempfile.TemporaryDirectory() as temp:
            extract = Path(temp)
            tables = {
                "route_stops.csv": [
                    ("stop_id", "active_in_window", "pickup_in_window"),
                    ("001", "1", "1"), ("002", "1", "0"), ("003", "0", "1"),
                ],
                "stops.txt": [
                    ("stop_id", "stop_name", "stop_lon", "stop_lat"),
                    ("001", "Same name", "-8.62", "52.66"),
                    ("002", "Same name", "-8.62", "52.66"),
                    ("003", "Inactive", "-8.62", "52.66"),
                ],
            }
            for name, rows in tables.items():
                with (extract / name).open("w", newline="", encoding="utf-8") as stream:
                    csv.writer(stream).writerows(rows)
            project, _ = projections("EPSG:2157")
            self.assertEqual(list(stop_points(extract, project)), ["001"])


if __name__ == "__main__":
    unittest.main()
