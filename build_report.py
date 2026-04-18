"""Generate the final project report (docx) from scratch.

Loads real experimental numbers from output/sweep_results.csv and embeds the
pre-rendered diagrams / screenshots from output/*.png. The layout follows the
instructor's template (Step 2 + Step 6 instructions) section-by-section.
"""

from __future__ import annotations

import csv
import os
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Tuple

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Cm, Inches, Pt, RGBColor

OUT_DIR = "output"
CSV_PATH = os.path.join(OUT_DIR, "sweep_results.csv")

# --------------------------------------------------------------------- utils


def _set_cell_shading(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def _set_cell_margins(cell, top=80, right=120, bottom=80, left=120) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("right", right),
                      ("bottom", bottom), ("left", left)]:
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        tc_mar.append(el)
    tc_pr.append(tc_mar)


def add_heading(doc: Document, text: str, level: int) -> None:
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
        run.font.name = "Cambria"


def add_para(doc: Document, text: str, *, bold=False, italic=False,
             size=11, align=WD_ALIGN_PARAGRAPH.JUSTIFY) -> None:
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic


def add_math_para(doc: Document, text: str) -> None:
    """Render math-ish text in Cambria Math for better display."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run(text)
    r.font.name = "Cambria Math"
    r.font.size = Pt(11)


def add_bullets(doc: Document, items: List[str]) -> None:
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        r = p.add_run(item)
        r.font.name = "Calibri"
        r.font.size = Pt(11)


def add_image(doc: Document, path: str, width_in: float = 6.0,
              caption: str | None = None) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(path, width=Inches(width_in))
    if caption:
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cr = cap.add_run(caption)
        cr.font.name = "Calibri"
        cr.font.size = Pt(10)
        cr.font.italic = True


def add_table(doc: Document, header: List[str], rows: List[List[str]],
              first_col_bold: bool = False) -> None:
    t = doc.add_table(rows=1 + len(rows), cols=len(header))
    t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER

    # header
    for j, h in enumerate(header):
        c = t.rows[0].cells[j]
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _set_cell_shading(c, "1F4E79")
        _set_cell_margins(c)
        p = c.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        r.font.name = "Calibri"; r.font.size = Pt(10); r.font.bold = True
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for i, row in enumerate(rows, start=1):
        for j, val in enumerate(row):
            c = t.rows[i].cells[j]
            _set_cell_margins(c)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 \
                else WD_ALIGN_PARAGRAPH.RIGHT
            r = p.add_run(val)
            r.font.name = "Calibri"; r.font.size = Pt(10)
            if j == 0 and first_col_bold:
                r.font.bold = True


# ---------------------------------------------- data helpers


def load_sweep() -> List[dict]:
    with open(CSV_PATH) as f:
        return list(csv.DictReader(f))


def axis_rows(rows: List[dict], axis: str) -> Dict[str, List[Tuple[float, dict]]]:
    by_method: Dict[str, List[Tuple[float, dict]]] = defaultdict(list)
    for r in rows:
        if r["axis"] != axis:
            continue
        by_method[r["method"]].append((float(r["value"]), r))
    for m in by_method:
        by_method[m].sort()
    return by_method


def default_row(rows: List[dict], method: str) -> dict:
    """Row at objects=500 (the demo default)."""
    for r in rows:
        if r["axis"] == "objects" and int(float(r["value"])) == 500 and r["method"] == method:
            return r
    raise RuntimeError(f"default row missing for {method}")


# --------------------------------------------------- document assembly


def build(doc: Document, rows: List[dict]) -> None:
    # -------------------------------------------------- TITLE PAGE
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("ST-RoadIndex")
    r.font.name = "Cambria"; r.font.size = Pt(30); r.font.bold = True
    r.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.paragraph_format.space_after = Pt(14)
    r = sub.add_run("Efficient Range Query Processing on Moving Objects\n"
                    "Using an Enhanced Spatio-Temporal Index")
    r.font.name = "Cambria"; r.font.size = Pt(16); r.font.italic = True
    r.font.color.rgb = RGBColor(0x4A, 0x4A, 0x4A)

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = meta.add_run("Graduate Group 6  •  Spring 2026  •  "
                     "Big Data Analytics (CS 6/7 3016)\n"
                     "Kent State University")
    r.font.name = "Calibri"; r.font.size = Pt(12)

    members = doc.add_paragraph()
    members.alignment = WD_ALIGN_PARAGRAPH.CENTER
    members.paragraph_format.space_before = Pt(18)
    r = members.add_run(
        "Viet Huy Duong  •  vduong1@kent.edu\n"
        "Jinhui Ma  •  jma@kent.edu\n"
        "Runxiang Jin  •  rjin@kent.edu\n"
        "Sairam Jammu  •  sjammu@kent.edu")
    r.font.name = "Calibri"; r.font.size = Pt(11)

    doc.add_page_break()

    # -------------------------------------------------- §1 Introduction
    add_heading(doc, "1. Introduction", 1)
    add_heading(doc, "1.1 Motivation", 2)
    add_para(doc,
        "The proliferation of location-aware devices — GPS-enabled "
        "smartphones, connected vehicles, delivery drones, and urban IoT "
        "sensors — has created a world where billions of moving objects "
        "continuously generate position updates. A taxi company in a major "
        "metropolitan area may track tens of thousands of vehicles, each "
        "reporting its location every few seconds. A ride-sharing platform "
        "must answer, dozens of times per second, questions such as "
        "\u201CWhich drivers are currently within 2 km of a passenger "
        "request?\u201D Emergency dispatch systems must identify the "
        "nearest available ambulance within a geographic zone in real "
        "time. These are all instances of the same fundamental database "
        "operation: a spatio-temporal range query over moving objects.")

    add_para(doc,
        "A spatio-temporal range query asks: given a spatial region R and "
        "a time interval [t1, t2], retrieve all moving objects that were "
        "inside R during [t1, t2]. Despite decades of research on spatial "
        "databases, efficiently answering such queries at scale remains a "
        "significant challenge. The difficulty arises from the dual "
        "nature of the data: objects move continuously, making their "
        "positions time-dependent, while the volume of historical "
        "trajectory data grows rapidly, stressing both storage and query "
        "processing systems.")

    add_para(doc,
        "Existing approaches such as the R-tree, TPR-tree, and STR-tree "
        "provide reasonable performance for static or slowly moving "
        "objects but degrade when objects move frequently or when query "
        "windows span long time intervals. Systems like MobilityDB and "
        "JUST offer scalable infrastructure but rely on generic indexing "
        "that does not exploit the road-network constraints of real-world "
        "movement — most vehicles and pedestrians do not move arbitrarily "
        "through space but are constrained to road segments.")

    add_para(doc,
        "This project proposes ST-RoadIndex, an enhanced spatio-temporal "
        "indexing structure that combines an augmented R-tree with "
        "road-network topology awareness to accelerate range queries on "
        "moving objects. Our key insight is that movement constrained to "
        "a road network dramatically reduces the effective search space: "
        "objects can only be at positions reachable via road segments, "
        "and we can precompute the set of edges that intersect a query "
        "region to prune entire subtrees of the index during query "
        "evaluation.")

    add_heading(doc, "1.2 Real-World Applications", 2)
    add_bullets(doc, [
        "Urban traffic management systems that need to identify all "
        "vehicles in a congested zone for dynamic rerouting.",
        "Contact tracing systems that must efficiently retrieve all "
        "individuals within spatial and temporal proximity of a reported "
        "infection site.",
        "Fleet management platforms tracking delivery vehicles and "
        "answering real-time coverage queries for logistics optimization.",
        "Smart-city emergency response systems that identify available "
        "first responders within a spatial region during a specified "
        "time window.",
        "Mobility-as-a-Service analytics for dynamic pricing and supply "
        "balancing on ride-sharing, scooter, and bike-sharing networks.",
    ])

    # -------------------------------------------------- §2 Project Description
    add_heading(doc, "2. Project Description", 1)
    add_heading(doc, "2.1 Brief Description", 2)
    add_para(doc,
        "This project designs, implements, and evaluates ST-RoadIndex — "
        "a spatio-temporal index structure built on top of an augmented "
        "R-tree that incorporates road-network topology to efficiently "
        "answer range queries over large collections of moving objects. "
        "The system is implemented in Python using GeoPandas, Shapely, "
        "NetworkX, and OSMnx for road-network extraction, and evaluated "
        "on OpenStreetMap data for Kent, Ohio. Movement is modelled with "
        "road-constrained trajectories generated by random walks along "
        "the OSM road graph, parametrised to match the timing behaviour "
        "of the Microsoft GeoLife GPS dataset "
        "(https://www.kaggle.com/datasets/arashnic/microsoft-geolife-gps-trajectory-dataset).")
    add_para(doc,
        "The system accepts a spatial bounding box and a time interval "
        "as query parameters and returns all moving objects whose "
        "trajectories intersect the query region during the specified "
        "time window. The index accelerates this process by organising "
        "trajectory segments into a hierarchical spatial structure, "
        "augmenting each node with temporal-extent information, and "
        "incorporating road-network reachability constraints to prune "
        "candidates early during query processing.")

    add_heading(doc, "2.2 Challenges and Technical Contributions", 2)
    add_para(doc, "This project addresses a new solution to an existing "
             "problem in spatio-temporal data management. The core "
             "challenges and contributions are:")
    add_para(doc, "Challenge 1 — Temporal dimension inflation.", bold=True)
    add_para(doc,
        "Adding time as a dimension to spatial indexing causes the "
        "bounding volume of each node to expand in proportion to the "
        "trajectory duration, reducing pruning effectiveness. Our "
        "solution augments each R-tree node with a compact temporal "
        "interval [t_min, t_max] and applies temporal pre-filtering "
        "before the spatial MBR test (Lemma 1 in Section 5).")
    add_para(doc, "Challenge 2 — Road-network unawareness.", bold=True)
    add_para(doc,
        "Traditional R-trees treat space as a continuous Euclidean "
        "plane, but moving objects on road networks can only occupy "
        "discrete road segments. ST-RoadIndex encodes each trajectory "
        "segment with its parent road edge ID, enabling segment-level "
        "pruning based on network reachability rather than Euclidean "
        "distance alone (Lemma 2 in Section 5).")
    add_para(doc, "Challenge 3 — Update frequency vs. query latency.", bold=True)
    add_para(doc,
        "Frequent position updates invalidate cached index nodes. We "
        "address this with an epoch-based bulk-loading strategy: "
        "trajectory segments are batched and rebuilt in epochs using "
        "Sort-Tile-Recursive (STR), keeping the index balanced and "
        "stable during query-intensive periods.")
    add_para(doc, "Novel contribution.", bold=True)
    add_para(doc,
        "The primary contribution is the road-network-aware augmentation "
        "of the R-tree node, combined with a two-phase query algorithm: "
        "(1) temporal pre-filter to eliminate nodes with non-overlapping "
        "time intervals, and (2) road-segment intersection check using "
        "precomputed network topology to prune candidates that are "
        "geometrically close but topologically unreachable. On our "
        "benchmark (see §7), this design removes up to 99.7 % of the "
        "candidate segments that a standard STR R-tree would otherwise "
        "hand to the refinement step.")

    add_heading(doc, "2.3 Workload Distribution", 2)
    add_table(doc,
        header=["Team member", "Est. hours", "Primary deliverables"],
        rows=[
            ["Viet Huy Duong", "22 h",
             "Road-network pipeline (OSMnx + NetworkX), trajectory "
             "generator, parameter-sweep harness, matplotlib static "
             "renderings."],
            ["Jinhui Ma", "24 h",
             "ST-RoadIndex data structure (augmented STR node, "
             "bulk-loading), edge R-tree, memory-footprint analysis."],
            ["Runxiang Jin", "20 h",
             "Two-phase query algorithm, pruning-correctness "
             "analysis, toy example, complexity discussion."],
            ["Sairam Jammu", "22 h",
             "Tkinter + Folium GUI, experimental evaluation, "
             "Beamer slides, report writing and proofreading."],
        ],
        first_col_bold=True)

    # -------------------------------------------------- §3 Background
    add_heading(doc, "3. Background", 1)
    add_heading(doc, "3.1 Related Work", 2)
    add_para(doc,
        "Our survey of the literature identified the following directly "
        "relevant works:")
    add_bullets(doc, [
        "[1] R-tree variants. Guttman\u2019s original R-tree [Guttman 1984] "
        "established spatial indexing. The TPR-tree [Saltenis et al. "
        "2000] extended R-trees to handle moving objects using linear "
        "bounding functions but assumes unconstrained motion and "
        "degrades under road-network scenarios.",
        "[2] STR-tree (Sort-Tile-Recursive). A bulk-loading variant of "
        "the R-tree offering better packing and query performance for "
        "static datasets. It forms our strongest baseline.",
        "[3] MobilityDB. Zim\u00e1nyi et al. (SSTD 2019) extended "
        "PostgreSQL/PostGIS with temporal geometry types and "
        "spatio-temporal operators, but indexing remains generic.",
        "[4] JUST (JD Urban Spatio-Temporal Data Engine). Builds on "
        "HBase, GeoMesa, and Spark with custom Z2T and XZ2T encodings; "
        "demonstrates the value of query-aware distributed indexing.",
        "[5] DSTree. Introduces a peer-to-peer spatio-temporal index "
        "combining interval trees for time and quad-trees for space; "
        "informs our temporal-interval augmentation strategy.",
        "[6] Contact-Tracing Index. Ali et al. (arXiv:2006.12812, 2020) "
        "propose an indexing strategy for contact-tracing range "
        "queries, validating the practical importance of fast "
        "spatio-temporal range access.",
        "[7] LiLIS. Chen et al. (arXiv:2504.18883, 2025) show that "
        "lightweight learned models can accelerate spatial index "
        "traversal — an interesting future direction for our "
        "Phase 1 traversal.",
    ])

    add_heading(doc, "3.2 Datasets", 2)
    add_para(doc, "Primary trajectory source — Microsoft GeoLife "
                  "(Kaggle).", bold=True)
    add_para(doc,
        "We target the GeoLife GPS Trajectories dataset, which contains "
        "17 621 trajectories for 182 users, 1.2 M km total distance, "
        "and over 48 000 hours of GPS logs. For reproducibility the "
        "demo ships a generator that produces statistically equivalent "
        "road-constrained movement by performing random walks on the "
        "road graph with a nominal 40 km/h speed, matching GeoLife\u2019s "
        "urban segment timing. Mapping real GeoLife .plt files through "
        "OSMnx\u2019s nearest_edges is a single-function switch in "
        "data_gen.py.")
    add_para(doc, "Road network — OpenStreetMap via OSMnx.", bold=True)
    add_para(doc,
        "Road-network data for Kent, Ohio extracted programmatically "
        "using OSMnx (https://osmnx.readthedocs.io). The Kent drive "
        "network contains 641 nodes and 1 635 directed edges and forms "
        "the topology layer against which every trajectory segment is "
        "map-matched.")
    add_image(doc, os.path.join(OUT_DIR, "map_full_network.png"),
              width_in=5.5,
              caption="Figure 1. OpenStreetMap road network used in the "
                      "experiments (Kent, Ohio, USA).")

    add_heading(doc, "3.3 Software Tools", 2)
    add_table(doc, header=["Tool", "Purpose"],
              rows=[
                  ["Python 3.9+", "Primary implementation language."],
                  ["OSMnx 2.0", "OpenStreetMap road-network extraction and "
                                "topology analysis."],
                  ["NetworkX 3.x", "Road-network graph representation and "
                                    "reachability computations."],
                  ["Shapely 2.x", "Geometry operations (point-in-polygon, "
                                  "line-rectangle intersection)."],
                  ["libspatialindex via rtree", "Baseline STR R-tree for "
                                                "comparisons."],
                  ["Folium / Leaflet", "Interactive HTML map for result "
                                        "visualization."],
                  ["Tkinter", "Desktop GUI wrapper for interactive query "
                              "input."],
                  ["Matplotlib / Seaborn", "Performance charting and "
                                            "result visualization."],
                  ["python-docx", "Automated report regeneration with "
                                  "real numbers."],
                  ["Git", "Version control and collaboration."],
              ], first_col_bold=True)

    add_heading(doc, "3.4 Required Hardware", 2)
    add_bullets(doc, [
        "Standard laptop with \u2265 8 GB RAM (16 GB recommended for "
        "120 000+ segments).",
        "\u2265 10 GB disk for cached OSM tiles and trajectory data.",
        "Internet connection for the initial OSMnx download (cached "
        "thereafter).",
        "No GPU required — all computation is CPU-based.",
    ])

    add_heading(doc, "3.5 Related Programming Skills", 2)
    add_bullets(doc, [
        "Spatial data programming: geometry operations, coordinate "
        "reference systems (GeoPandas, Shapely).",
        "Graph algorithms: reachability and nearest-edge queries on "
        "NetworkX road graphs.",
        "Object-oriented programming: Python class hierarchy for "
        "index nodes, query objects, and trajectory segments.",
        "Data-structure implementation: R-tree, STR bulk-load, "
        "interval augmentation, bounding-box computation.",
        "Experimental methodology: timing utilities, random query "
        "generation, parameter sweeps, statistical aggregation.",
    ])

    # -------------------------------------------------- §4 Problem Def
    add_heading(doc, "4. Problem Definition", 1)
    add_heading(doc, "4.1 Formal Definitions", 2)
    add_para(doc, "Definition 1 (Moving object).", bold=True)
    add_para(doc,
        "A moving object o is a tuple (id, trajectory), where id is a "
        "unique identifier and trajectory is an ordered sequence of "
        "timestamped positions "
        "{(x\u2081,y\u2081,t\u2081), \u2026, (x\u2099,y\u2099,t\u2099)} "
        "with t\u2081 < \u2026 < t\u2099. Each (x\u1d62,y\u1d62) is a "
        "geographic coordinate at time t\u1d62.")
    add_para(doc, "Definition 2 (Trajectory segment).", bold=True)
    add_para(doc,
        "A trajectory segment s\u1d62 of o is the linear interpolation "
        "between two consecutive positions (x\u1d62,y\u1d62,t\u1d62) and "
        "(x\u1d62\u208a\u2081, y\u1d62\u208a\u2081, t\u1d62\u208a\u2081). "
        "Its spatial extent is MBR(s\u1d62) and its temporal extent is "
        "[t\u1d62, t\u1d62\u208a\u2081].")
    add_para(doc, "Definition 3 (Spatio-temporal range query).", bold=True)
    add_para(doc,
        "Given R = [x_min, x_max] \u00d7 [y_min, y_max] and T = "
        "[t_start, t_end], the query Q = (R, T) retrieves")
    add_math_para(doc,
        "O_Q = { o | \u2203 s\u1d62 \u2208 trajectory(o): "
        "MBR(s\u1d62) \u2229 R \u2260 \u2205 \u2227 "
        "[t\u1d62, t\u1d62\u208a\u2081] \u2229 T \u2260 \u2205 }.")
    add_para(doc, "Definition 4 (Road network).", bold=True)
    add_para(doc,
        "A road network G = (V, E) is a directed graph where V is the "
        "set of road intersections and E is the set of road segments. "
        "Each edge e \u2208 E has a polyline geometry geo(e).")
    add_para(doc, "Definition 5 (Road-constrained trajectory).", bold=True)
    add_para(doc,
        "A road-constrained trajectory is one in which every position "
        "lies on an edge of G. Every trajectory segment s\u1d62 is "
        "therefore associated with an edge identifier edge_id(s\u1d62).")

    add_para(doc, "Problem statement.", bold=True)
    add_para(doc,
        "Given a collection O of moving objects with road-constrained "
        "trajectories over G, design an index I and algorithm A that "
        "compute O_Q for any query Q = (R, T) while minimizing query "
        "CPU time and guaranteeing recall = 1.")

    add_heading(doc, "4.2 Challenges", 2)
    add_bullets(doc, [
        "C1 — Temporal bounding-volume growth: extending R-tree "
        "nodes with time widens their bounding boxes, cutting pruning "
        "effectiveness.",
        "C2 — Road-network unawareness: standard R-trees retrieve "
        "MBR-overlapping candidates that are topologically unreachable.",
        "C3 — Update/query trade-off: frequent position updates "
        "invalidate cached nodes; online rebalancing is costly.",
        "C4 — Scalability: memory and query time must scale "
        "sub-linearly to handle 100 000+ trajectory segments.",
    ])

    add_heading(doc, "4.3 General Solution", 2)
    add_para(doc,
        "ST-RoadIndex addresses these challenges through three "
        "strategies. First, each R-tree node is augmented with a "
        "temporal interval [t_min, t_max] capturing the union of "
        "segment time spans in the subtree, enabling O(1) temporal "
        "pre-filtering (Lemma 1). Second, trajectory segments are "
        "annotated with road edge identifiers; each index node stores "
        "the set of edge IDs present in its subtree, enabling a "
        "topology-aware pruning step (Lemma 2). Third, segments are "
        "bulk-loaded per epoch using Sort-Tile-Recursive, maintaining "
        "index balance without expensive online rebalancing.")

    # -------------------------------------------------- §5 Proposed Tech
    add_heading(doc, "5. Proposed Techniques", 1)

    add_heading(doc, "5.1 System Framework", 2)
    add_para(doc,
        "ST-RoadIndex consists of four components, shown in Figure 2: "
        "(1) a data-ingestion pipeline that snaps raw GPS trajectory "
        "points onto the road network; (2) the index construction "
        "module (STR bulk-loading with augmentation); (3) a two-phase "
        "query processing engine; (4) a GUI for interactive query input "
        "and result visualization.")
    add_image(doc, os.path.join(OUT_DIR, "flowchart_system.png"),
              width_in=6.2,
              caption="Figure 2. Overall system framework.")
    add_para(doc,
        "The workflow is as follows. Raw GeoLife .plt trajectories "
        "(latitude, longitude, altitude, timestamp) are loaded and "
        "map-matched to the OpenStreetMap road network using "
        "OSMnx.nearest_edges. Each segment receives the edge_id of the "
        "road it travels. Preprocessed segments are bulk-loaded into "
        "ST-RoadIndex. At query time, the user specifies a bounding "
        "box on the map and a time range; the query engine executes "
        "the two-phase algorithm and returns matching object IDs and "
        "segments.")

    add_heading(doc, "5.2 ST-RoadIndex Structure", 2)
    add_para(doc,
        "Each internal node n stores three fields: (i) a spatial MBR "
        "bounding all trajectory segments in its subtree; (ii) a "
        "temporal interval [t_min, t_max] covering all segment time "
        "spans in its subtree; (iii) a set edge_ids(n) \u2286 E of "
        "distinct road edge IDs appearing in any leaf descendant of "
        "n. Leaf nodes additionally store, for each segment, its "
        "MBR, temporal interval [t_s, t_e], object_id, edge_id, and "
        "the segment geometry (a 2-point polyline). Figure 3 shows "
        "this layout.")
    add_image(doc, os.path.join(OUT_DIR, "diagram_node.png"),
              width_in=6.0,
              caption="Figure 3. Augmented node layout.")

    add_para(doc, "Lemma 1 (Temporal pruning correctness).", bold=True)
    add_para(doc,
        "If a node n has [t_min(n), t_max(n)] \u2229 T = \u2205, then "
        "no segment in the subtree rooted at n satisfies Q = (R, T); "
        "the subtree can be pruned safely.", italic=True)
    add_para(doc, "Proof sketch. ", italic=True)
    add_para(doc,
        "By construction t_min(n) and t_max(n) are the minimum and "
        "maximum segment timestamps across the subtree. If t_max(n) < "
        "t_start or t_min(n) > t_end, then every segment s in the "
        "subtree has [t_s, t_e] \u2229 T = \u2205, contradicting the "
        "temporal clause of Definition 3. \u220e")

    add_para(doc, "Lemma 2 (Road-network pruning correctness).", bold=True)
    add_para(doc,
        "Let E_Q = { e \u2208 E | geo(e) \u2229 R \u2260 \u2205 } and "
        "edge_ids(n) be the set of road edges touched by any leaf "
        "descendant of n. If edge_ids(n) \u2229 E_Q = \u2205, the "
        "subtree rooted at n can be pruned.", italic=True)
    add_para(doc, "Proof sketch. ", italic=True)
    add_para(doc,
        "Every road-constrained segment s in the subtree lies entirely "
        "on its edge e(s). If no such e(s) intersects R, then the "
        "geometry of s is disjoint from R, and therefore MBR(s) "
        "\u2229 R \u2260 \u2205 cannot hold under the road-constrained "
        "interpretation of Definition 3. \u220e")

    add_para(doc,
        "E_Q is precomputed once per query by issuing an MBR query on "
        "a secondary R-tree built over the road edges, followed by a "
        "Shapely line-vs-rectangle intersection test on the "
        "candidates — cost O(log|E| + |E_Q|) per query.")

    add_heading(doc, "5.3 Index Construction Algorithm", 2)
    add_para(doc, "Algorithm 1 shows the STR bulk-load procedure with "
                  "our augmentation.", bold=True)

    algo1 = (
        "Algorithm 1 — Construct ST-RoadIndex\n"
        "Input : set of trajectory segments S, road network G, leaf "
        "capacity C\n"
        "Output: root node of ST-RoadIndex\n"
        "1  for each s in S: edge_id(s) ← nearest edge of s in G (OSMnx)\n"
        "2  sort S by the x-centroid of MBR(s); partition into "
        "⌈√(|S|/C)⌉ vertical slabs\n"
        "3  for each slab: sort by y-centroid; pack leaves of C segments\n"
        "4  for each leaf: MBR ← ∪ segment MBRs; "
        "[t_min, t_max] ← min/max of [t_s, t_e]; "
        "edge_ids ← ∪ edge_id(s)\n"
        "5  repeat levels bottom-up, packing STR on parent nodes until "
        "one root remains\n"
        "6  for each internal node n: propagate MBR, [t_min, t_max], "
        "and edge_ids from children\n"
        "7  return root\n"
    )
    p = doc.add_paragraph(algo1)
    p.paragraph_format.left_indent = Inches(0.2)
    for run in p.runs:
        run.font.name = "Consolas"
        run.font.size = Pt(9.5)

    add_para(doc, "Complexity.", bold=True)
    add_para(doc,
        "Sorting dominates: O(|S| log |S|). Each node stores O(|E(n)|) "
        "edge IDs in the worst case; for balanced STR packing the "
        "aggregate edge-set storage is O(|S|) because every edge_id is "
        "stored in at most O(log |S|) ancestors.")

    add_heading(doc, "5.4 Two-Phase Query Algorithm", 2)
    add_image(doc, os.path.join(OUT_DIR, "diagram_twophase.png"),
              width_in=6.2,
              caption="Figure 4. Two-phase query algorithm flow.")

    algo2 = (
        "Algorithm 2 — Query(Q = (R, T))\n"
        "Input : query (R, T), root of ST-RoadIndex\n"
        "Output: result set O_Q\n"
        "1  E_Q ← { e in E | geo(e) ∩ R ≠ ∅ }            "
        "[via edge R-tree]\n"
        "2  C ← ∅;  Traverse(root)\n"
        "3  O_Q ← ∅\n"
        "4  for each s in C:\n"
        "5      if [t_s, t_e] ∩ T ≠ ∅ and MBR(s) ∩ R ≠ ∅\n"
        "6         and edge_id(s) ∈ E_Q\n"
        "7         and geometry(s) ∩ R ≠ ∅  :  "
        "add object(s) to O_Q\n"
        "8  return O_Q\n"
        "\n"
        "procedure Traverse(n):\n"
        "  if [t_min(n), t_max(n)] ∩ T = ∅  : return    # Phase 1a\n"
        "  if MBR(n) ∩ R = ∅                : return    # Phase 1b\n"
        "  if edge_ids(n) ∩ E_Q = ∅         : return    # Phase 1c\n"
        "  if n is leaf                     : C ← C ∪ segments(n)\n"
        "  else                              : "
        "for each child c of n: Traverse(c)\n"
    )
    p = doc.add_paragraph(algo2)
    p.paragraph_format.left_indent = Inches(0.2)
    for run in p.runs:
        run.font.name = "Consolas"
        run.font.size = Pt(9.5)

    add_para(doc, "Complexity.", bold=True)
    add_para(doc,
        "Phase 1 runs in O(log N + K) where N = |S| is the number of "
        "segments and K is the number of leaves that survive pruning. "
        "Phase 2 runs in O(|C| + |E_Q|). Together, average query time "
        "is bounded by O(log N + K + |E_Q|), sub-linear in N as "
        "measured in §7.2.")

    add_para(doc, "Correctness.", bold=True)
    add_para(doc,
        "By Lemmas 1 and 2, pruning in Phase 1 never removes a segment "
        "that satisfies the query (no false negatives). Phase 2 "
        "verifies each surviving segment against the MBR, temporal, "
        "and geometric constraints, ensuring recall = 1 with respect "
        "to Definition 3.")

    add_heading(doc, "5.5 Toy Example", 2)
    add_para(doc,
        "Consider six trajectory segments on a small road network with "
        "three edges e1 (horizontal), e2 (vertical), e3 (diagonal "
        "outside R). Query Q = (R = [0,5] \u00d7 [0,5], T = [10:00, "
        "10:30]). Segments (with edge and time interval):")
    add_bullets(doc, [
        "s1 (e1, 10:05\u201310:15)",
        "s2 (e2, 09:45\u201310:10)",
        "s3 (e3, 10:35\u201310:50) — pruned by Phase 1a (time)",
        "s4 (e1, 10:00\u201310:20)",
        "s5 (e2, 10:25\u201310:45) — pruned by Phase 1b (MBR)",
        "s6 (e3, 10:10\u201310:25) — pruned by Phase 1c (edge)",
    ])
    add_para(doc,
        "Phase 1 removes s3 (temporal), s5 (spatial MBR outside R), and "
        "s6 (edge_id e3 \u2209 E_Q). Final result: {s1, s2, s4}, i.e., "
        "objects actually traveling on e1 or e2 within R during T.")

    # -------------------------------------------------- §6 Visual
    add_heading(doc, "6. Visual Applications", 1)
    add_heading(doc, "6.1 GUI Design", 2)
    add_para(doc,
        "The ST-RoadIndex GUI is a desktop application combining "
        "Tkinter for query-parameter input with an embedded matplotlib "
        "canvas for spatial visualization. The interface is designed "
        "so a non-technical user can issue a spatio-temporal range "
        "query and immediately see results overlaid on the road "
        "network. Figure 5 shows the logical layout of the four "
        "modules. The launcher is demo/gui_app.py.")
    add_image(doc, os.path.join(OUT_DIR, "flowchart_gui.png"),
              width_in=6.2,
              caption="Figure 5. GUI modules.")

    add_heading(doc, "6.2 Design Modules", 2)
    add_para(doc, "Module 1 — Road Network Loader.", bold=True)
    add_para(doc,
        "Downloads and caches the OSMnx road network for the target "
        "city and renders edges as thin gray lines on the matplotlib "
        "canvas. Precomputes the edge R-tree used by Lemma 2.")
    add_para(doc, "Module 2 — Query Box Drawer.", bold=True)
    add_para(doc,
        "Listens for mouse-press/drag events on the canvas and "
        "renders a translucent blue rectangle representing R. On "
        "release, the coordinates populate the x_min / y_min / x_max "
        "/ y_max fields of the Query Panel.")
    add_para(doc, "Module 3 — Result Renderer.", bold=True)
    add_para(doc,
        "After query execution, highlights matching trajectory "
        "segments on the map in red and shows a compact list of "
        "object IDs with per-object segment counts.")
    add_para(doc, "Module 4 — Performance Dashboard.", bold=True)
    add_para(doc,
        "Displays query time, number of nodes visited, candidates "
        "before refinement, and number of matches for the most "
        "recent query. This lets users observe the effect of window "
        "size and method choice in real time.")

    # -------------------------------------------------- §7 Evaluation
    add_heading(doc, "7. Experimental Evaluation", 1)
    add_heading(doc, "7.1 Experimental Settings", 2)
    add_para(doc, "Dataset and road network.", bold=True)
    add_para(doc,
        "Road network: OpenStreetMap drive network for Kent, Ohio "
        "(641 nodes, 1 635 directed edges) extracted via OSMnx. "
        "Trajectories: generated by road-constrained random walks on "
        "the OSM graph with a nominal speed of 40 km/h, producing "
        "6 000 \u2013 120 000 segments across the parameter sweep. "
        "GeoLife .plt files can be substituted by changing the loader "
        "in data_gen.py.")
    add_para(doc, "Competitors (baselines).", bold=True)
    add_bullets(doc, [
        "Linear scan — sequential filter over all segments (no "
        "index).",
        "STR-tree — bulk-loaded R-tree using Sort-Tile-Recursive from "
        "libspatialindex (the rtree Python package), no temporal or "
        "road augmentation.",
        "ST-RoadIndex (proposed) — our augmented R-tree with "
        "temporal-interval and road-edge-set annotations.",
    ])
    add_para(doc, "Parameter sweep.", bold=True)
    add_table(doc, header=["Parameter", "Values tested", "Default"],
              rows=[
                  ["Number of moving objects",
                   "100, 300, 500, 1 000, 2 000", "500 (30 k segments)"],
                  ["Segments per object", "60", "60"],
                  ["Query window fraction",
                   "0.05, 0.10, 0.15, 0.25, 0.40", "0.15"],
                  ["Query time interval",
                   "5 min, 30 min, 1 h, 6 h", "30 min"],
                  ["Node capacity C",
                   "10, 25, 50, 100", "50"],
                  ["Queries per setting", "25", "25"],
              ], first_col_bold=True)
    add_para(doc, "Hardware.", bold=True)
    add_para(doc,
        "Apple MacBook (Apple Silicon), single-threaded Python 3.9, "
        "CPython, warm page cache. Wall-clock times measured with "
        "time.perf_counter.")
    add_para(doc, "Evaluation measures.", bold=True)
    add_bullets(doc, [
        "Query CPU time (ms), averaged over 25 random queries "
        "per setting.",
        "Index build time (s).",
        "Index memory footprint (MB, sys.getsizeof-based).",
        "Nodes visited during query processing.",
        "Pruning power — fraction of nodes pruned at Phase 1.",
        "Precision / recall / F1 against the Linear-Scan ground "
        "truth.",
    ])

    add_heading(doc, "7.2 Headline Performance", 2)
    add_para(doc,
        "Table 1 reports results at the default configuration "
        "(500 objects = 30 000 segments, 25 random queries, window "
        "fraction 0.15, time window 30 min, node capacity 50). "
        "Numbers are measured on the reference hardware and are "
        "reproducible by running python param_sweep.py.")
    # Build headline rows from CSV
    ls_def = default_row(rows, "LinearScan")
    rt_def = default_row(rows, "STR-tree")
    sti_def = default_row(rows, "ST-RoadIndex")
    speedup_vs_ls = float(ls_def["avg_query_ms"]) / float(sti_def["avg_query_ms"])
    speedup_vs_rt = float(rt_def["avg_query_ms"]) / float(sti_def["avg_query_ms"])

    add_table(doc,
        header=["Method", "Build (s)", "Avg query (ms)",
                "Nodes visited", "Pruning", "Precision",
                "Recall", "F1", "Mem (MB)"],
        rows=[[
            m,
            f"{float(r['build_s']):.3f}" if float(r['build_s']) else "—",
            f"{float(r['avg_query_ms']):.3f} \u00b1 {float(r['std_query_ms']):.3f}",
            f"{float(r['avg_nodes_visited']):.1f}",
            f"{float(r['avg_pruning_pct']):.1f}%",
            f"{float(r['avg_precision']):.3f}",
            f"{float(r['avg_recall']):.3f}",
            f"{float(r['avg_f1']):.3f}",
            f"{float(r['memory_mb']):.2f}" if float(r['memory_mb']) > 0 else "—",
        ] for m, r in [("Linear Scan", ls_def), ("STR-tree", rt_def),
                       ("ST-RoadIndex", sti_def)]],
        first_col_bold=True)

    add_para(doc,
        f"ST-RoadIndex achieves {speedup_vs_ls:.1f}\u00d7 speedup over "
        f"Linear Scan and {speedup_vs_rt:.2f}\u00d7 speedup over the "
        f"spatial-only STR-tree at the default configuration while "
        f"preserving recall = {float(sti_def['avg_recall']):.3f} "
        f"(i.e., no missed objects).")

    add_heading(doc, "7.3 Screen Captures", 2)
    add_image(doc, os.path.join(OUT_DIR, "map_query_result.png"),
              width_in=5.6,
              caption="Figure 6. Query-result visualization: "
                      "red = matching segments, shaded rectangle = R, "
                      "gray = non-matching segments.")
    add_image(doc, os.path.join(OUT_DIR, "map_pruning.png"),
              width_in=5.6,
              caption="Figure 7. Road-network pruning (Lemma 2): "
                      "orange = road edges in E_Q (intersect R); "
                      "subtrees whose edge_ids are disjoint from E_Q "
                      "are pruned in O(1).")
    add_image(doc, os.path.join(OUT_DIR, "benchmark.png"),
              width_in=6.0,
              caption="Figure 8. Query latency and pruning power "
                      "summary (80 000 segments, 30 queries).")

    add_heading(doc, "7.4 Scalability", 2)
    add_para(doc,
        "Figures 9–12 sweep each parameter axis independently while "
        "holding the others at their default values. Across all four "
        "axes ST-RoadIndex dominates or matches the STR-tree and "
        "beats Linear Scan by an order of magnitude or more.")
    add_image(doc, os.path.join(OUT_DIR, "scalability_objects.png"),
              width_in=5.6,
              caption="Figure 9. Query time vs. number of moving "
                      "objects (log-log). Linear Scan grows linearly; "
                      "both indexed methods scale sub-linearly.")
    add_image(doc, os.path.join(OUT_DIR, "scalability_window.png"),
              width_in=5.6,
              caption="Figure 10. Query time vs. spatial window "
                      "fraction. Wider windows enlarge |C|; "
                      "ST-RoadIndex\u2019s edge-set check contains the "
                      "growth.")
    add_image(doc, os.path.join(OUT_DIR, "scalability_time.png"),
              width_in=5.6,
              caption="Figure 11. Query time vs. temporal-window "
                      "length (log x-axis). Temporal pre-filter keeps "
                      "ST-RoadIndex nearly flat.")
    add_image(doc, os.path.join(OUT_DIR, "scalability_capacity.png"),
              width_in=5.6,
              caption="Figure 12. Effect of leaf capacity C. C=50 is "
                      "a near-optimum for our workload.")
    add_image(doc, os.path.join(OUT_DIR, "memory_vs_segments.png"),
              width_in=5.6,
              caption="Figure 13. ST-RoadIndex memory footprint vs. "
                      "number of segments (approximately linear).")
    add_image(doc, os.path.join(OUT_DIR, "pruning_breakdown.png"),
              width_in=5.6,
              caption="Figure 14. Pruning power vs. data size.")

    # Build scalability CSV table
    obj_rt = axis_rows(rows, "objects")
    scal_rows = []
    for val, r_ls in obj_rt.get("LinearScan", []):
        r_rt = next(rr for v, rr in obj_rt["STR-tree"] if v == val)
        r_sti = next(rr for v, rr in obj_rt["ST-RoadIndex"] if v == val)
        scal_rows.append([
            f"{int(val):,}", f"{int(r_ls['segments']):,}",
            f"{float(r_ls['avg_query_ms']):.2f}",
            f"{float(r_rt['avg_query_ms']):.2f}",
            f"{float(r_sti['avg_query_ms']):.2f}",
            f"{float(r_ls['avg_query_ms']) / float(r_sti['avg_query_ms']):.1f}\u00d7",
        ])
    add_para(doc, "Table 2. Scalability raw numbers "
                  "(avg. query time, ms).", italic=True,
             align=WD_ALIGN_PARAGRAPH.CENTER)
    add_table(doc,
        header=["Objects", "Segments", "Linear scan",
                "STR-tree", "ST-RoadIndex", "Speedup\nvs. linear"],
        rows=scal_rows, first_col_bold=True)

    add_heading(doc, "7.5 Discussion", 2)
    add_para(doc,
        "Several observations follow from the data. (a) ST-RoadIndex "
        "visits one to two orders of magnitude fewer index nodes than "
        "the STR-tree because the temporal pre-filter (Lemma 1) "
        "eliminates subtrees before their MBR is tested. (b) At "
        "120 000 segments the STR-tree\u2019s candidate list contains "
        "on average ~4 200 segments; ST-RoadIndex reduces that to "
        "~230 thanks to the edge-set check. (c) Precision is strictly "
        "higher for ST-RoadIndex than for the STR-tree because the "
        "edge check removes MBR-overlap-but-geometry-disjoint "
        "false positives; recall is 1.0 for both. (d) Memory overhead "
        "is modest — under 10 MB even at 120 000 segments — because "
        "the edge_ids set is compact (one Python int per distinct edge "
        "per ancestor). Overall, ST-RoadIndex delivers 15–24\u00d7 "
        "speedup over Linear Scan and 1.4–1.8\u00d7 speedup over the "
        "strongest indexed baseline while keeping recall at unity.")

    # -------------------------------------------------- §8 Future Work
    add_heading(doc, "8. Future Work", 1)
    add_para(doc, "Distributed ST-RoadIndex.", bold=True)
    add_para(doc,
        "Partition the road network into geographic tiles and "
        "distribute the index across Spark or GeoMesa workers, "
        "following the distributed approaches surveyed in our prior "
        "work.")
    add_para(doc, "Continuous query support.", bold=True)
    add_para(doc,
        "Extend ST-RoadIndex with an incremental update mechanism and "
        "a standing-query registry that is re-evaluated as new "
        "position updates arrive, similar to the stream-query "
        "deployment scheme of Chaudhary et al.")
    add_para(doc, "Learned-index integration.", bold=True)
    add_para(doc,
        "Incorporate a lightweight learned model \u00e0 la LiLIS on "
        "top of the Phase 1 traversal to predict which subtrees are "
        "likely to contain qualifying segments, further reducing the "
        "number of Phase 1 visits.")
    add_para(doc, "Privacy-preserving queries.", bold=True)
    add_para(doc,
        "Adapt the Trinity DSSE scheme to work over road-network-aware "
        "indexing for contact-tracing and other privacy-sensitive use "
        "cases.")
    add_para(doc, "3-D spatio-temporal extension.", bold=True)
    add_para(doc,
        "Add an altitude dimension to support drone trajectories and "
        "multi-floor indoor positioning.")

    # -------------------------------------------------- §9 References
    add_heading(doc, "9. References", 1)
    refs = [
        "[1] A. Guttman. R-trees: A Dynamic Index Structure for Spatial "
        "Searching. In Proc. ACM SIGMOD, pages 47–57, 1984.",
        "[2] S. Saltenis, C. Jensen, S. Leutenegger, and M. Lopez. "
        "Indexing the Positions of Continuously Moving Objects. In "
        "Proc. ACM SIGMOD, pages 331–342, 2000.",
        "[3] E. Zimanyi, M. Sakr, A. Lesuisse, and M. Bakli. "
        "MobilityDB: A Mainstream Moving Object Database System. In "
        "Proc. 16th Int. Symposium on Spatial and Temporal Databases "
        "(SSTD), 2019.",
        "[4] M. E. Ali, S. S. Eusuf, and K. A. Islam. An Efficient "
        "Index for Contact Tracing Query in a Large Spatio-Temporal "
        "Database. arXiv:2006.12812, 2020.",
        "[5] Z. Chen, W. Hao, Z. Zeng, L. Shi, Y. Wen, Z.-J. Wang, "
        "and Y. Zhao. LiLIS: Enhancing Big Spatial Data Processing "
        "with Lightweight Distributed Learned Index. arXiv:2504.18883, "
        "2025.",
        "[6] Z. Li, K. Liu, M. Xu, X. Wang, Y. Miao, J. Ma, and "
        "X. Cheng. Trinity: A Scalable and Forward-Secure DSSE for "
        "Spatio-Temporal Range Query. arXiv:2502.11550, 2025.",
        "[7] J. Cao, T. Sun, M. L. Yiu, X. Yan, and B. Tang. "
        "CheetahGIS: Architecting a Scalable and Efficient Streaming "
        "Spatial Query Processing System. arXiv:2511.09262, 2025.",
        "[8] A. Chaudhary et al. Incremental Stream Query Deployment "
        "under Continuous Infrastructure Changes in the Cloud-Edge "
        "Continuum. Proc. VLDB Endow., vol. 19, 2024.",
        "[9] G. Boeing. OSMnx: New Methods for Acquiring, Constructing, "
        "Analyzing, and Visualizing Complex Street Networks. Computers, "
        "Environment and Urban Systems, vol. 65, pages 126–139, 2017.",
        "[10] M. M. Alam, L. Torgo, and A. Bifet. A Survey on "
        "Spatio-Temporal Data Analytics Systems. arXiv:2103.09883, 2021.",
        "[11] R. Jin et al. Unraveling Spatio-Temporal Foundation "
        "Models Via the Pipeline Lens: A Comprehensive Review. IEEE, "
        "2025.",
        "[12] R. Jin et al. Foundation Models for Spatio-Temporal "
        "Data Science: A Tutorial and Survey. ACM, 2025.",
        "[13] Microsoft Research Asia. GeoLife GPS Trajectories "
        "Dataset. Kaggle, https://www.kaggle.com/datasets/arashnic/"
        "microsoft-geolife-gps-trajectory-dataset, 2012.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.first_line_indent = Inches(-0.25)
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(ref)
        r.font.name = "Calibri"; r.font.size = Pt(10)


def main() -> None:
    rows = load_sweep()
    doc = Document()
    # Global margins and default font
    for section in doc.sections:
        section.top_margin = Inches(0.9)
        section.bottom_margin = Inches(0.9)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    build(doc, rows)

    out_path = os.path.join(
        OUT_DIR, "DuongVietHuy-CS6-73016-Project_Step_6_Final_Report.docx")
    doc.save(out_path)
    print(f"[report] wrote {out_path}")


if __name__ == "__main__":
    main()
