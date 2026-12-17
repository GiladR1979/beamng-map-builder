"""Check the packed level by measuring its actual exported road faces."""

import csv
import json
import re
import struct
from itertools import pairwise
from zipfile import ZipFile

import numpy as np
import shapely as s
from survey import left, number


def intersections(tri, xy, upward=True):
    """Vertical hits on exported faces in level coordinates."""
    tri = np.asarray(tri, dtype=float)
    if tri.ndim != 3 or tri.shape[1:] != (3, 3) or not np.isfinite(tri).all():
        raise ValueError("Expected finite XYZ triangles")
    tree = s.STRtree(s.points(xy))
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    active = (normal[:, 2] if upward else abs(normal[:, 2])) > 1e-8
    normal, tri = normal[active], tri[active]
    if not len(tri):
        return np.empty(0, dtype=int), np.empty(0)
    t, p = tree.query(s.polygons(tri[:, :, :2]), predicate="intersects")
    delta = tri[t, 0, :2] - xy[p]
    z = tri[t, 0, 2] + np.sum(delta * normal[t, :2], axis=1) / normal[t, 2]
    return p, z


def site_surfaces(layers, points, footprints):
    """Return all supporting material heights and covering building IDs per XY."""
    xy = np.asarray(points, dtype=float)
    if xy.ndim != 2 or xy.shape[1] != 2 or not len(xy) or not np.isfinite(xy).all():
        raise ValueError("Supply finite XY survey positions")
    if not layers:
        raise ValueError("Provide at least one group of surface triangles")
    surfaces = [set() for _ in xy]
    covers = [[] for _ in xy]
    for label, triangles in layers.items():
        indices, z = intersections(triangles, xy)
        for i, h in zip(indices, z, strict=True):
            surfaces[i].add((label, round(float(h), 5)))
    if footprints:
        keys = list(footprints)
        shapes = [footprints[k] for k in keys]
        if any(
            g.geom_type not in ("Polygon", "MultiPolygon")
            or g.is_empty
            or not g.is_valid
            for g in shapes
        ):
            raise ValueError("Use valid building footprints")
        source, target = s.STRtree(shapes).query(s.points(xy), predicate="covered_by")
        for i, j in zip(source, target, strict=True):
            covers[i].append(keys[j])
    return [
        (sorted(hits, key=lambda t: (t[1], str(t[0]))), sorted(ids, key=str))
        for hits, ids in zip(surfaces, covers, strict=True)
    ]


def check_panels(faces, expected, *, tolerance=0.002):
    """Verify pairs of exported triangles against independently planned vertical panels."""
    from scipy.spatial import cKDTree

    tri = np.asarray(faces, dtype=float)
    plan = np.asarray(expected, dtype=float)
    if (
        plan.ndim != 2
        or plan.shape[1] != 7
        or not len(plan)
        or tri.shape != (len(plan), 2, 3, 3)
        or not np.isfinite(plan).all()
        or not np.isfinite(tri).all()
        or not np.isfinite(tolerance)
        or tolerance <= 0
        or (plan[:, 5:] <= 4 * tolerance).any()
    ):
        raise ValueError(
            "Expected paired XYZ triangles and finite panel specifications"
        )
    unit = np.linalg.norm(plan[:, 3:5], axis=1)
    if (abs(unit - 1) > 0.001).any():
        raise ValueError("Panel normals must be horizontal unit vectors")
    tree = cKDTree(plan[:, :3])
    options = tree.query_ball_point(tri.mean(axis=(1, 2)), tolerance)
    if any(len(indices) != 1 for indices in options):
        raise ValueError("Unexpected or ambiguous panel centre")
    ix = np.array([a[0] for a in options])
    if len(set(ix)) != len(plan):
        raise ValueError("Duplicate panel")
    normal = plan[ix, 3:5] / unit[ix, None]
    horizontal = normal[:, ::-1] * [-1, 1]
    local = tri - plan[ix, None, None, :3]
    depth = np.einsum("nijk,nk->nij", local[..., :2], normal)
    across = np.einsum("nijk,nk->nij", local[..., :2], horizontal)
    uv = np.stack([across, local[..., 2]], axis=-1)
    extent = plan[ix, None, None, 5:] / 2
    if (abs(depth) > tolerance).any() or (abs(abs(uv) - extent) > tolerance).any():
        raise ValueError("Panel corner outside the planned rectangle")
    # Map each vertex to a corner. The two triangles must use the same
    # diagonal, with each of its endpoints appearing twice.
    corners = np.sign(uv).astype(int)
    if corners.sum(axis=(1, 2)).any():
        raise ValueError("Invalid panel diagonal")
    a = corners[:, :, 1] - corners[:, :, 0]
    b = corners[:, :, 2] - corners[:, :, 0]
    if (a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0] != 4).any():
        raise ValueError("Reversed or degenerate panel triangle")
    return len(plan)


def resolve_footprints(current, reviewed, *, min_overlap=0.995):
    """Relink reviewed footprints by mutual area overlap after a rebuild."""
    if (
        not isinstance(min_overlap, (float, int, np.number))
        or not np.isfinite(min_overlap)
        or not 0.5 < min_overlap <= 1
    ):
        raise ValueError("Minimum overlap must exceed one half and be at most one")
    old = list(reviewed)
    new = list(current)
    for group in (old, new):
        if not group or any(
            getattr(g, "geom_type", None) not in ("Polygon", "MultiPolygon")
            or g.is_empty
            or not g.is_valid
            or not np.isfinite(g.area)
            or g.area <= 0
            for g in group
        ):
            raise ValueError("Supply nonempty valid polygon footprints")
    tree = s.STRtree(new)
    indices = []
    assigned = set()
    for i, ref in enumerate(old):
        iq = tree.query(ref, predicate="intersects")
        candidates = tree.geometries[iq]
        shared = s.area(s.intersection(ref, candidates))
        # Require the same fraction in both directions. Containment of a
        # smaller replacement alone cannot preserve the reviewed opening.
        matches = iq[
            shared / np.maximum(ref.area, s.area(candidates)) >= min_overlap - 1.0e-12
        ]
        if len(matches) != 1 or int(matches[0]) in assigned:
            raise ValueError(f"Recheck missing or ambiguous footprint at offset {i}")
        indices.append(int(matches[0]))
        assigned.add(indices[-1])
    return indices


def check_fixed_routes(original, revised, *, tolerance=0.001):
    """Preserve all vertices of directed approaches, including shared ends."""
    left0 = list(original)
    right0 = list(revised)
    if (
        not left0
        or len(left0) != len(right0)
        or not np.isfinite(tolerance)
        or tolerance < 0
    ):
        raise ValueError("Supply paired approaches and a nonnegative tolerance")
    for j, (p, q) in enumerate(zip(left0, right0, strict=True)):
        p = np.asarray(p, dtype=float)
        q = np.asarray(q, dtype=float)
        if (
            p.ndim != 2
            or len(p) < 2
            or p.shape[1] not in (2, 3)
            or p.shape != q.shape
            or not np.isfinite(p).all()
            or not np.isfinite(q).all()
            or (np.linalg.norm(p - q, axis=1) > tolerance).any()
        ):
            raise ValueError(f"Recheck fixed approach {j} and its shared vertices")
    return len(left0)


def check_edge_links(
    edges, road_ids, rows, expected_roads, expected_edges, *, tolerance=0.01
):
    """Confirm the road and both directed curb ends before reusing frontage rows."""
    a = np.asarray(edges, dtype=float)
    old = np.asarray(expected_edges, dtype=float)
    refs = np.asarray(rows)
    roads = np.asarray(road_ids, dtype=object)
    saved = np.asarray(expected_roads, dtype=object)
    if (
        not np.isfinite(tolerance)
        or tolerance < 0
        or a.ndim != 3
        or a.shape[1:] != (2, 2)
        or roads.shape != (len(a),)
        or refs.ndim != 1
        or refs.dtype.kind not in "iu"
        or not len(refs)
        or (refs < 0).any()
        or (refs >= len(a)).any()
        or saved.shape != refs.shape
        or old.shape != (len(refs), 2, 2)
        or not np.isfinite(a).all()
        or not np.isfinite(old).all()
    ):
        raise ValueError(
            "Use finite directed XY edges and valid integer row references"
        )
    moved = np.linalg.norm(a[refs] - old, axis=2).max(axis=1) > tolerance
    wrong = np.flatnonzero(moved | (roads[refs] != saved))
    if len(wrong):
        raise ValueError(
            f"Rebuild frontage links from source. First stale row at offset {wrong[0]}"
        )
    return len(refs)


def check_cover(ground, underside, footprint, minimum):
    """Check support, overhead coverage and clearance on a surveyed XY polygon."""
    if (
        not isinstance(footprint, (s.Polygon, s.MultiPolygon))
        or footprint.is_empty
        or not np.isfinite(s.get_coordinates(footprint)).all()
        or not footprint.is_valid
        or footprint.area <= 1e-9
    ):
        raise ValueError("Supply the required covered area as a valid polygon")
    return _check_clearance(ground, underside, minimum, footprint)


def check_overhang(ground, underside, minimum):
    """Measure vertical separation everywhere two exported triangle planes meet."""
    return _check_clearance(ground, underside, minimum, None)


def _check_clearance(ground, underside, minimum, footprint):
    if not np.isscalar(minimum) or not np.isfinite(minimum) or minimum < 0:
        raise ValueError("Use a nonnegative clearance in metres")

    def surfaces(tris, sign, label):
        a = np.asarray(tris, dtype=float)
        if (
            a.ndim != 3
            or a.shape[1:] != (3, 3)
            or not len(a)
            or not np.isfinite(a).all()
        ):
            raise ValueError("Expected nonempty finite XYZ triangles")
        n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
        if (np.abs(n[:, 2]) < 1e-10).any():
            raise ValueError("Exclude vertical and degenerate faces")

        def at(i, p):
            return a[i, 0, 2] + ((a[i, 0, :2] - p) * n[i, :2]).sum(axis=1) / n[i, 2]

        polygons = s.polygons(a[:, :, :2])
        if footprint is not None:
            if (sign * n[:, 2] < 0).any():
                raise ValueError(f"Reversed {label} triangle")
            polygons = s.intersection(polygons, footprint)
            missing = footprint.difference(s.union_all(polygons))
            if missing.area > 1e-9:
                point = missing.representative_point()
                raise ValueError(f"Missing {label} near ({point.x:.4f}, {point.y:.4f})")
        return polygons, at

    floor, below = surfaces(ground, 1, "ground")
    soffit, above = surfaces(underside, -1, "underside")
    i, j = s.STRtree(floor).query(soffit, predicate="intersects")
    if footprint is None:
        order = np.argsort(i, kind="stable")
        i, j = i[order], j[order]
        seen = np.bincount(i, minlength=len(soffit))
        if not seen.all():
            raise ValueError(f"Missing ground under triangle {np.argmin(seen)}")
        # An area sum can mask a hole when two ground layers overlap.
        for ix, group in enumerate(np.split(j, seen.cumsum()[:-1])):
            uncovered = soffit[ix].difference(s.union_all(floor[group]))
            if uncovered.area > 1e-9:
                raise ValueError(f"Missing ground under triangle {ix}")
    # The height difference is linear on each overlap. Its minimum is at
    # a vertex, including new vertices created by crossing triangle edges.
    xy, index = s.get_coordinates(
        s.intersection(soffit[i], floor[j]), return_index=True
    )
    gap = above(i[index], xy) - below(j[index], xy)
    if not len(gap) or not np.isfinite(gap).all():
        raise ValueError("Invalid surface overlap")
    k = np.argmin(gap)
    if gap[k] < minimum - 1e-8:
        raise ValueError(
            f"Underside triangle {i[index[k]]} has only {gap[k]:.4f} m clearance"
        )
    return float(gap[k])


def check_drape(ground, faces, minimum, maximum):
    """Check corners and centres of upward paving against one ground layer."""
    tri = np.asarray(faces, dtype=float)
    if (
        tri.ndim != 3
        or tri.shape[1:] != (3, 3)
        or not len(tri)
        or not np.isfinite(tri).all()
        or not np.isfinite([minimum, maximum]).all()
        or not 0 <= minimum <= maximum
    ):
        raise ValueError("Use finite XYZ paving and ordered nonnegative limits")
    a, b, c = tri.transpose(1, 0, 2)
    if np.any(np.cross(b - a, c - a)[:, 2] <= 1e-8):
        raise ValueError("Paving must face upward")
    probes = np.concatenate([tri, tri.mean(axis=1, keepdims=True)], axis=1).reshape(
        -1, 3
    )
    idx, hits = intersections(ground, probes[:, :2])
    top = np.full(len(probes), -np.inf)
    np.maximum.at(top, idx, hits)
    dz = probes[:, 2] - top
    bad = np.flatnonzero(
        ~np.isfinite(dz) | (dz < minimum - 1e-8) | (dz > maximum + 1e-8)
    )
    if len(bad):
        i = bad[0]
        issue = f"offset {dz[i]:.4f} m" if np.isfinite(dz[i]) else "missing ground"
        raise ValueError(f"Paving triangle {i // 4}, sample {i % 4}: {issue}")
    return float(dz.min()), float(dz.max())


def check_uv(faces, uv):
    """Reject any textured triangle whose UVs lose area at export precision."""
    tri = np.asarray(faces, dtype=float)
    tex = np.asarray(uv, dtype=float)
    if (
        tri.ndim != 3
        or tri.shape[1:] != (3, 3)
        or not len(tri)
        or tex.shape != (len(tri), 3, 2)
        or not np.isfinite(tri).all()
        or not np.isfinite(tex).all()
    ):
        raise ValueError("Supply finite XYZ triangles and a UV pair per corner")
    a, b, c = tri.round(4).transpose(1, 0, 2)
    visible = np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-7
    x, y, z = tex.round(5).transpose(1, 0, 2)
    e, f = y - x, z - x
    area = abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0])
    bad = np.flatnonzero(visible & (area < 1e-12))
    if len(bad):
        raise ValueError(f"UV collapsed at triangle {bad[0]}")
    return int(visible.sum())


def check_bc7(data, size, usage):
    """Validate one 2D DX10 BC7 DDS with its complete mip chain. Return level count."""
    if len(data) < 148 or data[:4] != b"DDS " or data[84:88] != b"DX10":
        raise ValueError("Expected a DX10 DDS header")
    fields = struct.unpack_from("<37I", data)
    w, h, n = fields[4], fields[3], fields[7]
    if (
        fields[1] != 124
        or fields[19] != 32
        or fields[33] != 3
        or fields[34] & 4
        or fields[35] != 1
        or fields[6] > 1
    ):
        raise ValueError("Expected one 2D texture")
    if not w or not h or (w, h) != tuple(size) or n != max(w, h).bit_length():
        raise ValueError("Wrong size or mip count")
    if fields[32] != {"color": 99, "data": 98}.get(usage):
        raise ValueError("Use BC7 sRGB for color or BC7 UNORM for data")
    payload = sum(
        16 * ((max(1, w >> i) + 3) // 4) * ((max(1, h >> i) + 3) // 4) for i in range(n)
    )
    if len(data) != 148 + payload:
        raise ValueError("Incomplete mip chain or trailing bytes")
    return n


def covered_samples(sections, *, step=0.14, across=0.25):
    """Sample paired left and right XYZ points in road order, including both ends."""
    endpoints = np.asarray(sections, dtype=float)
    if (
        endpoints.ndim != 3
        or endpoints.shape[1:] != (2, 3)
        or len(endpoints) < 2
        or not np.isfinite(endpoints).all()
        or not np.isfinite([step, across]).all()
        or min(step, across) <= 0
    ):
        raise ValueError("Use finite pairs of XYZ points and positive grid steps")
    xy = endpoints[:, :, :2]
    edge = xy[:, 1] - xy[:, 0]
    run = np.diff(xy, axis=0)
    # Four signed corner areas reject crossed, folded or reversed sections.
    for width in (edge[:-1], edge[1:]):
        for side in (run[:, 0], run[:, 1]):
            if np.any(width[:, 0] * side[:, 1] - width[:, 1] * side[:, 0] <= 1.0e-9):
                raise ValueError(
                    "Supply consistent left and right edges in travel order"
                )
    rows = [endpoints[:1]]
    for i, dist in enumerate(np.linalg.norm(run, axis=-1).max(axis=1)):
        rows.append(
            np.linspace(endpoints[i], endpoints[i + 1], 1 + int(np.ceil(dist / step)))[
                1:
            ]
        )
    sections = np.concatenate(rows)
    count = int(np.ceil(np.linalg.norm(edge, axis=1).max() / across))
    return np.linspace(sections[:, 0], sections[:, 1], count + 1, axis=1).reshape(-1, 3)


def check_span(lower, overhead, samples, required, tolerance=0.10):
    """Audit a covered footprint. Supply separate lower road and overhead faces."""
    q = np.asarray(samples, dtype=float)
    if (
        q.ndim != 2
        or q.shape[1] != 3
        or not len(q)
        or not np.isfinite(q).all()
        or not np.isfinite([required, tolerance]).all()
        or required <= 0
        or tolerance < 0
    ):
        raise ValueError(
            "Supply finite XYZ samples, positive clearance and a nonnegative tolerance"
        )
    p, z = intersections(lower, q[:, :2])
    floor = np.full(len(q), -np.inf)
    np.maximum.at(floor, p, z)
    p, z = intersections(overhead, q[:, :2], upward=False)
    ceiling = np.full(len(q), np.inf)
    np.minimum.at(ceiling, p, z)
    for name, failed in (
        ("support", abs(floor - q[:, 2]) > tolerance),
        ("overhead", ~np.isfinite(ceiling)),
        ("headroom", ceiling - floor < required),
    ):
        if failed.any():
            raise ValueError(f"Check {name} at sample {np.flatnonzero(failed)[0]}")
    return float(min(ceiling - floor))


def check_join(first, second, samples, max_spread, tolerance=0.10):
    """Check both collision surfaces at XYZ samples within a shared lane footprint."""
    q = np.asarray(samples, dtype=float)
    if (
        q.ndim != 2
        or q.shape[1] != 3
        or not len(q)
        or not np.isfinite(q).all()
        or not np.isfinite([max_spread, tolerance]).all()
        or min(max_spread, tolerance) < 0
    ):
        raise ValueError("Supply finite XYZ samples and nonnegative limits")
    low = np.full(len(q), np.inf)
    high = np.full(len(q), -np.inf)
    for group in (first, second):
        p, z = intersections(group, q[:, :2])
        missing = np.bincount(p, minlength=len(q)) == 0
        if missing.any():
            raise ValueError(f"Check support at sample {np.flatnonzero(missing)[0]}")
        np.minimum.at(low, p, z)
        np.maximum.at(high, p, z)
    spread = high - low
    error = np.maximum(abs(low - q[:, 2]), abs(high - q[:, 2]))
    for name, failed in (
        ("spread", spread > max_spread),
        ("height", error > tolerance),
    ):
        if failed.any():
            raise ValueError(f"Check {name} at sample {np.flatnonzero(failed)[0]}")
    return float(spread.max())


def check_transition(faces, samples, grade_limit, residual_limit, *, tolerance=0.03):
    """Check one ordered run against its designed rise, including close to a joint."""
    q = np.asarray(samples, dtype=float)
    limits = np.array([grade_limit, residual_limit, tolerance], float)
    if (
        q.ndim != 2
        or q.shape[1] != 3
        or len(q) < 2
        or not np.isfinite(q).all()
        or not np.isfinite(limits).all()
        or min(limits) < 0
    ):
        raise ValueError("Use at least two finite XYZ points and nonnegative limits")
    distance = np.linalg.norm(np.diff(q[:, :2], axis=0), axis=1)
    if (distance < 1e-6).any():
        raise ValueError("Separate consecutive stations in XY")
    ids, z = intersections(faces, q[:, :2])
    high = np.full(len(q), -np.inf)
    np.maximum.at(high, ids, z)
    if not np.isfinite(high).all():
        raise ValueError("Missing support on the transition")
    offset = high - q[:, 2]
    grade = abs(np.diff(high)) / distance
    for name, values, limit in (
        ("height", abs(offset), tolerance),
        ("residual", abs(np.diff(offset)), residual_limit),
        ("grade", grade, grade_limit),
    ):
        if values.max() > limit + 1e-9:
            raise ValueError(f"Check {name} at sample {values.argmax()}")
    return float(grade.max())


def check_low_hits(expected, observed, minimum, *, tolerance=0.025, position=0.005):
    """Match every low ceiling return to one expected probe and roof elevation."""
    limits = np.asarray([minimum, tolerance, position], float)
    if not np.isfinite(limits).all() or minimum <= 0 or min(limits) < 0:
        raise ValueError("Use positive headroom and finite nonnegative tolerances")

    def indexed(rows):
        data = np.asarray(rows, float)
        if (
            data.ndim != 2
            or data.shape[1] != 6
            or not len(data)
            or not np.isfinite(data).all()
        ):
            raise ValueError("Use six finite values per low-clearance probe")
        keys = data[:, :2]
        if (keys != np.floor(keys)).any() or (abs(keys) > 2**53 - 1).any():
            raise ValueError("Use exact integer station and track identifiers")
        result = {tuple(row[:2]): row[2:] for row in data}
        if len(result) != len(data):
            raise ValueError("Repeated station and track")
        return result

    plan, actual = indexed(expected), indexed(observed)
    if plan.keys() != actual.keys():
        raise ValueError("Unexpected or missing low-clearance probes")
    for key, ref in plan.items():
        hit = actual[key]
        if np.max(abs(ref[:3] - hit[:3])) > position:
            raise ValueError(f"Check probe position at {key}")
        if min(ref[3] - ref[2], hit[3]) < minimum - 1e-9:
            raise ValueError(f"Insufficient headroom at {key}")
        if abs(hit[2] + hit[3] - ref[3]) > tolerance:
            raise ValueError(f"Check roof elevation at {key}")
    return float(min(hit[3] for hit in actual.values()))


def check_approach(
    faces,
    lane,
    bank_limit,
    grade_limit,
    *,
    track=1.6,
    step=0.10,
    width=None,
    spacing=0.15,
):
    """Measure bank and longitudinal wheel slopes on a single exported road level."""
    limits = np.asarray([track, step, bank_limit, grade_limit], dtype=float)
    if not np.isfinite(limits).all() or min(limits) <= 0:
        raise ValueError("Use finite positive dimensions and slope limits")
    if (
        not isinstance(lane, s.LineString)
        or lane.is_empty
        or lane.has_z
        or not lane.is_valid
        or lane.length <= 0
        or not lane.is_simple
    ):
        raise ValueError("Use one simple XY lane line of positive length")
    count = int(np.ceil(lane.length / step)) + 1
    d = np.linspace(0, lane.length, count)

    def at(v):
        return s.get_coordinates(s.line_interpolate_point(lane, v))

    u = at(d + 0.50) - at(np.maximum(0, d - 0.50))
    length = np.linalg.norm(u, axis=1)
    if (length < 1e-6).any():
        raise ValueError("Check for a folded approach")
    across = np.column_stack([-u[:, 1], u[:, 0]]) / length[:, None]
    offsets = np.array([-track / 2, 0, track / 2])
    if width is not None:
        if not np.isfinite([width, spacing]).all() or width < track or spacing <= 0:
            raise ValueError(
                "Use a finite width at least as wide as the track and positive spacing"
            )
        # Include both wheel tracks exactly, even on an unevenly divided grid.
        half, tyre = width * 0.5, track * 0.5
        side = np.r_[
            np.linspace(0, tyre, 1 + int(np.ceil(tyre / spacing))),
            np.linspace(tyre, half, 1 + int(np.ceil((half - tyre) / spacing)))[1:],
        ]
        offsets = np.r_[-side[:0:-1], side]
    xy = at(d)[:, None, :] + across[:, None, :] * offsets[:, None]
    ids, hits = intersections(faces, xy.reshape(-1, 2))
    z = np.full((count, len(offsets)), -np.inf)
    np.maximum.at(z.ravel(), ids, hits)
    missing = np.flatnonzero(~np.isfinite(z).all(axis=1))
    if len(missing):
        raise ValueError(f"Missing support at {d[missing[0]]:.2f} m")
    if width is None:
        bank = abs(z[:, 0] - z[:, 2]) / track
        distance = np.diff(d)[:, None]
    else:
        bank = (abs(np.diff(z, axis=1)) / np.diff(offsets)).max(axis=1)
        # On the inside of a bend, station spacing can be much smaller.
        delta = np.diff(xy, axis=0)
        distance = np.linalg.norm(delta, axis=2)
        for vec in (u[:-1], u[1:]):
            if np.any((delta * vec[:, None]).sum(axis=2) <= 1.0e-10):
                raise ValueError(
                    "Folded approach grid. Split the bend into narrower lanes"
                )
    grade = abs(np.diff(z, axis=0)) / distance
    if bank.max() > bank_limit + 1e-9:
        raise ValueError(f"Check bank at {d[bank.argmax()]:.2f} m ({bank.max():.1%})")
    if grade.max() > grade_limit + 1e-9:
        i = grade.max(axis=1).argmax()
        raise ValueError(
            f"Check grade between {d[i]:.2f} and {d[i + 1]:.2f} m ({grade.max():.1%})"
        )
    return {
        "stations": count,
        "max_bank": float(bank.max()),
        "max_grade": float(grade.max()),
    }


def check_fork(
    faces,
    origin,
    targets,
    arms,
    bank_limit,
    grade_limit,
    *,
    tolerance=0.04,
    step=0.10,
    spacing=0.15,
):
    """Check every independently surveyed exit from one road split on a single level."""
    if (
        not isinstance(arms, dict)
        or not isinstance(targets, dict)
        or len(targets) < 2
        or targets.keys() != arms.keys()
    ):
        raise ValueError("Supply exactly one lane and width per surveyed branch")
    if not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Use a finite nonnegative tolerance")
    controls = np.asarray([origin, *targets.values()], float)
    if controls.shape != (len(arms) + 1, 2) or not np.isfinite(controls).all():
        raise ValueError("Use finite XY controls")
    for i, pt in enumerate(controls[1:]):
        if np.min(np.linalg.norm(controls[: i + 1] - pt, axis=1)) <= 2 * tolerance:
            raise ValueError("Overlapping fork controls")
    results = {}
    for name, goal in targets.items():
        try:
            lane, width = arms[name]
            if (
                not isinstance(lane, s.LineString)
                or lane.is_empty
                or lane.has_z
                or width is None
            ):
                raise ValueError("Use a 2D lane and full test width")
            ends = s.get_coordinates(lane)[[0, -1]]
            error = np.linalg.norm(ends - [origin, goal], axis=1)
            if not np.isfinite(error).all() or error.max() > tolerance:
                raise ValueError("Lane does not reach both controls in order")
            results[name] = check_approach(
                faces,
                lane,
                bank_limit,
                grade_limit,
                width=float(width),
                step=step,
                spacing=spacing,
            )
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Branch {name}: {exc}") from exc
    return results


def check_street_margins(lanes, feet, bays, *, margin=0.2):
    """Test lane sweeps, complete pole footprints and parking on one road level."""
    if not np.isfinite(margin) or margin < 0:
        raise ValueError("Use a finite nonnegative margin in metres")

    def controls(features, kind):
        a = np.asarray(features, dtype=object)
        if (
            a.ndim != 1
            or not len(a)
            or (s.get_type_id(a) != kind).any()
            or not s.is_valid(a).all()
            or s.is_empty(a).any()
            or s.has_z(a).any()
            or not np.isfinite(s.get_coordinates(a)).all()
        ):
            raise ValueError("Supply nonempty valid XY features for one elevation")
        return a

    pairs = list(lanes)
    lines = controls([line for line, _ in pairs], 1)
    radius = np.array([width for _, width in pairs], dtype=float) * 0.5
    if (
        radius.shape != lines.shape
        or not np.isfinite(radius).all()
        or radius.min() <= 0
    ):
        raise ValueError("Use a positive full travel width for each line")
    feet, bays = controls(feet, 3), controls(bays, 3)
    parking = s.STRtree(bays)
    nearest = parking.nearest(feet)
    gap = s.distance(feet, bays[nearest])
    i = int(gap.argmin())
    if gap[i] <= margin:
        raise ValueError(f"Foot {i} too close to bay {nearest[i]}")
    edges = np.concatenate([feet, bays])
    nearest = s.STRtree(edges).nearest(lines)
    side = s.distance(lines, edges[nearest]) - radius
    i = int(side.argmin())
    if side[i] <= margin:
        label = (
            f"foot {nearest[i]}"
            if nearest[i] < len(feet)
            else f"bay {nearest[i] - len(feet)}"
        )
        raise ValueError(f"Lane {i} too close to {label}")
    return float(min(gap.min(), side.min()))


def check_parking(faces, envelopes, tyres, keep_clear, *, margin=0.2, tolerance=0.05):
    """Return maximum absolute tyre height error after static access checks."""
    bodies = np.asarray(envelopes, dtype=object)
    blocked = np.asarray(keep_clear, dtype=object)
    wheels = np.asarray(tyres, dtype=float)
    if not np.isfinite([margin, tolerance]).all() or min(margin, tolerance) < 0:
        raise ValueError("Use finite nonnegative clearances")
    if (
        bodies.ndim != 1
        or not len(bodies)
        or blocked.ndim != 1
        or wheels.shape != (len(bodies), 4, 3)
        or not np.isfinite(wheels).all()
    ):
        raise ValueError(
            "Supply one outline and four finite XYZ contact points per vehicle"
        )
    features = np.concatenate([bodies, blocked])
    if (
        (s.get_type_id(bodies) != 3).any()
        or not s.is_valid(features).all()
        or s.is_empty(features).any()
        or s.has_z(features).any()
        or not np.isfinite(s.get_coordinates(features)).all()
    ):
        raise ValueError("Use valid nonempty XY outlines and exclusion features")
    xy = wheels[:, :, :2]
    if not s.covers(bodies[:, None], s.points(xy)).all():
        raise ValueError("Tyre outside its vehicle envelope")
    if any(len(np.unique(q, axis=0)) != 4 for q in xy):
        raise ValueError("Use four distinct tyre contacts")
    for objects, reason in ((bodies, "vehicle"), (blocked, "obstacle")):
        a, b = s.STRtree(objects).query(bodies, predicate="dwithin", distance=margin)
        if objects is bodies:
            use = a != b
            a, b = a[use], b[use]
        if len(a):
            raise ValueError(f"Vehicle {a[0]} too close to {reason} {b[0]}")
    which, z = intersections(faces, xy.reshape(-1, 2))
    heights = np.full(4 * len(bodies), -np.inf)
    np.maximum.at(heights, which, z)
    error = abs(heights - wheels[:, :, 2].reshape(-1))
    if (error > tolerance).any():
        i = int(np.argmax(error))
        raise ValueError(f"Check support for vehicle {i // 4}, tyre {i % 4}")
    return float(error.max())


def wheel_tracks(site, start, axis):
    """Sample a representative axle pair at spawn and along every lane route."""
    along = np.array([-1.35, 1.35])[:, None]
    across = np.array([-1.0, 1.0])[:, None]
    axles = start + along * axis
    pairs = [axles[:, None] + 0.8 * across * left(axis)]
    for line, properties in site.of("route"):
        d = np.linspace(0, line.length, int(line.length) + 2)

        def points(stations, path=line):
            return s.get_coordinates(s.line_interpolate_point(path, stations))

        delta = points(d + 0.5) - points(np.maximum(d - 0.5, 0))
        length = np.linalg.norm(delta, axis=1)
        if (length < 1e-6).any():
            raise ValueError("Check for a folded route at a wheel sample")
        normal = np.column_stack([-delta[:, 1], delta[:, 0]]) / length[:, None]
        half = 1.05 if "busLine" in properties else 0.8
        pairs.append(points(d)[:, None] + half * normal[:, None] * across)
    xy = np.concatenate(pairs).reshape(-1, 2)
    return np.column_stack([xy, site.surface(xy), np.full(len(xy), 0.07)]).tolist()


def geometry(path, probes):
    with ZipFile(path) as z:
        base = "levels/" + path.stem + "/"
        if z.testzip() or any(
            not f.startswith(base) or ".." in f for f in z.namelist()
        ):
            raise ValueError("Unexpected package layout")
        objects = z.read(
            base + "main/MissionGroup/Geometry/items.level.json"
        ).splitlines()
        shapes = []
        for line in objects:
            obj = json.loads(line)
            name = obj["shapeName"].lstrip("/")
            if name not in z.namelist():
                raise ValueError("Missing geometry")
            if "/road_" not in name or obj["collisionType"] != "Visible Mesh Final":
                continue
            xml = z.read(name).decode()
            pos = re.search(r'<float_array id="pos-a" count="\d+">([^<]+)', xml)[1]
            coords = np.fromstring(pos, sep=" ").reshape(-1, 3) + obj["position"]
            for face in re.findall("<p>([^<]+)</p>", xml):
                ix = np.fromstring(face, dtype=int, sep=" ")[::3]
                shapes.append(coords[ix.reshape(-1, 3)])
    p, z = intersections(np.concatenate(shapes), probes[:, :2])
    top = np.full(len(probes), -np.inf)
    np.maximum.at(top, p, z - probes[p, 2])
    if not np.isfinite(top).all() or np.any(abs(top) > probes[:, 3]):
        bad = np.flatnonzero(~np.isfinite(top) | (abs(top) > probes[:, 3]))
        raise ValueError(
            f"Collision check failed at {len(bad)} probes, first index {bad[0]}. Inspect grades and edge cuts."
        )
    return round(float(abs(top).max()), 5)


def routes(site, pavement):
    cars = []
    duration = 0
    for i, (line, p) in enumerate(site.of("route")):
        transit = "busLine" in p
        if transit and (
            not i
            or not isinstance(p["busLine"], str)
            or not re.fullmatch(r"[A-Z0-9]{1,4}", p["busLine"])
        ):
            raise ValueError("Use a short public busLine code on a traffic route")
        dwell = p.get("dwellAt", [])
        if "dwellAt" in p and (
            not transit
            or not isinstance(dwell, list)
            or any(
                type(d) not in (int, float) or not 5 < d < line.length - 5
                for d in dwell
            )
            or any(b - a < 10 for a, b in pairwise(dwell))
        ):
            raise ValueError("Supply ordered bus stop distances at least 10 m apart")
        if line.length < 16 or not pavement.covers(
            line.buffer(1.55 if transit else 1.05)
        ):
            raise ValueError(
                f"Route {i} must be at least 16 m and stay clear of road edges"
            )
        speed = number(p, "speed", 7, 1, 25)
        distance = np.linspace(0, line.length, int(line.length) + 2)
        xy = s.get_coordinates(s.line_interpolate_point(line, distance))
        v = np.minimum(
            speed, np.sqrt(np.minimum(3.2 * distance, 4 * (line.length - distance)))
        )
        visits = [int(abs(distance - d).argmin()) for d in dwell]
        for idx in visits:
            delta = distance - distance[idx]
            v = np.minimum(v, np.sqrt(np.maximum(3.2 * delta, -4 * delta)))
        dt = 2 * np.diff(distance) / (v[:-1] + v[1:])
        times = np.r_[0, np.cumsum(dt)]
        for idx in reversed(visits):
            xy = np.insert(xy, idx, xy[idx], axis=0)
            times = np.insert(times, idx, times[idx])
            times[idx + 1 :] += 4
        z = site.surface(xy) + 0.36
        points = [
            {"x": x, "y": y, "z": h, "t": t} for (x, y), h, t in zip(xy, z, times)
        ]
        delay = number(p, "delay", 1, 0, 300)
        cars.append(
            {
                "model": "citybus" if transit else ("vivace", "covet", "etk800")[i % 3],
                **({"line": p["busLine"]} if transit else {}),
                "startDelay": delay,
                "path": points,
            }
        )
        duration = max(duration, delay + float(times[-1]))
    return cars, duration + 3.5


def report(folder, site, pavement, start, axis, rays, path, digest, challenge=False):
    checks = [[*row, 0.10] for row in rays]
    checks.append([*start, site.surface(start)[0], 0.07])
    n = len(checks)
    cars, duration = routes(site, pavement)
    wheels = wheel_tracks(site, start, axis)
    checks.extend(wheels)
    for c, u, w, h, length in site.humps:
        for offset in (-w / 4, w / 4):
            for fraction in (-0.55, -0.375, -0.25, 0, 0.25, 0.375, 0.55):
                xy = c + offset * left(u) + u * length * fraction
                target = site.base(xy)[0] + 0.5 * h * (
                    1 + np.cos(2 * np.pi * min(0.5, abs(fraction)))
                )
                checks.append([*xy, target, 0.014])
    error = geometry(path, np.array(checks))
    config = {
        "key": path.stem,
        "sha256": digest,
        "rays": checks,
        "cars": cars,
        "duration": duration,
        "folder": "frames",
    }
    (folder / "test.json").write_text(json.dumps(config, allow_nan=False))
    with (folder / "coverage.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["cell", "area_m2", "road_m2", "review"])
        a, b, c, d = site.area.bounds
        total = 0
        count = 0
        for x in np.arange(a, c, 100):
            for y in np.arange(b, d, 100):
                cell = s.box(x, y, x + 100, y + 100).intersection(site.area)
                if cell.area > 0:
                    count += 1
                    total += cell.area
                    writer.writerow(
                        [
                            count,
                            round(cell.area, 4),
                            round(cell.intersection(pavement).area, 4),
                            "unreviewed",
                        ]
                    )
    if abs(total - site.area.area) > 0.001:
        raise ValueError("Incomplete boundary coverage")
    summary = {
        "level": path.stem,
        "sha256": digest,
        "features": site.counts,
        "unreviewed_cells": count,
        "road_checks": n,
        "wheel_checks": len(wheels),
        "hump_checks": len(checks) - n - len(wheels),
        "max_road_error_m": error,
        "issues": site.flags,
        "visual_review": "pending",
        "engine_test": "pending",
    }
    if challenge:
        from challenge import package

        summary["challenge"] = package(path, digest, cars)
    (folder / "report.json").write_text(json.dumps(summary, indent=2))
    print(
        f"Road probes {n} | wheel probes {len(wheels)} | hump probes {summary['hump_checks']} | maximum error {error} m"
    )
