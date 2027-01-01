"""Build and route a pedestrian graph with OSM node topology."""

from collections import defaultdict
from dataclasses import dataclass
from math import hypot

import numpy as np
import osmium
import shapely
from pyproj import Transformer
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from shapely import LineString, Point, STRtree


PUBLIC = {"yes", "designated", "permissive", "official"}
RESTRICTED = {"no", "private", "customers", "permit", "use_sidepath", "delivery"}
WALK_HIGHWAYS = {
    "footway", "path", "pedestrian", "steps", "corridor", "living_street",
    "residential", "service", "unclassified", "track", "road",
    "primary", "secondary", "tertiary", "primary_link", "secondary_link", "tertiary_link",
}
HARD_ROADS = {"motorway", "motorway_link", "trunk", "trunk_link"}
HARD_RAIL = {"rail", "narrow_gauge", "light_rail"}
HARD_LINES = {"fence", "wall", "retaining_wall", "city_wall", "guard_rail", "hedge", "ditch"}
CLOSED_NODES = HARD_LINES | {"block", "stile", "turnstile", "kissing_gate", "chain", "gate"}


def foot_access(tags):
    """Return whether travel along and against the OSM way is allowed."""
    highway = tags.get("highway")
    foot = tags.get("foot")
    if (
        tags.get("area") == "yes" or tags.get("ford") not in (None, "no")
        or tags.get("motorroad") == "yes" or highway in {"motorway", "motorway_link"}
        or foot in RESTRICTED or (foot not in PUBLIC and tags.get("access") in RESTRICTED)
        or (highway not in WALK_HIGHWAYS
            and not (highway in {"cycleway", "bridleway", "trunk", "trunk_link"} and foot in PUBLIC))
    ):
        return False, False
    # Vehicle one-way rules (including roundabouts) do not imply pedestrian one-way.
    direction = tags.get("oneway:foot")
    forward = direction != "-1" and tags.get("foot:forward") not in RESTRICTED
    backward = direction not in {"yes", "1", "true"} and tags.get("foot:backward") not in RESTRICTED
    return forward, backward


def closed_node(tags):
    foot = tags.get("foot")
    barrier = tags.get("barrier")
    # Ordinary mapped gates can be opened unless a restriction is tagged.
    return foot in RESTRICTED or (
        foot not in PUBLIC and (
            tags.get("access") in RESTRICTED or tags.get("locked") == "yes"
            or barrier in (CLOSED_NODES - {"gate"})
        )
    )


def grade_separated(tags):
    return (
        tags.get("bridge") not in (None, "no")
        or tags.get("tunnel") not in (None, "no")
        or tags.get("layer") not in (None, "0")
        or tags.get("covered") == "yes"
    )


def linear_barrier(tags):
    return (
        tags.get("barrier") in HARD_LINES
        or (not grade_separated(tags) and (
            tags.get("highway") in HARD_ROADS or tags.get("railway") in HARD_RAIL
            or tags.get("waterway") in {"river", "canal", "stream", "drain", "ditch"}
        ))
    )


def water_area(tags):
    return tags.get("natural") == "water" or tags.get("waterway") in {"riverbank", "dock"}


@dataclass(frozen=True)
class Edge:
    tail: int
    head: int
    line: LineString
    forward: bool = True
    backward: bool = True
    surface_snap: bool = True
    bridge: bool = False


@dataclass(frozen=True)
class Snap:
    edge: int
    along: float
    offset: float


class WalkGraph:
    def __init__(self, edges, barriers=(), water=()):
        if not edges:
            raise ValueError("OSM extract contains no usable pedestrian edges")
        self.edges = edges
        self.lengths = [edge.line.length for edge in edges]
        self.snap_ids = [i for i, edge in enumerate(edges) if edge.surface_snap]
        self.snap_tree = STRtree([edges[i].line for i in self.snap_ids])
        self.barriers = STRtree(barriers)
        self.water = STRtree(water)
        self.node_count = 1 + max(max(edge.tail, edge.head) for edge in edges)
        # Reverse arcs let one shortest-path run answer trips towards all the stops.
        self.reverse_arcs = {}
        for edge, length in zip(edges, self.lengths):
            if edge.forward:
                self._add_arc(edge.head, edge.tail, length)
            if edge.backward:
                self._add_arc(edge.tail, edge.head, length)
        component_count, self.components = connected_components(
            self._matrix(self.reverse_arcs, self.node_count), directed=False
        )
        self.component_sizes = np.bincount(self.components, minlength=component_count)

    def _add_arc(self, start, end, length):
        key = (start, end)
        self.reverse_arcs[key] = min(length, self.reverse_arcs.get(key, length))

    @staticmethod
    def _matrix(arcs, size):
        if not arcs:
            return coo_matrix((size, size)).tocsr()
        rows, columns = zip(*arcs)
        return coo_matrix((list(arcs.values()), (rows, columns)), shape=(size, size)).tocsr()

    def snap(self, point, limit, *, check_water=True):
        """Use the nearest unobstructed surface segment within the connector limit."""
        if check_water and self.water.query(point, predicate="intersects").size:
            return None
        candidates = self.snap_tree.query(point, predicate="dwithin", distance=limit)
        ranked = sorted(
            (point.distance(self.edges[self.snap_ids[i]].line), self.snap_ids[i])
            for i in candidates
        )
        for offset, index in ranked:
            line = self.edges[index].line
            along = line.project(point)
            if offset > 1e-6:
                target = line.interpolate(along)
                connector = LineString([point, target])
                if self.water.query(connector, predicate="intersects").size:
                    continue
                # A connector can meet a linear barrier at the network junction itself.
                # Any intersection along its open path bars the connection.
                intersections = self.barriers.query(connector, predicate="intersects")
                if any(
                    not connector.intersection(self.barriers.geometries[i]).equals(target)
                    for i in intersections
                ):
                    continue
            return Snap(index, along, offset)
        return None

    def labels(self, destinations):
        return Distances(self, destinations)


class Distances:
    def __init__(self, graph, destinations):
        self.graph = graph
        self.by_edge = defaultdict(list)
        arcs = graph.reverse_arcs.copy()
        source = graph.node_count
        for snap in destinations:
            edge = graph.edges[snap.edge]
            length = graph.lengths[snap.edge]
            self.by_edge[snap.edge].append(snap)
            # At an endpoint, boarding is possible from any incident edge.
            for node, cost, allowed in (
                (edge.tail, snap.along, edge.forward),
                (edge.head, length - snap.along, edge.backward),
            ):
                if allowed or cost <= 1e-6:
                    key = (source, node)
                    arcs[key] = min(snap.offset + cost, arcs.get(key, np.inf))
        matrix = graph._matrix(arcs, source + 1)
        self.nodes = dijkstra(matrix, indices=source)

    def at(self, snap):
        edge = self.graph.edges[snap.edge]
        length = self.graph.lengths[snap.edge]
        remaining = length - snap.along
        cost = min(
            self.nodes[edge.tail] + snap.along if edge.backward or snap.along <= 1e-6 else np.inf,
            self.nodes[edge.head] + remaining if edge.forward or remaining <= 1e-6 else np.inf,
        )
        # Two positions on the same segment can meet without passing an endpoint.
        for stop in self.by_edge[snap.edge]:
            delta = stop.along - snap.along
            if abs(delta) <= 1e-6 or (delta > 0 and edge.forward) or (delta < 0 and edge.backward):
                cost = min(cost, abs(delta) + stop.offset)
        return cost + snap.offset


def read_graph(pbf, crs):
    transform = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
    nodes = {}
    blocked = set()
    edges, barriers, water = [], [], []
    factory = osmium.geom.WKBFactory()
    processor = osmium.FileProcessor(pbf).with_locations().with_areas()
    for obj in processor:
        if obj.is_node():
            if closed_node(obj.tags):
                blocked.add(obj.id)
        elif obj.is_area():
            if water_area(obj.tags):
                geometry = shapely.transform(
                    shapely.from_wkb(bytes.fromhex(factory.create_multipolygon(obj))),
                    transform, interleaved=False,
                )
                water.append(shapely.make_valid(geometry))
        elif obj.is_way():
            tags = obj.tags
            forward, backward = foot_access(tags)
            barrier = linear_barrier(tags)
            if not (forward or backward or barrier):
                continue
            bridge = tags.get("bridge") not in (None, "no")
            surface = not grade_separated(tags)
            locations = list(obj.nodes)
            for i, (a, b) in enumerate(zip(locations, locations[1:])):
                if not (a.location.valid() and b.location.valid()):
                    raise ValueError(f"Missing node coordinates in retained OSM way {obj.id}")
                start, end = transform(a.lon, a.lat), transform(b.lon, b.lat)
                if hypot(start[0] - end[0], start[1] - end[1]) <= 1e-6:
                    continue
                line = LineString((start, end))
                if barrier:
                    barriers.append(line)
                if forward or backward:
                    # Each side of a closed mapped barrier is a separate dead end.
                    a_key = (obj.id, i, 0) if a.ref in blocked else a.ref
                    b_key = (obj.id, i, 1) if b.ref in blocked else b.ref
                    tail = nodes.setdefault(a_key, len(nodes))
                    head = nodes.setdefault(b_key, len(nodes))
                    edges.append(Edge(tail, head, line, forward, backward, surface, bridge))
    return WalkGraph(edges, barriers, water)
