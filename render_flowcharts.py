"""Publication-quality flowcharts for the report.

  output/flowchart_system.png   - overall system pipeline (§5.1)
  output/flowchart_gui.png      - GUI module structure (§6.1-6.2)
  output/diagram_node.png       - augmented node layout (§5.2)
  output/diagram_twophase.png   - two-phase query algorithm flow (§5.4)
"""

from __future__ import annotations

import os

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


def _box(ax, x, y, w, h, text, face="#e8f0f8", edge="#1f4e79",
         fontsize=10, fontweight="normal") -> None:
    box = FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                         boxstyle="round,pad=0.02,rounding_size=0.05",
                         facecolor=face, edgecolor=edge, linewidth=1.6)
    ax.add_patch(box)
    ax.text(x, y, text, ha="center", va="center",
            fontsize=fontsize, fontweight=fontweight, color="#1a1a1a")


def _arrow(ax, x1, y1, x2, y2, color="#555", ls="-", lw=1.4) -> None:
    arr = FancyArrowPatch((x1, y1), (x2, y2),
                          arrowstyle="-|>", mutation_scale=14,
                          color=color, linestyle=ls, linewidth=lw)
    ax.add_patch(arr)


def render_system(out_path: str) -> None:
    fig, ax = plt.subplots(figsize=(10, 3.8))
    ax.set_xlim(0, 10); ax.set_ylim(0, 4); ax.axis("off")

    _box(ax, 0.9, 3.3, 1.6, 0.9, "GeoLife\nGPS logs",
         face="#f5e6d3", edge="#8a6b3c")
    _box(ax, 0.9, 1.5, 1.6, 0.9, "OSMnx\nroad graph",
         face="#f5e6d3", edge="#8a6b3c")
    _box(ax, 3.1, 2.4, 1.9, 1.0,
         "Preprocessing\n(map-matching,\nedge_id tagging)")
    _box(ax, 5.3, 2.4, 1.9, 1.0,
         "ST-RoadIndex\nbuilder\n(STR bulk-load)",
         face="#fde3de", edge="#c1272d", fontweight="bold")
    _box(ax, 7.5, 2.4, 1.9, 1.0,
         "Two-phase\nquery engine",
         face="#fde3de", edge="#c1272d", fontweight="bold")
    _box(ax, 9.4, 2.4, 1.0, 1.0, "GUI",
         face="#e8f0f8", edge="#1f4e79")

    _arrow(ax, 1.8, 3.3, 2.1, 2.7)
    _arrow(ax, 1.8, 1.5, 2.1, 2.1)
    _arrow(ax, 4.1, 2.4, 4.3, 2.4)
    _arrow(ax, 6.3, 2.4, 6.5, 2.4)
    _arrow(ax, 8.5, 2.4, 8.9, 2.4)
    _arrow(ax, 9.4, 1.9, 7.5, 1.9, color="#c1272d", ls="--", lw=1.3)
    ax.text(8.4, 1.65, "query (R, T)", ha="center", va="top",
            fontsize=8, color="#c1272d", style="italic")

    ax.set_title("System framework", fontsize=12)
    fig.tight_layout(); fig.savefig(out_path, dpi=160)
    plt.close(fig)


def render_gui(out_path: str) -> None:
    fig, ax = plt.subplots(figsize=(10, 3.6))
    ax.set_xlim(0, 10); ax.set_ylim(0, 4); ax.axis("off")

    _box(ax, 1.6, 2.0, 2.6, 2.6,
         "Query Panel\n\n• Time range\n• Spatial bbox\n• Submit",
         face="#e8f0f8", edge="#1f4e79", fontsize=9)
    _box(ax, 5.0, 2.0, 3.0, 2.6,
         "Map Panel\n\n• OSM road layer\n• Trajectory layer\n"
         "• Drag to draw R\n• Matches highlighted",
         face="#fff7e8", edge="#d67b26", fontsize=9)
    _box(ax, 8.4, 2.85, 2.6, 1.2,
         "Results Panel\n\n• Object ID list\n• Counts",
         face="#e8f5e8", edge="#3a8d3a", fontsize=9)
    _box(ax, 8.4, 1.15, 2.6, 1.2,
         "Performance Dashboard\n\n• Query time\n• Pruning stats",
         face="#f3e8f5", edge="#6d3a8d", fontsize=9)

    _arrow(ax, 2.9, 2.2, 3.5, 2.2)
    _arrow(ax, 6.5, 2.5, 7.1, 2.85, color="#3a8d3a")
    _arrow(ax, 6.5, 1.5, 7.1, 1.15, color="#6d3a8d")

    ax.set_title("GUI modules", fontsize=12)
    fig.tight_layout(); fig.savefig(out_path, dpi=160)
    plt.close(fig)


def render_node(out_path: str) -> None:
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    ax.set_xlim(0, 8.5); ax.set_ylim(0, 5); ax.axis("off")

    _box(ax, 4.25, 4.3, 4.0, 1.0,
         "Internal node n\n"
         "MBR(n),   [t_min(n), t_max(n)],   edge_ids(n) ⊆ E",
         face="#fde3de", edge="#c1272d", fontweight="bold", fontsize=10)
    _box(ax, 1.6, 2.9, 2.4, 0.9, "Child c1\nMBR, [t_min,t_max], edges", fontsize=8)
    _box(ax, 4.25, 2.9, 2.4, 0.9, "Child c2\nMBR, [t_min,t_max], edges", fontsize=8)
    _box(ax, 6.9, 2.9, 2.4, 0.9, "Child c3\nMBR, [t_min,t_max], edges", fontsize=8)
    _box(ax, 1.3, 1.3, 1.8, 0.85,
         "Leaf\nsegs: {s1, s2}",
         face="#e8f5e8", edge="#3a8d3a", fontsize=8)
    _box(ax, 3.2, 1.3, 1.8, 0.85,
         "Leaf\nsegs: {s3}",
         face="#e8f5e8", edge="#3a8d3a", fontsize=8)
    _box(ax, 5.1, 1.3, 1.8, 0.85,
         "Leaf\nsegs: {s4, s5}",
         face="#e8f5e8", edge="#3a8d3a", fontsize=8)
    _box(ax, 7.0, 1.3, 1.8, 0.85,
         "Leaf\nsegs: {s6}",
         face="#e8f5e8", edge="#3a8d3a", fontsize=8)

    _arrow(ax, 4.25, 3.8, 1.6, 3.35)
    _arrow(ax, 4.25, 3.8, 4.25, 3.35)
    _arrow(ax, 4.25, 3.8, 6.9, 3.35)
    _arrow(ax, 1.6, 2.45, 1.3, 1.75)
    _arrow(ax, 1.6, 2.45, 3.2, 1.75)
    _arrow(ax, 4.25, 2.45, 5.1, 1.75)
    _arrow(ax, 6.9, 2.45, 7.0, 1.75)

    ax.text(4.25, 0.5, "Each leaf segment carries "
                       "(seg_id, object_id, edge_id, MBR, [t_s,t_e], geometry)",
            ha="center", fontsize=9, style="italic", color="#444")
    ax.set_title("Augmented node layout (Section 5.2)", fontsize=12)
    fig.tight_layout(); fig.savefig(out_path, dpi=160)
    plt.close(fig)


def render_twophase(out_path: str) -> None:
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.set_xlim(0, 9); ax.set_ylim(0, 5); ax.axis("off")

    _box(ax, 1.1, 4.3, 1.8, 0.8, "Query (R, T)",
         face="#e8f0f8", edge="#1f4e79", fontweight="bold")
    _box(ax, 3.5, 4.3, 2.2, 0.8,
         "Compute E_Q\n(edges ∩ R via R-tree)", fontsize=9)
    _box(ax, 6.4, 4.3, 2.2, 0.8,
         "Phase 1: traverse\nST-RoadIndex", fontsize=9, fontweight="bold")

    _box(ax, 1.5, 2.5, 2.4, 0.9,
         "Temporal filter\n[t_min,t_max] ∩ T = ∅ ?",
         face="#fff7e8", edge="#d67b26", fontsize=9)
    _box(ax, 4.5, 2.5, 2.4, 0.9,
         "Spatial filter\nMBR(n) ∩ R = ∅ ?",
         face="#fff7e8", edge="#d67b26", fontsize=9)
    _box(ax, 7.5, 2.5, 2.4, 0.9,
         "Road-edge filter\nedges(n) ∩ E_Q = ∅ ?",
         face="#fff7e8", edge="#d67b26", fontsize=9)

    _box(ax, 4.5, 0.7, 3.6, 0.9,
         "Phase 2: verify segments → O_Q",
         face="#fde3de", edge="#c1272d", fontweight="bold")

    _arrow(ax, 2.0, 4.3, 2.4, 4.3)
    _arrow(ax, 4.6, 4.3, 5.3, 4.3)
    _arrow(ax, 6.4, 3.9, 1.5, 3.0)
    _arrow(ax, 2.7, 2.5, 3.3, 2.5)
    _arrow(ax, 5.7, 2.5, 6.3, 2.5)
    _arrow(ax, 4.5, 2.0, 4.5, 1.2)

    ax.text(0.2, 3.0, "prune subtree\nif any test\nis TRUE",
            ha="left", fontsize=8, color="#d67b26", style="italic")
    ax.set_title("Two-phase query algorithm (Section 5.4)", fontsize=12)
    fig.tight_layout(); fig.savefig(out_path, dpi=160)
    plt.close(fig)


def render_all(out_dir: str = "output") -> None:
    os.makedirs(out_dir, exist_ok=True)
    render_system(os.path.join(out_dir, "flowchart_system.png"))
    render_gui(os.path.join(out_dir, "flowchart_gui.png"))
    render_node(os.path.join(out_dir, "diagram_node.png"))
    render_twophase(os.path.join(out_dir, "diagram_twophase.png"))
    print("[flowcharts] wrote 4 diagrams")


if __name__ == "__main__":
    render_all()
