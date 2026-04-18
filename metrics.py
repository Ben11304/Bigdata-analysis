"""Precision / Recall / F-measure helpers for index correctness evaluation.

Ground truth is the Linear Scan result set (id-of-segments) for each query.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import mean
from typing import Dict, Iterable, List, Sequence, Set

from data_gen import TrajectorySegment


@dataclass
class QualityReport:
    per_query_precision: List[float]
    per_query_recall: List[float]
    per_query_f1: List[float]

    @property
    def avg_precision(self) -> float:
        return mean(self.per_query_precision) if self.per_query_precision else 0.0

    @property
    def avg_recall(self) -> float:
        return mean(self.per_query_recall) if self.per_query_recall else 0.0

    @property
    def avg_f1(self) -> float:
        return mean(self.per_query_f1) if self.per_query_f1 else 0.0


def _prf(pred: Set[int], truth: Set[int]) -> tuple[float, float, float]:
    if not pred and not truth:
        return 1.0, 1.0, 1.0
    tp = len(pred & truth)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(truth) if truth else 1.0
    f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
    return p, r, f1


def score(predictions: Sequence[Iterable[TrajectorySegment]],
          ground_truth: Sequence[Iterable[TrajectorySegment]]) -> QualityReport:
    ps: List[float] = []
    rs: List[float] = []
    fs: List[float] = []
    for pred_segs, truth_segs in zip(predictions, ground_truth):
        p, r, f = _prf({s.seg_id for s in pred_segs},
                       {s.seg_id for s in truth_segs})
        ps.append(p); rs.append(r); fs.append(f)
    return QualityReport(ps, rs, fs)
