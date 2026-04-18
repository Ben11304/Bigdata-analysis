"""End-to-end runnable demo for the ST-RoadIndex project.

Usage:  python run_demo.py [--objects N] [--segments M] [--no-osmnx]

Outputs:
  output/demo_map.html     - interactive Folium map with sample query
  output/benchmark.png     - query latency + pruning power charts
  output/benchmark.txt     - tabular benchmark results
"""

from __future__ import annotations

import argparse
import os
import time
from datetime import datetime, timedelta

from baselines import StrTreeBaseline
from benchmark import format_results, run_benchmark, sample_queries
from data_gen import generate_trajectories, get_network
from st_roadindex import STRoadIndex
from viz import build_demo_map, render_benchmark_chart


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--objects", type=int, default=400,
                   help="Number of moving objects (trajectories).")
    p.add_argument("--segments", type=int, default=60,
                   help="Segments per trajectory (road walk length).")
    p.add_argument("--queries", type=int, default=25,
                   help="Random queries to run in the benchmark.")
    p.add_argument("--no-osmnx", action="store_true",
                   help="Skip OSMnx (use synthetic grid instead).")
    p.add_argument("--place", default="Kent, Ohio, USA")
    p.add_argument("--out", default="output")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)

    print("=" * 72)
    print("  ST-RoadIndex - Spatio-Temporal Range Query Demo")
    print("=" * 72)

    t0 = time.perf_counter()
    net, src = get_network(prefer_osmnx=not args.no_osmnx, place=args.place)
    print(f"[1/5] Road network loaded ({src}) in {time.perf_counter() - t0:.2f}s")
    print(f"      nodes={len(net.graph.nodes)} edges={len(net.edges)}"
          f"  bbox={net.bbox}")

    t0 = time.perf_counter()
    segments = generate_trajectories(net,
                                     n_objects=args.objects,
                                     segments_per_object=args.segments)
    print(f"[2/5] Generated {len(segments):,} trajectory segments "
          f"in {time.perf_counter() - t0:.2f}s")

    queries = sample_queries(net.bbox, segments, n_queries=args.queries,
                             win_frac=0.18, time_window_sec=3600.0)
    print(f"[3/5] Sampled {len(queries)} random spatio-temporal queries")

    print("[4/5] Running benchmark (LinearScan vs STR-tree vs ST-RoadIndex)...")
    results = run_benchmark(segments, net, queries)
    table = format_results(results)
    print()
    print(table)
    print()

    with open(os.path.join(args.out, "benchmark.txt"), "w") as f:
        f.write("ST-RoadIndex benchmark results\n")
        f.write(f"Network source : {src}\n")
        f.write(f"Segments       : {len(segments):,}\n")
        f.write(f"Queries        : {len(queries)}\n")
        f.write(f"Generated at   : {datetime.now().isoformat(timespec='seconds')}\n")
        f.write("\n")
        f.write(table + "\n")

    render_benchmark_chart(results, os.path.join(args.out, "benchmark.png"))

    # Build a showcase map for the first query
    q = queries[0]
    sti = STRoadIndex(node_capacity=50, use_road_pruning=True)
    sti.build(segments, net)
    match, stats = sti.query(q.region, q.t_range)
    query_edges = sti._compute_query_edges(q.region)

    sti_r = results["ST-RoadIndex"]
    rt_r = results["STR-tree"]
    ls_r = results["LinearScan"]

    stats_html = f"""
    <div><b>Network:</b> {src}</div>
    <div><b>Segments:</b> {len(segments):,} &nbsp;
         <b>Index leaves:</b> {sti.node_count()[0]}</div>
    <div><b>Query window:</b>
         {(q.region[2]-q.region[0]):.4f}&deg; x
         {(q.region[3]-q.region[1]):.4f}&deg;</div>
    <div><b>Result size:</b> {len(match)} segments,
         {len({s.object_id for s in match})} unique objects</div>
    <hr style='margin: 6px 0;'/>
    <div><b>Query latency (avg ms):</b></div>
    <div>&nbsp;&nbsp;Linear Scan &nbsp;&nbsp; {ls_r.mean_ms:.2f}</div>
    <div>&nbsp;&nbsp;STR-tree &nbsp;&nbsp; {rt_r.mean_ms:.2f}</div>
    <div>&nbsp;&nbsp;<b>ST-RoadIndex {sti_r.mean_ms:.2f}</b>
         (speedup {ls_r.mean_ms / max(sti_r.mean_ms, 0.001):.1f}x vs scan)</div>
    """

    build_demo_map(net, segments, match, q.region, q.t_range,
                   list(query_edges), stats_html,
                   out_path=os.path.join(args.out, "demo_map.html"))

    print(f"[5/5] Artifacts written to {os.path.abspath(args.out)}/")
    print(f"      - demo_map.html  (interactive Folium map)")
    print(f"      - benchmark.png  (latency + pruning chart)")
    print(f"      - benchmark.txt  (tabular results)")
    print()
    print("Tip: open demo_map.html in a browser to explore.")


if __name__ == "__main__":
    main()
