"""Baseline query processors for the ST-RoadIndex demo.

LinearScan: sequential filter over all trajectory segments (no index).
StrTreeBaseline: bulk-loaded R-tree with no temporal or road augmentation;
                 uses the `rtree` package (spatial-only), then filters time.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Sequence, Tuple

from rtree import index as rtree_index  # type: ignore

from data_gen import TrajectorySegment
from st_roadindex import BBox, QueryStats, _interval_intersects, _mbr_intersects


class LinearScan:
    def __init__(self) -> None:
        self.segments: List[TrajectorySegment] = []

    def build(self, segments: Sequence[TrajectorySegment]) -> None:
        self.segments = list(segments)

    def query(self, region: BBox,
              t_range: Tuple[float, float]
              ) -> Tuple[List[TrajectorySegment], QueryStats]:
        from shapely.geometry import box
        region_geom = box(*region)
        stats = QueryStats()
        result: List[TrajectorySegment] = []
        for s in self.segments:
            stats.nodes_visited += 1
            if not _interval_intersects((s.t_start, s.t_end), t_range):
                continue
            if not _mbr_intersects(s.mbr, region):
                continue
            if s.geometry is not None and not region_geom.intersects(s.geometry):
                continue
            result.append(s)
        stats.candidates_before_refine = len(self.segments)
        stats.candidates_after_refine = len(result)
        return result, stats


class StrTreeBaseline:
    """Spatial-only STR R-tree. Time filter runs as a post-pass on hits."""

    def __init__(self) -> None:
        self.idx: rtree_index.Index | None = None
        self.segments: List[TrajectorySegment] = []

    def build(self, segments: Sequence[TrajectorySegment]) -> None:
        self.segments = list(segments)
        props = rtree_index.Property()
        props.leaf_capacity = 50
        props.fill_factor = 0.9

        def gen():
            for i, s in enumerate(self.segments):
                yield (i, s.mbr, None)

        self.idx = rtree_index.Index(gen(), properties=props)

    def query(self, region: BBox,
              t_range: Tuple[float, float]
              ) -> Tuple[List[TrajectorySegment], QueryStats]:
        from shapely.geometry import box
        region_geom = box(*region)
        stats = QueryStats()
        assert self.idx is not None
        hits = list(self.idx.intersection(region))
        stats.nodes_visited = len(hits)  # spatial candidates
        stats.candidates_before_refine = len(hits)

        result: List[TrajectorySegment] = []
        for i in hits:
            s = self.segments[i]
            if not _interval_intersects((s.t_start, s.t_end), t_range):
                continue
            if s.geometry is not None and not region_geom.intersects(s.geometry):
                continue
            result.append(s)
        stats.candidates_after_refine = len(result)
        return result, stats
