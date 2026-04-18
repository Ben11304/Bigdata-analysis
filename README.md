# ST-RoadIndex — Reference Implementation

Python implementation of the spatio-temporal index described in the project
report (CS 6/7 3016, Spring 2026). All experiments in Section 7 of the
report are reproducible from this directory.

## Layout

| File                       | Role |
|----------------------------|------|
| `data_gen.py`              | Road-network loader (OSMnx → Kent OH; fallback synthetic grid) + trajectory generator |
| `st_roadindex.py`          | ST-RoadIndex: STR bulk-loaded R-tree augmented with $[t_{min}, t_{max}]$ and `edge_ids` per node; two-phase query algorithm |
| `baselines.py`             | `LinearScan` and `StrTreeBaseline` (pure spatial R-tree via libspatialindex) |
| `metrics.py`               | Precision / recall / F1 against the Linear-Scan ground truth |
| `benchmark.py`             | Random-query generator and single-configuration benchmark |
| `param_sweep.py`           | **Full parameter sweep (objects / window / time / capacity) → CSV + 6 charts** |
| `render_static_maps.py`    | Publication-quality PNG maps (network, query result, pruning) |
| `render_flowcharts.py`     | System-architecture and GUI-module flowcharts |
| `gui_app.py`               | **Tkinter desktop GUI** (Section 6 in the report) |
| `viz.py`                   | Folium interactive HTML map |
| `run_demo.py`              | End-to-end demo entry point |
| `build_report.py`          | Regenerate the final project report docx from real numbers |

## Quick start

### 0. One-time setup

```bash
cd /Users/viethuy/Working_space/Bigdata
python3 -m venv .venv
source .venv/bin/activate
pip install numpy pandas shapely rtree networkx folium matplotlib osmnx python-docx
```

If the venv already exists, just activate it every new terminal session:

```bash
cd /Users/viethuy/Working_space/Bigdata
source .venv/bin/activate
```

### 1. Run individual components

All commands below assume the venv is active and the working directory is
`demo/`.

```bash
cd /Users/viethuy/Working_space/Bigdata/demo
```

| Goal | Command | Time | Main output |
|------|---------|------|-------------|
| Quick benchmark + Folium map | `python run_demo.py --objects 1000 --segments 80 --queries 30` | ~15 s | `output/demo_map.html`, `output/benchmark.png` |
| Interactive GUI (drag-to-draw query) | `python gui_app.py` | ~30 s load | Tkinter window |
| Full parameter sweep | `python param_sweep.py` | ~3–4 min | `output/sweep_results.csv` + 6 scalability PNGs |
| Publication-quality maps | `python render_static_maps.py` | ~15 s | `output/map_*.png` |
| Flowcharts | `python render_flowcharts.py` | ~5 s | `output/flowchart_*.png`, `output/diagram_*.png` |
| Rebuild the docx report | `python build_report.py` | ~5 s | `output/DuongVietHuy-CS6-73016-Project_Step_6_Final_Report.docx` |

### 2. Reproduce everything in one shot

```bash
cd /Users/viethuy/Working_space/Bigdata/demo
source ../.venv/bin/activate
python param_sweep.py \
  && python render_static_maps.py \
  && python render_flowcharts.py \
  && python build_report.py
```

### 3. Open the results

```bash
open output/demo_map.html                                                    # Folium map
open output/DuongVietHuy-CS6-73016-Project_Step_6_Final_Report.docx             # Final report
open ../slides/st_roadindex.pdf                                              # Slides
open ../submission                                                           # Full package
```

### 4. GUI demo workflow (good for the presentation recording)

1. Run `python gui_app.py`; wait for the bottom status line to show
   "Ready. 30,000 segments, 1635 edges (osmnx:Kent, Ohio, USA)."
2. On the map, press and drag to draw a rectangular query region — the
   coordinate entries on the left update automatically.
3. Adjust the time range (default `08:00` → `09:00`).
4. Pick a method (`LinearScan`, `STR-tree`, `ST-RoadIndex`) and click
   **Submit Query**.
5. Matching segments are drawn in red, the query box in blue; the stats
   panel shows query time, nodes visited, candidates, and match count.
6. Re-run the same query with a different method to compare latency live.

### Troubleshooting

* **`ModuleNotFoundError: osmnx`** — venv not activated; run
  `source ../.venv/bin/activate`.
* **OSMnx download times out** — use the offline fallback:
  `python run_demo.py --no-osmnx` (synthetic 20×20 grid instead of Kent, OH).
* **Tkinter window doesn't open on macOS** — make sure you have the
  Tk-enabled Python (ships with python.org builds and Homebrew's
  `python-tk` formula). The venv inherits whichever `python3` you used
  to create it.
* **Want a different city** — pass `--place "Cleveland, Ohio, USA"` to
  `run_demo.py`, or edit the `get_network()` call in `gui_app.py`.

## Artefacts produced in `output/`

* `sweep_results.csv` — raw numbers for every (axis, value, method) row
* `benchmark.png` — single-run summary chart (latency + pruning)
* `scalability_objects.png`, `scalability_window.png`, `scalability_time.png`, `scalability_capacity.png` — four scalability plots
* `memory_vs_segments.png` — index memory footprint
* `pruning_breakdown.png` — pruning power vs. dataset size
* `map_full_network.png` — Kent, OH road network
* `map_query_result.png` — sample query with matches
* `map_pruning.png` — visualisation of Lemma 2
* `flowchart_system.png`, `flowchart_gui.png` — system + GUI flowcharts
* `diagram_node.png`, `diagram_twophase.png` — node layout + query flow
* `demo_map.html` — interactive Folium map
* `DuongVietHuy-CS6-73016-Project_Step_6_Final_Report.docx` — final report

## Headline numbers (Kent, OH, 30 k segments, defaults)

| Method                       | Build | Avg query | Pruning | Recall |
|------------------------------|-------|-----------|---------|--------|
| Linear Scan                  | —     | 5.49 ms   | 0 %     | 1.000  |
| STR-tree (spatial only)      | 0.12 s| 0.37 ms   | 96.3 %  | 1.000  |
| **ST-RoadIndex (proposed)**  | 0.37 s| **0.42 ms**| 46.5 % | **1.000** |

At 120 000 segments the gap widens:
Linear 24.3 ms → STR-tree 1.76 ms → **ST-RoadIndex 1.00 ms** (24× over scan, 1.76× over STR-tree).

## Correspondence to the report

* §5.2 node structure — `STRNode` in `st_roadindex.py` (mbr / t_range / edge_ids).
* §5.3 STR bulk-load — `STRoadIndex._build_leaves` and `_pack_level`.
* §5.4 two-phase query — `STRoadIndex._traverse` (Phase 1) + the refinement loop (Phase 2).
* §6 GUI modules — `gui_app.py`.
* §7 experimental setup — `param_sweep.py` (axes & values match Table in §7.1).
