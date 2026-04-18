"""Road network and trajectory generator for the ST-RoadIndex demo.

Priority 1: pull a real OpenStreetMap road network via OSMnx (Kent, Ohio, to
match the paper). If the download fails we fall back to a synthetic grid so
the demo still runs fully offline.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Tuple

import networkx as nx
from shapely.geometry import LineString, Point


@dataclass
class RoadEdge:
    edge_id: int
    u: int
    v: int
    geometry: LineString
    length: float
    name: str = ""


@dataclass
class TrajectorySegment:
    seg_id: int
    object_id: int
    edge_id: int
    start_point: Tuple[float, float]
    end_point: Tuple[float, float]
    t_start: float
    t_end: float
    geometry: LineString | None = None

    @property
    def mbr(self) -> Tuple[float, float, float, float]:
        if self.geometry is not None:
            return self.geometry.bounds
        x1, y1 = self.start_point
        x2, y2 = self.end_point
        return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))


@dataclass
class RoadNetwork:
    graph: nx.MultiDiGraph
    edges: List[RoadEdge]
    bbox: Tuple[float, float, float, float]  # minx, miny, maxx, maxy
    edge_by_id: Dict[int, RoadEdge]


def build_synthetic_grid(rows: int = 20, cols: int = 20, spacing: float = 0.0025,
                         origin: Tuple[float, float] = (-81.360, 41.145)) -> RoadNetwork:
    """Manhattan-style grid centered near Kent, Ohio in WGS84 degrees."""
    G = nx.MultiDiGraph()
    edges: List[RoadEdge] = []
    edge_id = 0
    ox, oy = origin

    for r in range(rows):
        for c in range(cols):
            node_id = r * cols + c
            G.add_node(node_id, x=ox + c * spacing, y=oy + r * spacing)

    def add_edge(u: int, v: int) -> None:
        nonlocal edge_id
        pu = (G.nodes[u]["x"], G.nodes[u]["y"])
        pv = (G.nodes[v]["x"], G.nodes[v]["y"])
        geom = LineString([pu, pv])
        length = geom.length
        e = RoadEdge(edge_id=edge_id, u=u, v=v, geometry=geom,
                     length=length, name=f"road_{edge_id}")
        edges.append(e)
        G.add_edge(u, v, key=edge_id, edge_id=edge_id,
                   geometry=geom, length=length)
        edge_id += 1

    for r in range(rows):
        for c in range(cols):
            nid = r * cols + c
            if c + 1 < cols:
                add_edge(nid, nid + 1)
                add_edge(nid + 1, nid)
            if r + 1 < rows:
                add_edge(nid, nid + cols)
                add_edge(nid + cols, nid)

    xs = [G.nodes[n]["x"] for n in G.nodes]
    ys = [G.nodes[n]["y"] for n in G.nodes]
    bbox = (min(xs), min(ys), max(xs), max(ys))
    edge_by_id = {e.edge_id: e for e in edges}
    return RoadNetwork(graph=G, edges=edges, bbox=bbox, edge_by_id=edge_by_id)


def load_osmnx_network(place: str = "Kent, Ohio, USA") -> RoadNetwork:
    """Try to pull a real OSM network. Raises on failure."""
    import osmnx as ox  # type: ignore

    G = ox.graph_from_place(place, network_type="drive")
    G = ox.convert.to_digraph(G)
    G = nx.MultiDiGraph(G)

    edges: List[RoadEdge] = []
    edge_id = 0
    for u, v, data in G.edges(data=True):
        if "geometry" in data:
            geom = data["geometry"]
        else:
            pu = (G.nodes[u]["x"], G.nodes[u]["y"])
            pv = (G.nodes[v]["x"], G.nodes[v]["y"])
            geom = LineString([pu, pv])
        name = data.get("name", "")
        if isinstance(name, list):
            name = name[0] if name else ""
        e = RoadEdge(edge_id=edge_id, u=u, v=v, geometry=geom,
                     length=float(data.get("length", geom.length)),
                     name=str(name))
        edges.append(e)
        data["edge_id"] = edge_id
        edge_id += 1

    xs = [G.nodes[n]["x"] for n in G.nodes]
    ys = [G.nodes[n]["y"] for n in G.nodes]
    bbox = (min(xs), min(ys), max(xs), max(ys))
    edge_by_id = {e.edge_id: e for e in edges}
    return RoadNetwork(graph=G, edges=edges, bbox=bbox, edge_by_id=edge_by_id)


def get_network(prefer_osmnx: bool = True,
                place: str = "Kent, Ohio, USA") -> Tuple[RoadNetwork, str]:
    if prefer_osmnx:
        try:
            return load_osmnx_network(place), f"osmnx:{place}"
        except Exception as e:
            print(f"[data_gen] OSMnx unavailable ({type(e).__name__}: {e}). "
                  f"Falling back to synthetic grid.")
    return build_synthetic_grid(), "synthetic-grid"


def generate_trajectories(net: RoadNetwork,
                          n_objects: int = 1000,
                          segments_per_object: int = 80,
                          start_time: datetime = datetime(2026, 4, 18, 8, 0, 0),
                          seed: int = 42) -> List[TrajectorySegment]:
    """Random walks along the road graph. Each walk produces one trajectory.

    Segment timestamps are Unix seconds; the wall-clock time advances based on
    a nominal 40 km/h speed applied to each edge's length. For WGS84 degrees
    we approximate length -> meters (1 deg ~ 111_000 m) so the generated
    temporal extents look realistic.
    """
    rng = random.Random(seed)
    G = net.graph
    nodes = list(G.nodes)
    segments: List[TrajectorySegment] = []
    seg_id = 0

    DEG_TO_M = 111_000.0
    SPEED_MPS = 40_000 / 3600  # 40 km/h

    base_ts = start_time.timestamp()

    for obj_id in range(n_objects):
        current = rng.choice(nodes)
        t_current = base_ts + rng.randint(0, 3600)  # stagger start times

        for _ in range(segments_per_object):
            out_edges = list(G.out_edges(current, keys=True, data=True))
            if not out_edges:
                current = rng.choice(nodes)
                continue
            u, v, k, data = rng.choice(out_edges)
            edge_id = data.get("edge_id", k)
            if edge_id not in net.edge_by_id:
                continue
            edge = net.edge_by_id[edge_id]
            coords = list(edge.geometry.coords)
            start_pt = coords[0]
            end_pt = coords[-1]
            length_m = edge.length * DEG_TO_M
            duration = max(length_m / SPEED_MPS, 1.0)
            seg = TrajectorySegment(
                seg_id=seg_id,
                object_id=obj_id,
                edge_id=edge_id,
                start_point=(start_pt[0], start_pt[1]),
                end_point=(end_pt[0], end_pt[1]),
                t_start=t_current,
                t_end=t_current + duration,
                geometry=edge.geometry,
            )
            segments.append(seg)
            seg_id += 1
            t_current = seg.t_end
            current = v

    return segments
