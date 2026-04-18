"""Desktop GUI for ST-RoadIndex (report Section 6).

Tkinter left panel: query inputs + Submit button + results list.
Right panel: matplotlib-rendered map (network + trajectories + query box +
matches). Dragging on the map defines the query region R.

Launch:
    python gui_app.py
"""

from __future__ import annotations

import os
import time
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import ttk, messagebox
from typing import List, Optional

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import Rectangle

from baselines import LinearScan, StrTreeBaseline
from data_gen import RoadNetwork, TrajectorySegment, generate_trajectories, get_network
from st_roadindex import STRoadIndex


class STRoadIndexGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("ST-RoadIndex — Interactive Query Demo")
        root.geometry("1280x760")

        self.net: Optional[RoadNetwork] = None
        self.segments: List[TrajectorySegment] = []
        self.index: Optional[STRoadIndex] = None
        self.linear: Optional[LinearScan] = None
        self.rtree: Optional[StrTreeBaseline] = None
        self._drag_start = None
        self._drag_rect = None
        self._result_rect = None
        self._query_region = None
        self._matches: List[TrajectorySegment] = []

        self._build_widgets()
        self.after_idle(self._bootstrap_data)

    def after_idle(self, fn):
        self.root.after(50, fn)

    # ------------------------------------------------------------------ UI
    def _build_widgets(self) -> None:
        style = ttk.Style()
        style.configure("TLabel", font=("Helvetica", 10))
        style.configure("TButton", font=("Helvetica", 10))
        style.configure("Heading.TLabel", font=("Helvetica", 12, "bold"),
                        foreground="#1f4e79")

        left = ttk.Frame(self.root, padding=10)
        left.pack(side=tk.LEFT, fill=tk.Y)
        right = ttk.Frame(self.root, padding=4)
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # ---- Left panel: query controls --------------------------------
        ttk.Label(left, text="Query Panel",
                  style="Heading.TLabel").pack(anchor="w")

        ttk.Label(left, text="Time range (HH:MM, same day)").pack(
            anchor="w", pady=(12, 2))
        frm_time = ttk.Frame(left); frm_time.pack(anchor="w")
        self.var_t_start = tk.StringVar(value="08:00")
        self.var_t_end = tk.StringVar(value="09:00")
        ttk.Entry(frm_time, textvariable=self.var_t_start,
                  width=8).pack(side=tk.LEFT)
        ttk.Label(frm_time, text=" → ").pack(side=tk.LEFT)
        ttk.Entry(frm_time, textvariable=self.var_t_end,
                  width=8).pack(side=tk.LEFT)

        ttk.Label(left, text="Spatial region (drag on map, or enter)").pack(
            anchor="w", pady=(12, 2))
        self.var_xmin = tk.StringVar(); self.var_ymin = tk.StringVar()
        self.var_xmax = tk.StringVar(); self.var_ymax = tk.StringVar()
        self._entry_row(left, "x_min", self.var_xmin)
        self._entry_row(left, "y_min", self.var_ymin)
        self._entry_row(left, "x_max", self.var_xmax)
        self._entry_row(left, "y_max", self.var_ymax)

        ttk.Label(left, text="Method").pack(anchor="w", pady=(12, 2))
        self.var_method = tk.StringVar(value="ST-RoadIndex")
        ttk.Combobox(left, textvariable=self.var_method,
                     values=["LinearScan", "STR-tree", "ST-RoadIndex"],
                     state="readonly").pack(anchor="w", fill=tk.X)

        ttk.Button(left, text="Submit Query",
                   command=self._on_submit).pack(anchor="w", pady=(16, 6),
                                                 fill=tk.X)
        ttk.Button(left, text="Clear",
                   command=self._on_clear).pack(anchor="w", fill=tk.X)

        ttk.Separator(left, orient="horizontal").pack(fill=tk.X, pady=12)
        ttk.Label(left, text="Stats",
                  style="Heading.TLabel").pack(anchor="w")
        self.lbl_stats = ttk.Label(left, text="(no query yet)",
                                   wraplength=240, justify="left")
        self.lbl_stats.pack(anchor="w", pady=(4, 6))

        ttk.Separator(left, orient="horizontal").pack(fill=tk.X, pady=12)
        ttk.Label(left, text="Matching object IDs",
                  style="Heading.TLabel").pack(anchor="w")
        self.listbox = tk.Listbox(left, width=34, height=18,
                                  font=("Menlo", 10))
        self.listbox.pack(anchor="w", pady=(4, 6))

        self.lbl_status = ttk.Label(left, text="Loading…",
                                    foreground="#666")
        self.lbl_status.pack(anchor="w", pady=(8, 0))

        # ---- Right panel: matplotlib map -------------------------------
        self.fig, self.ax = plt.subplots(figsize=(8, 7))
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self.fig.canvas.mpl_connect("button_press_event", self._on_press)
        self.fig.canvas.mpl_connect("button_release_event", self._on_release)
        self.fig.canvas.mpl_connect("motion_notify_event", self._on_motion)

    def _entry_row(self, parent, label, var) -> None:
        frm = ttk.Frame(parent); frm.pack(anchor="w")
        ttk.Label(frm, text=f"{label:>6}").pack(side=tk.LEFT)
        ttk.Entry(frm, textvariable=var, width=14).pack(side=tk.LEFT)

    # --------------------------------------------------- bootstrap data
    def _bootstrap_data(self) -> None:
        self.lbl_status.config(text="Loading road network (OSMnx)…")
        self.root.update_idletasks()
        net, src = get_network(prefer_osmnx=True)
        self.net = net
        self.lbl_status.config(text=f"Generating trajectories…")
        self.root.update_idletasks()
        self.segments = generate_trajectories(net, n_objects=500,
                                              segments_per_object=60)
        self.lbl_status.config(text="Building indexes…")
        self.root.update_idletasks()
        self.linear = LinearScan(); self.linear.build(self.segments)
        self.rtree = StrTreeBaseline(); self.rtree.build(self.segments)
        self.index = STRoadIndex(node_capacity=50, use_road_pruning=True)
        self.index.build(self.segments, net)
        self._draw_base()
        self.lbl_status.config(
            text=f"Ready. {len(self.segments):,} segments, "
                 f"{len(net.edges)} edges ({src}).")

    def _draw_base(self) -> None:
        assert self.net is not None
        self.ax.clear()
        for e in self.net.edges:
            xs, ys = zip(*list(e.geometry.coords))
            self.ax.plot(xs, ys, color="#b5b5b5", linewidth=0.6, zorder=1)
        self.ax.set_aspect("equal")
        minx, miny, maxx, maxy = self.net.bbox
        pad = 0.02
        self.ax.set_xlim(minx - (maxx - minx) * pad,
                         maxx + (maxx - minx) * pad)
        self.ax.set_ylim(miny - (maxy - miny) * pad,
                         maxy + (maxy - miny) * pad)
        self.ax.set_xlabel("Longitude")
        self.ax.set_ylabel("Latitude")
        self.ax.set_title("Kent, Ohio — ST-RoadIndex demo "
                          "(drag to define query region)")
        self.ax.grid(True, linestyle=":", alpha=0.4)
        self.canvas.draw_idle()

    # ----------------------------------------------------- drag-to-draw
    def _on_press(self, event) -> None:
        if event.inaxes is not self.ax:
            return
        self._drag_start = (event.xdata, event.ydata)
        if self._drag_rect is not None:
            self._drag_rect.remove()
            self._drag_rect = None

    def _on_motion(self, event) -> None:
        if self._drag_start is None or event.inaxes is not self.ax:
            return
        x0, y0 = self._drag_start
        x1, y1 = event.xdata, event.ydata
        if self._drag_rect is not None:
            self._drag_rect.remove()
        self._drag_rect = Rectangle(
            (min(x0, x1), min(y0, y1)), abs(x1 - x0), abs(y1 - y0),
            fill=False, edgecolor="#1f4e79", linewidth=1.8,
            linestyle="--", zorder=6)
        self.ax.add_patch(self._drag_rect)
        self.canvas.draw_idle()

    def _on_release(self, event) -> None:
        if self._drag_start is None or event.inaxes is not self.ax:
            self._drag_start = None
            return
        x0, y0 = self._drag_start
        x1, y1 = event.xdata, event.ydata
        self._drag_start = None
        xmin, xmax = sorted([x0, x1])
        ymin, ymax = sorted([y0, y1])
        self.var_xmin.set(f"{xmin:.6f}")
        self.var_xmax.set(f"{xmax:.6f}")
        self.var_ymin.set(f"{ymin:.6f}")
        self.var_ymax.set(f"{ymax:.6f}")

    # -------------------------------------------------------- submit
    def _parse_time(self, s: str) -> float:
        hh, mm = s.strip().split(":")
        today = datetime(2026, 4, 18)
        return today.replace(hour=int(hh), minute=int(mm)).timestamp()

    def _on_submit(self) -> None:
        try:
            region = (float(self.var_xmin.get()),
                      float(self.var_ymin.get()),
                      float(self.var_xmax.get()),
                      float(self.var_ymax.get()))
            t_start = self._parse_time(self.var_t_start.get())
            t_end = self._parse_time(self.var_t_end.get())
        except Exception as e:
            messagebox.showerror("Invalid input", str(e))
            return

        method_name = self.var_method.get()
        method = {
            "LinearScan": self.linear,
            "STR-tree": self.rtree,
            "ST-RoadIndex": self.index,
        }[method_name]
        assert method is not None

        t0 = time.perf_counter()
        matches, stats = method.query(region, (t_start, t_end))
        dt_ms = (time.perf_counter() - t0) * 1000
        self._matches = matches
        self._query_region = region

        object_ids = sorted({s.object_id for s in matches})
        self.listbox.delete(0, tk.END)
        for oid in object_ids:
            n_segs = sum(1 for s in matches if s.object_id == oid)
            self.listbox.insert(tk.END,
                                f"obj {oid:>5}  ({n_segs} segments)")

        self.lbl_stats.config(text=(
            f"Method: {method_name}\n"
            f"Query time: {dt_ms:.2f} ms\n"
            f"Nodes visited: {stats.nodes_visited}\n"
            f"Candidates: {stats.candidates_before_refine}\n"
            f"Matches: {len(matches)} segments / "
            f"{len(object_ids)} objects"
        ))

        self._redraw_with_results()

    def _redraw_with_results(self) -> None:
        self._draw_base()
        # trajectories (faint)
        for s in self.segments[:2000]:
            xs = [s.start_point[0], s.end_point[0]]
            ys = [s.start_point[1], s.end_point[1]]
            self.ax.plot(xs, ys, color="#8e9ba6", linewidth=0.3,
                         alpha=0.25, zorder=2)
        # matches
        for s in self._matches:
            xs = [s.start_point[0], s.end_point[0]]
            ys = [s.start_point[1], s.end_point[1]]
            self.ax.plot(xs, ys, color="#c1272d", linewidth=1.6,
                         alpha=0.95, zorder=4)
        # query rectangle
        if self._query_region is not None:
            xmin, ymin, xmax, ymax = self._query_region
            rect = Rectangle((xmin, ymin), xmax - xmin, ymax - ymin,
                             fill=True, facecolor="#1f4e79", alpha=0.12,
                             edgecolor="#1f4e79", linewidth=2.0, zorder=3)
            self.ax.add_patch(rect)
        self.canvas.draw_idle()

    def _on_clear(self) -> None:
        self.listbox.delete(0, tk.END)
        self._matches = []
        self._query_region = None
        self.lbl_stats.config(text="(no query yet)")
        self._draw_base()


def main() -> None:
    root = tk.Tk()
    STRoadIndexGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
