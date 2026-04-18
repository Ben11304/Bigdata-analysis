"""Produce PNG figures suitable for the report's Section 7 screen captures.

These maps are rendered with matplotlib directly (headless) so they look
clean in a Word document. Three scenes are produced:

  output/map_full_network.png   - the whole Kent, OH road network
  output/map_query_result.png   - road network + all segments + query box + matches
  output/map_pruning.png        - which road edges intersect the query region
"""

from __future__ import annotations

import os
from typing import Sequence

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from benchmark import sample_queries
from data_gen import RoadNetwork, TrajectorySegment, generate_trajectories, get_network
from st_roadindex import STRoadIndex


def _draw_network(ax, net: RoadNetwork, color="#b5b5b5", lw=0.5) -> None:
    for e in net.edges:
        xs, ys = zip(*list(e.geometry.coords))
        ax.plot(xs, ys, color=color, linewidth=lw, zorder=1)


def _draw_segments(ax, segs: Sequence[TrajectorySegment],
                   color: str, lw: float = 0.8, alpha: float = 0.6,
                   zorder: int = 2) -> None:
    for s in segs:
        xs = [s.start_point[0], s.end_point[0]]
        ys = [s.start_point[1], s.end_point[1]]
        ax.plot(xs, ys, color=color, linewidth=lw, alpha=alpha, zorder=zorder)


def _style_ax(ax, net: RoadNetwork, title: str) -> None:
    minx, miny, maxx, maxy = net.bbox
    pad_x = (maxx - minx) * 0.02
    pad_y = (maxy - miny) * 0.02
    ax.set_xlim(minx - pad_x, maxx + pad_x)
    ax.set_ylim(miny - pad_y, maxy + pad_y)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=11)
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.grid(True, linestyle=":", alpha=0.4)


def render_all(out_dir: str = "output") -> None:
    os.makedirs(out_dir, exist_ok=True)
    net, src = get_network(prefer_osmnx=True)
    print(f"[render] network={src} nodes={len(net.graph.nodes)} "
          f"edges={len(net.edges)}")

    segments = generate_trajectories(net, n_objects=500,
                                     segments_per_object=60, seed=7)
    queries = sample_queries(net.bbox, segments, n_queries=10,
                             win_frac=0.22, time_window_sec=3600.0, seed=11)

    # Pick a query that yields a decent number of matches for the figure
    sti = STRoadIndex(node_capacity=50, use_road_pruning=True)
    sti.build(segments, net)
    best_q = None
    best_hits = -1
    best_match = []
    for q in queries:
        out, _ = sti.query(q.region, q.t_range)
        if len(out) > best_hits:
            best_hits = len(out); best_q = q; best_match = out
    assert best_q is not None
    query_edges = sti._compute_query_edges(best_q.region)

    # Fig 1 - full network
    fig, ax = plt.subplots(figsize=(7, 6))
    _draw_network(ax, net, color="#4a4a4a", lw=0.7)
    _style_ax(ax, net, f"OpenStreetMap road network — Kent, Ohio\n"
                       f"{len(net.graph.nodes)} nodes, {len(net.edges)} edges")
    fig.tight_layout(); fig.savefig(os.path.join(out_dir, "map_full_network.png"),
                                    dpi=160)
    plt.close(fig)

    # Fig 2 - query result
    fig, ax = plt.subplots(figsize=(7.5, 6))
    _draw_network(ax, net, color="#c8c8c8", lw=0.5)
    _draw_segments(ax, segments, color="#8e9ba6", lw=0.4, alpha=0.25)
    _draw_segments(ax, best_match, color="#c1272d", lw=1.4, alpha=0.95,
                   zorder=4)
    minx, miny, maxx, maxy = best_q.region
    ax.add_patch(Rectangle((minx, miny), maxx - minx, maxy - miny,
                           fill=True, facecolor="#1f4e79", alpha=0.12,
                           edgecolor="#1f4e79", linewidth=2.0, zorder=3))
    _style_ax(ax, net,
              f"Query result\n"
              f"|segments|={len(segments):,}  "
              f"window={(maxx - minx):.4f}°×{(maxy - miny):.4f}°  "
              f"matches={len(best_match)}")
    ax.legend(handles=[
        plt.Line2D([0], [0], color="#c8c8c8", lw=1.5, label="Road network"),
        plt.Line2D([0], [0], color="#8e9ba6", lw=1.5,
                   label="Trajectory segments (all)"),
        plt.Line2D([0], [0], color="#c1272d", lw=2,
                   label="Matching segments"),
        plt.Rectangle((0, 0), 1, 1, facecolor="#1f4e79", alpha=0.3,
                      edgecolor="#1f4e79", label="Query region R"),
    ], loc="lower left", fontsize=8, framealpha=0.9)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "map_query_result.png"), dpi=160)
    plt.close(fig)

    # Fig 3 - road-edge pruning visualization
    fig, ax = plt.subplots(figsize=(7.5, 6))
    for e in net.edges:
        xs, ys = zip(*list(e.geometry.coords))
        if e.edge_id in query_edges:
            ax.plot(xs, ys, color="#d67b26", linewidth=2.2, zorder=3)
        else:
            ax.plot(xs, ys, color="#cccccc", linewidth=0.5, zorder=1)
    minx, miny, maxx, maxy = best_q.region
    ax.add_patch(Rectangle((minx, miny), maxx - minx, maxy - miny,
                           fill=True, facecolor="#1f4e79", alpha=0.15,
                           edgecolor="#1f4e79", linewidth=2.0, zorder=2))
    _style_ax(ax, net,
              f"Road-network pruning (Lemma 2)\n"
              f"|E_Q|={len(query_edges)} of {len(net.edges)} edges intersect R "
              f"({len(query_edges)*100/len(net.edges):.1f}%)")
    ax.legend(handles=[
        plt.Line2D([0], [0], color="#cccccc", lw=1, label="Other edges"),
        plt.Line2D([0], [0], color="#d67b26", lw=2.4,
                   label="E_Q (intersect R)"),
        plt.Rectangle((0, 0), 1, 1, facecolor="#1f4e79", alpha=0.3,
                      edgecolor="#1f4e79", label="Query region R"),
    ], loc="lower left", fontsize=8, framealpha=0.9)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "map_pruning.png"), dpi=160)
    plt.close(fig)

    print(f"[render] wrote 3 PNG maps to {out_dir}/")


if __name__ == "__main__":
    render_all()
