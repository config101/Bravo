"""Pure-Python high-current power-trunk width, via, and stub verifier."""

from __future__ import annotations

import heapq
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class TrackSeg:
    """Single PCB track segment in board coordinates (mm)."""

    layer: int
    x0: float
    y0: float
    x1: float
    y1: float
    width: float


@dataclass(frozen=True)
class ViaInfo:
    """PCB via center and finished hole/annular geometry (mm)."""

    x: float
    y: float
    diam: float
    drill: float


@dataclass(frozen=True)
class TrunkSpec:
    """Required full-width backbone endpoints for a high-current power net."""

    net: str
    required_endpoints: Sequence[tuple[str, float, float]]
    min_width: float = 0.60
    min_via_diam: float = 0.70
    min_via_drill: float = 0.35
    stub_endpoints: Sequence[tuple[float, float]] = ()
    tht_points: Sequence[tuple[float, float]] = ()
    max_stub_len: float = 1.8
    min_stub_width: float = 0.25


@dataclass(frozen=True)
class LowCurrentSpec:
    """Minimum track-width check for secondary or analog power rails."""

    net: str
    min_width: float


class _PointRegistry:
    """Clusters 2D coordinates within `tol` mm to stable node indices."""

    def __init__(self, tol: float = 0.05) -> None:
        self.tol = tol
        self.points: list[tuple[float, float]] = []

    def intern(self, x: float, y: float) -> int:
        existing = self.find(x, y)
        if existing is not None:
            return existing
        self.points.append((x, y))
        return len(self.points) - 1

    def find(self, x: float, y: float) -> int | None:
        best_idx: int | None = None
        best_d = self.tol
        for idx, (px, py) in enumerate(self.points):
            d = math.hypot(px - x, py - y)
            if d <= best_d:
                best_d = d
                best_idx = idx
        return best_idx


def _dijkstra_distances(
    adj: dict[tuple[int, int], list[tuple[tuple[int, int], float]]],
    start_nodes: Iterable[tuple[int, int]],
    max_dist: float,
) -> dict[tuple[int, int], float]:
    dist: dict[tuple[int, int], float] = {}
    heap: list[tuple[float, tuple[int, int]]] = []
    for node in start_nodes:
        dist[node] = 0.0
        heapq.heappush(heap, (0.0, node))
    while heap:
        cur_d, cur = heapq.heappop(heap)
        if cur_d > dist.get(cur, math.inf) or cur_d > max_dist:
            continue
        for nxt, w in adj.get(cur, ()):
            nd = cur_d + w
            if nd <= max_dist + 1e-6 and nd < dist.get(nxt, math.inf):
                dist[nxt] = nd
                heapq.heappush(heap, (nd, nxt))
    return dist


def _check_single_trunk(
    spec: TrunkSpec,
    segs: Sequence[TrackSeg],
    vias: Sequence[ViaInfo],
    tol: float = 0.05,
    eps: float = 1e-4,
) -> list[str]:
    if not spec.required_endpoints:
        return []
    if not segs:
        return [f"{spec.net}: no tracks found"]

    reg = _PointRegistry(tol=tol)
    seg_nodes: list[tuple[tuple[int, int], tuple[int, int], float, float]] = []
    for seg in segs:
        n0 = (seg.layer, reg.intern(seg.x0, seg.y0))
        n1 = (seg.layer, reg.intern(seg.x1, seg.y1))
        seg_len = math.hypot(seg.x1 - seg.x0, seg.y1 - seg.y0)
        seg_nodes.append((n0, n1, seg_len, seg.width))

    layer_bridges: list[int] = []
    for via in vias:
        if (
            via.diam >= spec.min_via_diam - eps
            and via.drill >= spec.min_via_drill - eps
        ):
            layer_bridges.append(reg.intern(via.x, via.y))
    for tx, ty in spec.tht_points:
        layer_bridges.append(reg.intern(tx, ty))

    stub_adj: dict[tuple[int, int], list[tuple[tuple[int, int], float]]] = {}
    for n0, n1, seg_len, width in seg_nodes:
        if width >= spec.min_stub_width - eps:
            stub_adj.setdefault(n0, []).append((n1, seg_len))
            stub_adj.setdefault(n1, []).append((n0, seg_len))

    allowed_stub_edges: set[int] = set()
    for sx, sy in spec.stub_endpoints:
        s_idx = reg.find(sx, sy)
        if s_idx is None:
            continue
        dists = _dijkstra_distances(
            stub_adj, [(0, s_idx), (1, s_idx)], spec.max_stub_len
        )
        for idx_seg, (n0, n1, seg_len, width) in enumerate(seg_nodes):
            if width < spec.min_stub_width - eps:
                continue
            d_near = min(dists.get(n0, math.inf), dists.get(n1, math.inf))
            if d_near + seg_len <= spec.max_stub_len + eps:
                allowed_stub_edges.add(idx_seg)

    trunk_adj: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for idx_seg, (n0, n1, _, width) in enumerate(seg_nodes):
        if width >= spec.min_width - eps or idx_seg in allowed_stub_edges:
            trunk_adj.setdefault(n0, []).append(n1)
            trunk_adj.setdefault(n1, []).append(n0)
    for b_idx in layer_bridges:
        trunk_adj.setdefault((0, b_idx), []).append((1, b_idx))
        trunk_adj.setdefault((1, b_idx), []).append((0, b_idx))

    endpoint_nodes: list[tuple[str, list[tuple[int, int]]]] = []
    missing_labels: list[str] = []
    for label, ex, ey in spec.required_endpoints:
        n_idx = reg.find(ex, ey)
        if n_idx is None:
            missing_labels.append(label)
        else:
            endpoint_nodes.append((label, [(0, n_idx), (1, n_idx)]))
    if missing_labels:
        return [
            f"{spec.net}: required trunk endpoint(s) missing track termination: "
            + ", ".join(missing_labels)
        ]

    # BFS from the first required endpoint (both layers if present) to verify all others join it.
    root_label, root_candidates = endpoint_nodes[0]
    visited: set[tuple[int, int]] = set(root_candidates)
    queue = list(root_candidates)
    while queue:
        cur = queue.pop()
        for nxt in trunk_adj.get(cur, ()):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)

    unreachable = [
        label
        for label, cands in endpoint_nodes[1:]
        if not any(node in visited for node in cands)
    ]
    if unreachable:
        return [
            f"{spec.net}: trunk >= {spec.min_width:.2f} mm (vias >= "
            f"{spec.min_via_diam:.2f}/{spec.min_via_drill:.2f} mm) does not reach "
            + ", ".join(unreachable)
            + f" from {root_label}"
        ]
    return []


def verify_trunk_specs(
    tracks_by_net: Mapping[str, Sequence[TrackSeg]],
    vias_by_net: Mapping[str, Sequence[ViaInfo]],
    trunk_specs: Sequence[TrunkSpec],
    low_current_specs: Sequence[LowCurrentSpec],
    tol: float = 0.05,
) -> list[str]:
    """Validate high-current trunk continuity and low-current minimum widths.

    Returns a list of human-readable error strings (empty when all checks pass).
    """
    errors: list[str] = []
    for spec in trunk_specs:
        errors.extend(
            _check_single_trunk(
                spec,
                tracks_by_net.get(spec.net, ()),
                vias_by_net.get(spec.net, ()),
                tol=tol,
            )
        )

    for lc in low_current_specs:
        segs = tracks_by_net.get(lc.net, ())
        if not segs:
            errors.append(
                f"{lc.net}: no tracks found (expected >= {lc.min_width:.2f} mm)"
            )
            continue
        min_seen = min(seg.width for seg in segs)
        if min_seen < lc.min_width - 1e-4:
            errors.append(
                f"{lc.net}: minimum track width {min_seen:.3f} mm < {lc.min_width:.2f} mm"
            )
    return errors
