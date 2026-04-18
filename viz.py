"""Folium-based visualization for ST-RoadIndex demo output."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, Iterable, List, Sequence, Tuple

import folium
from folium.features import DivIcon

from baselines import StrTreeBaseline
from benchmark import MethodResult
from data_gen import RoadEdge, RoadNetwork, TrajectorySegment
from st_roadindex import BBox, STRoadIndex


def _folium_map_center(bbox: BBox) -> Tuple[float, float]:
    minx, miny, maxx, maxy = bbox
    return ((miny + maxy) / 2, (minx + maxx) / 2)


def draw_network(m: folium.Map, net: RoadNetwork,
                 highlight_edges: Sequence[int] = ()) -> None:
    fg = folium.FeatureGroup(name="Road network", show=True)
    highlight = set(highlight_edges)
    for e in net.edges:
        coords = [(y, x) for x, y in e.geometry.coords]
        color = "#ff4500" if e.edge_id in highlight else "#888888"
        weight = 4 if e.edge_id in highlight else 1.5
        folium.PolyLine(coords, color=color, weight=weight, opacity=0.8,
                        tooltip=f"edge {e.edge_id}").add_to(fg)
    fg.add_to(m)


def draw_segments(m: folium.Map,
                  segments: Iterable[TrajectorySegment],
                  color: str, name: str,
                  max_items: int = 5000) -> None:
    fg = folium.FeatureGroup(name=name, show=True)
    for i, s in enumerate(segments):
        if i >= max_items:
            break
        coords = [(s.start_point[1], s.start_point[0]),
                  (s.end_point[1], s.end_point[0])]
        folium.PolyLine(coords, color=color, weight=2.5, opacity=0.85,
                        tooltip=(f"obj={s.object_id} edge={s.edge_id} "
                                 f"t=[{datetime.fromtimestamp(s.t_start):%H:%M:%S}"
                                 f" - {datetime.fromtimestamp(s.t_end):%H:%M:%S}]")
                        ).add_to(fg)
    fg.add_to(m)


def draw_query_box(m: folium.Map, region: BBox,
                   t_range: Tuple[float, float]) -> None:
    minx, miny, maxx, maxy = region
    folium.Rectangle(
        bounds=[(miny, minx), (maxy, maxx)],
        color="#1e90ff", weight=2.5, fill=True, fill_opacity=0.12,
        tooltip=(f"Query region   "
                 f"t=[{datetime.fromtimestamp(t_range[0]):%H:%M:%S} - "
                 f"{datetime.fromtimestamp(t_range[1]):%H:%M:%S}]"),
    ).add_to(m)


def build_demo_map(net: RoadNetwork,
                   all_segments: Sequence[TrajectorySegment],
                   matching_segments: Sequence[TrajectorySegment],
                   region: BBox,
                   t_range: Tuple[float, float],
                   query_edges: Sequence[int],
                   stats_html: str,
                   out_path: str) -> None:
    center = _folium_map_center(net.bbox)
    m = folium.Map(location=center, zoom_start=14, tiles="cartodbpositron")
    draw_network(m, net, highlight_edges=query_edges)
    draw_segments(m, all_segments, "#9aa0a6", "All trajectory segments",
                  max_items=2000)
    draw_segments(m, matching_segments, "#d11a2a",
                  "Matches (ST-RoadIndex result)", max_items=2000)
    draw_query_box(m, region, t_range)
    folium.LayerControl(collapsed=False).add_to(m)

    title_html = f"""
    <div style='position: fixed; top: 12px; left: 60px; z-index: 9999;
                background: white; padding: 12px 16px; border-radius: 6px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.15); font-family: sans-serif;
                font-size: 13px; max-width: 420px;'>
      <div style='font-size: 16px; font-weight: 600; margin-bottom: 6px;'>
        ST-RoadIndex Demo
      </div>
      {stats_html}
    </div>
    """
    m.get_root().html.add_child(folium.Element(title_html))
    m.save(out_path)


def render_benchmark_chart(results: Dict[str, MethodResult],
                           out_path: str) -> None:
    import matplotlib.pyplot as plt

    names = list(results.keys())
    means = [results[n].mean_ms for n in names]
    stds = [results[n].std_ms for n in names]
    pruning = [sum(results[n].pruning_power) / max(1, len(results[n].pruning_power)) * 100
               for n in names]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))

    colors = ["#8c8c8c", "#1f77b4", "#d62728"]
    ax1.bar(names, means, yerr=stds, capsize=6, color=colors[:len(names)])
    ax1.set_ylabel("Avg. query time (ms)")
    ax1.set_title("Query latency (lower is better)")
    for i, v in enumerate(means):
        ax1.text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=9)

    ax2.bar(names, pruning, color=colors[:len(names)])
    ax2.set_ylabel("Pruning power (%)")
    ax2.set_title("Index pruning power (higher is better)")
    ax2.set_ylim(0, 100)
    for i, v in enumerate(pruning):
        ax2.text(i, v + 1, f"{v:.1f}%", ha="center", va="bottom", fontsize=9)

    plt.tight_layout()
    plt.savefig(out_path, dpi=140)
    plt.close(fig)
