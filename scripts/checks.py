"""Check the packed level by measuring its actual exported road faces."""

import csv
import json
import re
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
