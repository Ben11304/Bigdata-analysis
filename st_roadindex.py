"""ST-RoadIndex: augmented R-tree with temporal interval and road edge_id set.

The construction uses the Sort-Tile-Recursive (STR) strategy described in the
project report (Section 5.3). Each node carries:
  * MBR   - spatial bounding box of all segments in its subtree
  * [t_min, t_max] - temporal extent of the subtree
  * edge_ids - set of road edge ids touched by any leaf in the subtree

The query algorithm is the two-phase procedure from Section 5.4:
  Phase 1: temporal + spatial MBR filter (top-down traversal)
  Phase 2: road-network edge-set refinement
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Sequence, Set, Tuple

from data_gen import RoadEdge, RoadNetwork, TrajectorySegment

BBox = Tuple[float, float, float, float]  # minx, miny, maxx, maxy


def _union_mbr(boxes: Iterable[BBox]) -> BBox:
    it = iter(boxes)
    minx, miny, maxx, maxy = next(it)
    for b in it:
        if b[0] < minx: minx = b[0]
        if b[1] < miny: miny = b[1]
        if b[2] > maxx: maxx = b[2]
        if b[3] > maxy: maxy = b[3]
    return (minx, miny, maxx, maxy)


def _mbr_intersects(a: BBox, b: BBox) -> bool:
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def _interval_intersects(a: Tuple[float, float], b: Tuple[float, float]) -> bool:
    return not (a[1] < b[0] or b[1] < a[0])


@dataclass
class STRNode:
    is_leaf: bool
    mbr: BBox
    t_range: Tuple[float, float]
    edge_ids: Set[int]
    children: List["STRNode"] = field(default_factory=list)
    segments: List[TrajectorySegment] = field(default_factory=list)

    def summary(self) -> str:
        return (f"{'Leaf' if self.is_leaf else 'Internal'}(mbr={self.mbr}, "
                f"t=[{self.t_range[0]:.0f},{self.t_range[1]:.0f}], "
                f"edges={len(self.edge_ids)})")


@dataclass
class QueryStats:
    nodes_visited: int = 0
    nodes_pruned_temporal: int = 0
    nodes_pruned_spatial: int = 0
    nodes_pruned_road: int = 0
    candidates_before_refine: int = 0
    candidates_after_refine: int = 0


class STRoadIndex:
    def __init__(self, node_capacity: int = 50, use_road_pruning: bool = True):
        self.capacity = node_capacity
        self.use_road_pruning = use_road_pruning
        self.root: Optional[STRNode] = None
        self._network: Optional[RoadNetwork] = None
        self._edge_rtree = None

    def build(self, segments: Sequence[TrajectorySegment],
              network: RoadNetwork) -> None:
        self._network = network
        self._build_edge_rtree(network)
        if not segments:
            self.root = None
            return
        leaves = self._build_leaves(list(segments))
        nodes: List[STRNode] = leaves
        while len(nodes) > 1:
            nodes = self._pack_level(nodes)
        self.root = nodes[0]

    def _build_edge_rtree(self, network: RoadNetwork) -> None:
        from rtree import index as rtree_index  # type: ignore
        props = rtree_index.Property()
        props.leaf_capacity = 50
        items = ((e.edge_id, e.geometry.bounds, None) for e in network.edges)
        self._edge_rtree = rtree_index.Index(items, properties=props)

    def _build_leaves(self, segs: List[TrajectorySegment]) -> List[STRNode]:
        # Sort-Tile-Recursive packing of leaves
        segs.sort(key=lambda s: (s.mbr[0] + s.mbr[2]) / 2.0)
        n = len(segs)
        leaf_count = max(1, math.ceil(n / self.capacity))
        slab_count = max(1, math.ceil(math.sqrt(leaf_count)))
        per_slab = math.ceil(n / slab_count)

        leaves: List[STRNode] = []
        for i in range(0, n, per_slab):
            slab = segs[i:i + per_slab]
            slab.sort(key=lambda s: (s.mbr[1] + s.mbr[3]) / 2.0)
            for j in range(0, len(slab), self.capacity):
                bucket = slab[j:j + self.capacity]
                leaves.append(self._make_leaf(bucket))
        return leaves

    def _make_leaf(self, segs: List[TrajectorySegment]) -> STRNode:
        mbr = _union_mbr(s.mbr for s in segs)
        t_range = (min(s.t_start for s in segs), max(s.t_end for s in segs))
        edge_ids = {s.edge_id for s in segs}
        return STRNode(is_leaf=True, mbr=mbr, t_range=t_range,
                       edge_ids=edge_ids, segments=segs)

    def _pack_level(self, nodes: List[STRNode]) -> List[STRNode]:
        nodes.sort(key=lambda n: (n.mbr[0] + n.mbr[2]) / 2.0)
        n = len(nodes)
        parent_count = max(1, math.ceil(n / self.capacity))
        slab_count = max(1, math.ceil(math.sqrt(parent_count)))
        per_slab = math.ceil(n / slab_count)

        parents: List[STRNode] = []
        for i in range(0, n, per_slab):
            slab = nodes[i:i + per_slab]
            slab.sort(key=lambda x: (x.mbr[1] + x.mbr[3]) / 2.0)
            for j in range(0, len(slab), self.capacity):
                bucket = slab[j:j + self.capacity]
                parents.append(self._make_internal(bucket))
        return parents

    def _make_internal(self, children: List[STRNode]) -> STRNode:
        mbr = _union_mbr(c.mbr for c in children)
        t_min = min(c.t_range[0] for c in children)
        t_max = max(c.t_range[1] for c in children)
        edges: Set[int] = set()
        for c in children:
            edges.update(c.edge_ids)
        return STRNode(is_leaf=False, mbr=mbr, t_range=(t_min, t_max),
                       edge_ids=edges, children=children)

    # ---- Query ----------------------------------------------------------
    def query(self, region: BBox,
              t_range: Tuple[float, float]
              ) -> Tuple[List[TrajectorySegment], QueryStats]:
        stats = QueryStats()
        if self.root is None:
            return [], stats

        query_edges: Optional[Set[int]] = None
        if self.use_road_pruning and self._network is not None:
            query_edges = self._compute_query_edges(region)

        candidates: List[TrajectorySegment] = []
        self._traverse(self.root, region, t_range, query_edges,
                       candidates, stats)
        stats.candidates_before_refine = len(candidates)

        # Phase 2 refinement. Intersection check on segment geometry + time.
        from shapely.geometry import box
        region_geom = box(*region)
        result: List[TrajectorySegment] = []
        for s in candidates:
            if not _interval_intersects((s.t_start, s.t_end), t_range):
                continue
            if not _mbr_intersects(s.mbr, region):
                continue
            if query_edges is not None and s.edge_id not in query_edges:
                continue
            if s.geometry is not None and not region_geom.intersects(s.geometry):
                continue
            result.append(s)
        stats.candidates_after_refine = len(result)
        return result, stats

    def _compute_query_edges(self, region: BBox) -> Set[int]:
        assert self._network is not None
        from shapely.geometry import box
        region_geom = box(*region)
        result: Set[int] = set()
        if self._edge_rtree is not None:
            candidate_ids = self._edge_rtree.intersection(region)
            for eid in candidate_ids:
                edge = self._network.edge_by_id[eid]
                if region_geom.intersects(edge.geometry):
                    result.add(eid)
        else:
            for e in self._network.edges:
                if region_geom.intersects(e.geometry):
                    result.add(e.edge_id)
        return result

    def _traverse(self, node: STRNode, region: BBox,
                  t_range: Tuple[float, float],
                  query_edges: Optional[Set[int]],
                  out: List[TrajectorySegment],
                  stats: QueryStats) -> None:
        stats.nodes_visited += 1
        if not _interval_intersects(node.t_range, t_range):
            stats.nodes_pruned_temporal += 1
            return
        if not _mbr_intersects(node.mbr, region):
            stats.nodes_pruned_spatial += 1
            return
        if query_edges is not None and node.edge_ids.isdisjoint(query_edges):
            stats.nodes_pruned_road += 1
            return

        if node.is_leaf:
            out.extend(node.segments)
            return

        for child in node.children:
            self._traverse(child, region, t_range, query_edges, out, stats)

    # ---- Introspection --------------------------------------------------
    def node_count(self) -> Tuple[int, int]:
        leaves = internals = 0

        def walk(n: Optional[STRNode]) -> None:
            nonlocal leaves, internals
            if n is None: return
            if n.is_leaf:
                leaves += 1
            else:
                internals += 1
                for c in n.children:
                    walk(c)

        walk(self.root)
        return leaves, internals

    def memory_bytes(self) -> int:
        """Rough memory footprint of the whole tree (sys.getsizeof-based).

        Counts per-node dataclass overhead, the mbr tuple, the t_range tuple,
        the edge_ids set, and the children / segment list references.
        """
        import sys

        total = 0

        def walk(n: Optional[STRNode]) -> None:
            nonlocal total
            if n is None:
                return
            total += sys.getsizeof(n)
            total += sys.getsizeof(n.mbr)
            total += sys.getsizeof(n.t_range)
            total += sys.getsizeof(n.edge_ids)
            total += sum(sys.getsizeof(eid) for eid in n.edge_ids)
            total += sys.getsizeof(n.children)
            total += sys.getsizeof(n.segments)
            for s in n.segments:
                total += sys.getsizeof(s)
            for c in n.children:
                walk(c)

        walk(self.root)
        return total

    def depth(self) -> int:
        def walk(n: Optional[STRNode]) -> int:
            if n is None:
                return 0
            if n.is_leaf:
                return 1
            return 1 + max(walk(c) for c in n.children)
        return walk(self.root)
