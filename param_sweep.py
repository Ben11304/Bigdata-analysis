"""Parameter sweep benchmark (report section 7.1 Table 4).

Sweeps four axes independently while holding the others at defaults:
  * number of moving objects
  * query spatial window (as fraction of the network bbox side)
  * query temporal window length (seconds)
  * index node capacity C

Outputs:
  - output/sweep_results.csv
  - output/scalability_objects.png
  - output/scalability_window.png
  - output/scalability_time.png
  - output/scalability_capacity.png
  - output/memory_vs_segments.png
"""

from __future__ import annotations

import csv
import os
import time
from dataclasses import asdict, dataclass
from statistics import mean
from typing import Dict, List, Sequence, Tuple

import matplotlib.pyplot as plt

from baselines import LinearScan, StrTreeBaseline
from benchmark import QueryCase, sample_queries
from data_gen import RoadNetwork, generate_trajectories, get_network
from metrics import score
from st_roadindex import STRoadIndex


@dataclass
class SweepRow:
    axis: str
    value: float
    objects: int
    segments: int
    method: str
    build_s: float
    avg_query_ms: float
    std_query_ms: float
    avg_nodes_visited: float
    avg_pruning_pct: float
    avg_precision: float
    avg_recall: float
    avg_f1: float
    memory_mb: float


DEFAULTS = dict(
    objects=500,
    segments_per_object=60,
    n_queries=25,
    win_frac=0.15,
    time_window_sec=1800.0,
    capacity=50,
)


def _stdev(xs: List[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = sum(xs) / len(xs)
    return (sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) ** 0.5


def _run_one(net: RoadNetwork, segments, queries: List[QueryCase],
             axis: str, value: float, capacity: int) -> List[SweepRow]:
    """Run three methods and return one SweepRow per method."""
    ls = LinearScan(); t0 = time.perf_counter(); ls.build(segments)
    ls_build = time.perf_counter() - t0

    rt = StrTreeBaseline(); t0 = time.perf_counter(); rt.build(segments)
    rt_build = time.perf_counter() - t0

    sti = STRoadIndex(node_capacity=capacity, use_road_pruning=True)
    t0 = time.perf_counter(); sti.build(segments, net)
    sti_build = time.perf_counter() - t0

    def bench(method_name: str, method) -> Tuple[List[float], List[int],
                                                  List[float], List]:
        times, nodes, pp, outs = [], [], [], []
        for q in queries:
            t0 = time.perf_counter()
            out, stats = method.query(q.region, q.t_range)
            dt = (time.perf_counter() - t0) * 1000
            times.append(dt); outs.append(out)
            nodes.append(stats.nodes_visited)
            if method_name == "LinearScan":
                pp.append(0.0)
            elif method_name == "STR-tree":
                pp.append(1.0 - stats.candidates_before_refine / max(1, len(segments)))
            else:
                total = (stats.nodes_visited
                         + stats.nodes_pruned_temporal
                         + stats.nodes_pruned_spatial
                         + stats.nodes_pruned_road)
                pruned = (stats.nodes_pruned_temporal
                          + stats.nodes_pruned_spatial
                          + stats.nodes_pruned_road)
                pp.append(pruned / max(1, total))
        return times, nodes, pp, outs

    ls_t, ls_n, ls_p, ls_out = bench("LinearScan", ls)
    rt_t, rt_n, rt_p, rt_out = bench("STR-tree", rt)
    sti_t, sti_n, sti_p, sti_out = bench("ST-RoadIndex", sti)

    qr_rt = score(rt_out, ls_out)
    qr_sti = score(sti_out, ls_out)

    def _row(method: str, build_s: float, times, nodes, pp, precision, recall, f1, mem_mb) -> SweepRow:
        return SweepRow(
            axis=axis, value=float(value),
            objects=DEFAULTS["objects"] if axis != "objects" else int(value),
            segments=len(segments), method=method, build_s=build_s,
            avg_query_ms=mean(times), std_query_ms=_stdev(times),
            avg_nodes_visited=mean(nodes), avg_pruning_pct=mean(pp) * 100,
            avg_precision=precision, avg_recall=recall, avg_f1=f1,
            memory_mb=mem_mb,
        )

    return [
        _row("LinearScan", ls_build, ls_t, ls_n, ls_p, 1.0, 1.0, 1.0, 0.0),
        _row("STR-tree", rt_build, rt_t, rt_n, rt_p,
             qr_rt.avg_precision, qr_rt.avg_recall, qr_rt.avg_f1, 0.0),
        _row("ST-RoadIndex", sti_build, sti_t, sti_n, sti_p,
             qr_sti.avg_precision, qr_sti.avg_recall, qr_sti.avg_f1,
             sti.memory_bytes() / (1024 * 1024)),
    ]


def run_sweep(out_dir: str = "output",
              prefer_osmnx: bool = True,
              place: str = "Kent, Ohio, USA") -> List[SweepRow]:
    os.makedirs(out_dir, exist_ok=True)
    net, src = get_network(prefer_osmnx=prefer_osmnx, place=place)
    print(f"[sweep] network: {src} (nodes={len(net.graph.nodes)} "
          f"edges={len(net.edges)})")

    base_segments = generate_trajectories(
        net, n_objects=DEFAULTS["objects"],
        segments_per_object=DEFAULTS["segments_per_object"])
    base_queries = sample_queries(
        net.bbox, base_segments, n_queries=DEFAULTS["n_queries"],
        win_frac=DEFAULTS["win_frac"],
        time_window_sec=DEFAULTS["time_window_sec"])

    rows: List[SweepRow] = []

    # Axis 1: number of objects
    for n in [100, 300, 500, 1000, 2000]:
        segs = generate_trajectories(
            net, n_objects=n,
            segments_per_object=DEFAULTS["segments_per_object"])
        qs = sample_queries(net.bbox, segs,
                            n_queries=DEFAULTS["n_queries"],
                            win_frac=DEFAULTS["win_frac"],
                            time_window_sec=DEFAULTS["time_window_sec"])
        print(f"[sweep] objects={n} segments={len(segs)}")
        rows.extend(_run_one(net, segs, qs, "objects", n,
                             DEFAULTS["capacity"]))

    # Axis 2: spatial window (fraction of bbox side)
    for w in [0.05, 0.10, 0.15, 0.25, 0.40]:
        qs = sample_queries(net.bbox, base_segments,
                            n_queries=DEFAULTS["n_queries"],
                            win_frac=w,
                            time_window_sec=DEFAULTS["time_window_sec"])
        print(f"[sweep] win_frac={w}")
        rows.extend(_run_one(net, base_segments, qs,
                             "win_frac", w, DEFAULTS["capacity"]))

    # Axis 3: time window length (seconds)
    for t_sec in [300, 1800, 3600, 21600]:  # 5min, 30min, 1h, 6h
        qs = sample_queries(net.bbox, base_segments,
                            n_queries=DEFAULTS["n_queries"],
                            win_frac=DEFAULTS["win_frac"],
                            time_window_sec=float(t_sec))
        print(f"[sweep] time_sec={t_sec}")
        rows.extend(_run_one(net, base_segments, qs,
                             "time_sec", t_sec, DEFAULTS["capacity"]))

    # Axis 4: node capacity C (only ST-RoadIndex is sensitive, but run all)
    for c in [10, 25, 50, 100]:
        print(f"[sweep] capacity={c}")
        rows.extend(_run_one(net, base_segments, base_queries,
                             "capacity", c, c))

    # Save CSV
    csv_path = os.path.join(out_dir, "sweep_results.csv")
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(asdict(rows[0]).keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))
    print(f"[sweep] wrote {csv_path}")

    _plot_axis(rows, "objects",  "# moving objects", "log",
               os.path.join(out_dir, "scalability_objects.png"))
    _plot_axis(rows, "win_frac", "Query window (fraction of bbox)",  "linear",
               os.path.join(out_dir, "scalability_window.png"))
    _plot_axis(rows, "time_sec", "Query time window (seconds)",      "log",
               os.path.join(out_dir, "scalability_time.png"))
    _plot_axis(rows, "capacity", "Node capacity C",                  "linear",
               os.path.join(out_dir, "scalability_capacity.png"))
    _plot_memory(rows, os.path.join(out_dir, "memory_vs_segments.png"))
    _plot_pruning_breakdown(rows,
                            os.path.join(out_dir, "pruning_breakdown.png"))
    return rows


def _plot_axis(rows: List[SweepRow], axis: str, xlabel: str,
               xscale: str, out_path: str) -> None:
    data: Dict[str, List[Tuple[float, float, float]]] = {
        "LinearScan": [], "STR-tree": [], "ST-RoadIndex": []}
    for r in rows:
        if r.axis != axis:
            continue
        data[r.method].append((r.value, r.avg_query_ms, r.std_query_ms))

    fig, ax = plt.subplots(figsize=(6.2, 4.0))
    colors = {"LinearScan": "#8c8c8c", "STR-tree": "#1f77b4",
              "ST-RoadIndex": "#d62728"}
    markers = {"LinearScan": "s", "STR-tree": "^", "ST-RoadIndex": "o"}
    for name, pts in data.items():
        pts.sort()
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        es = [p[2] for p in pts]
        ax.errorbar(xs, ys, yerr=es, capsize=3, marker=markers[name],
                    color=colors[name], label=name, linewidth=1.8, markersize=7)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Avg. query time (ms)")
    if xscale == "log":
        ax.set_xscale("log")
    ax.set_yscale("log")
    ax.grid(True, which="both", linestyle=":", alpha=0.5)
    ax.legend(loc="best", frameon=True)
    ax.set_title(f"Scalability on {xlabel}")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def _plot_memory(rows: List[SweepRow], out_path: str) -> None:
    xs, ys = [], []
    for r in rows:
        if r.axis == "objects" and r.method == "ST-RoadIndex":
            xs.append(r.segments); ys.append(r.memory_mb)
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    xs = [xs[i] for i in order]; ys = [ys[i] for i in order]
    fig, ax = plt.subplots(figsize=(6.0, 3.8))
    ax.plot(xs, ys, "-o", color="#d62728", linewidth=2)
    ax.set_xlabel("# trajectory segments")
    ax.set_ylabel("Index memory (MB)")
    ax.set_title("ST-RoadIndex memory footprint")
    ax.grid(True, linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def _plot_pruning_breakdown(rows: List[SweepRow], out_path: str) -> None:
    # Use one slice (objects axis) to show pruning power per method
    methods = ["LinearScan", "STR-tree", "ST-RoadIndex"]
    pruning: Dict[str, List[float]] = {m: [] for m in methods}
    xs: List[int] = []
    seen_x = set()
    for r in rows:
        if r.axis != "objects":
            continue
        if r.method == "LinearScan" and r.objects not in seen_x:
            xs.append(r.objects); seen_x.add(r.objects)
        pruning[r.method].append(r.avg_pruning_pct)

    fig, ax = plt.subplots(figsize=(6.0, 3.8))
    for m in methods:
        ax.plot(xs, pruning[m], "-o", label=m, linewidth=2)
    ax.set_xscale("log")
    ax.set_xlabel("# moving objects")
    ax.set_ylabel("Pruning power (%)")
    ax.set_ylim(-5, 105)
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="best")
    ax.set_title("Pruning power vs. data size")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    rows = run_sweep(out_dir="output")
    print(f"\n[sweep] done. {len(rows)} rows written.")
