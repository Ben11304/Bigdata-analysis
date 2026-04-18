"""Benchmark harness for ST-RoadIndex vs. baselines."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from statistics import mean, stdev
from typing import Dict, List, Sequence, Tuple

from baselines import LinearScan, StrTreeBaseline
from data_gen import RoadNetwork, TrajectorySegment
from st_roadindex import BBox, STRoadIndex


@dataclass
class QueryCase:
    region: BBox
    t_range: Tuple[float, float]


def sample_queries(bbox: BBox,
                   segments: Sequence[TrajectorySegment],
                   n_queries: int = 30,
                   win_frac: float = 0.08,
                   time_window_sec: float = 1800.0,
                   seed: int = 1) -> List[QueryCase]:
    rng = random.Random(seed)
    minx, miny, maxx, maxy = bbox
    w = (maxx - minx) * win_frac
    h = (maxy - miny) * win_frac

    t_min = min(s.t_start for s in segments)
    t_max = max(s.t_end for s in segments)

    qs: List[QueryCase] = []
    for _ in range(n_queries):
        cx = rng.uniform(minx + w / 2, maxx - w / 2)
        cy = rng.uniform(miny + h / 2, maxy - h / 2)
        region = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        ts = rng.uniform(t_min, max(t_min, t_max - time_window_sec))
        te = ts + time_window_sec
        qs.append(QueryCase(region=region, t_range=(ts, te)))
    return qs


@dataclass
class MethodResult:
    name: str
    build_s: float
    query_times_ms: List[float]
    nodes_visited: List[int]
    result_sizes: List[int]
    pruning_power: List[float]  # 0..1 fraction of leaves pruned (index only)

    @property
    def mean_ms(self) -> float:
        return mean(self.query_times_ms) if self.query_times_ms else 0.0

    @property
    def std_ms(self) -> float:
        return (stdev(self.query_times_ms)
                if len(self.query_times_ms) > 1 else 0.0)


def run_benchmark(segments: List[TrajectorySegment], net: RoadNetwork,
                  queries: List[QueryCase]) -> Dict[str, MethodResult]:
    results: Dict[str, MethodResult] = {}

    # Linear Scan
    ls = LinearScan()
    t0 = time.perf_counter()
    ls.build(segments)
    ls_build = time.perf_counter() - t0
    res = MethodResult("LinearScan", ls_build, [], [], [], [])
    for q in queries:
        t0 = time.perf_counter()
        out, stats = ls.query(q.region, q.t_range)
        dt = (time.perf_counter() - t0) * 1000
        res.query_times_ms.append(dt)
        res.nodes_visited.append(stats.nodes_visited)
        res.result_sizes.append(len(out))
        res.pruning_power.append(0.0)
    results["LinearScan"] = res

    # STR-tree
    rt = StrTreeBaseline()
    t0 = time.perf_counter()
    rt.build(segments)
    rt_build = time.perf_counter() - t0
    res = MethodResult("STR-tree", rt_build, [], [], [], [])
    for q in queries:
        t0 = time.perf_counter()
        out, stats = rt.query(q.region, q.t_range)
        dt = (time.perf_counter() - t0) * 1000
        res.query_times_ms.append(dt)
        res.nodes_visited.append(stats.nodes_visited)
        res.result_sizes.append(len(out))
        res.pruning_power.append(
            1.0 - stats.candidates_before_refine / max(1, len(segments)))
    results["STR-tree"] = res

    # ST-RoadIndex (proposed)
    sti = STRoadIndex(node_capacity=50, use_road_pruning=True)
    t0 = time.perf_counter()
    sti.build(segments, net)
    sti_build = time.perf_counter() - t0
    leaves, internals = sti.node_count()
    res = MethodResult(f"ST-RoadIndex (leaves={leaves})",
                       sti_build, [], [], [], [])
    for q in queries:
        t0 = time.perf_counter()
        out, stats = sti.query(q.region, q.t_range)
        dt = (time.perf_counter() - t0) * 1000
        res.query_times_ms.append(dt)
        res.nodes_visited.append(stats.nodes_visited)
        res.result_sizes.append(len(out))
        total = stats.nodes_visited + stats.nodes_pruned_temporal \
                + stats.nodes_pruned_spatial + stats.nodes_pruned_road
        pruned = (stats.nodes_pruned_temporal + stats.nodes_pruned_spatial
                  + stats.nodes_pruned_road)
        res.pruning_power.append(pruned / max(1, total))
    results["ST-RoadIndex"] = res

    return results


def format_results(results: Dict[str, MethodResult]) -> str:
    lines = []
    lines.append(f"{'Method':<28}{'Build (s)':>12}"
                 f"{'Avg Q (ms)':>14}{'Std (ms)':>12}"
                 f"{'Avg Nodes':>14}{'Pruning':>12}")
    lines.append("-" * 92)
    for name, r in results.items():
        pp = mean(r.pruning_power) if r.pruning_power else 0.0
        nv = mean(r.nodes_visited) if r.nodes_visited else 0.0
        lines.append(f"{r.name:<28}{r.build_s:>12.3f}"
                     f"{r.mean_ms:>14.3f}{r.std_ms:>12.3f}"
                     f"{nv:>14.1f}{pp*100:>11.1f}%")
    return "\n".join(lines)
