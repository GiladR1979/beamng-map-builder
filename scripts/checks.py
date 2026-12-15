"""Check the packed level by measuring its actual exported road faces."""

import csv
import json
import re
from itertools import pairwise
from zipfile import ZipFile

import numpy as np
import shapely as s
from survey import left, number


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
    tri = np.concatenate(shapes)
    tree = s.STRtree(s.points(probes[:, :2]))
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    active = normal[:, 2] > 1e-8
    normal, tri = normal[active], tri[active]
    t, p = tree.query(s.polygons(tri[:, :, :2]), predicate="intersects")
    delta = tri[t, 0] - probes[p, :3]
    error = np.sum(delta * normal[t], axis=1) / normal[t, 2]
    top = np.full(len(probes), -np.inf)
    np.maximum.at(top, p, error)
    if not np.isfinite(top).all() or np.any(abs(top) > probes[:, 3]):
        raise ValueError(
            f"Collision check failed at {np.sum(abs(top) > probes[:, 3])} probes. Inspect grades and edge cuts."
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
    for c, u, w, h, length in site.humps:
        for offset in (-w / 4, w / 4):
            for fraction in (-0.55, -0.375, -0.25, 0, 0.25, 0.375, 0.55):
                xy = c + offset * left(u) + u * length * fraction
                target = site.base(xy)[0] + 0.5 * h * (
                    1 + np.cos(2 * np.pi * min(0.5, abs(fraction)))
                )
                checks.append([*xy, target, 0.014])
    error = geometry(path, np.array(checks))
    cars, duration = routes(site, pavement)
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
        "hump_checks": len(checks) - n,
        "max_road_error_m": error,
        "issues": site.flags,
        "visual_review": "pending",
        "engine_test": "pending",
    }
    if challenge:
        from challenge import package

        summary["challenge"] = package(path, digest, cars)
    (folder / "report.json").write_text(json.dumps(summary, indent=2))
    print(f"Road probes {n} | hump probes {len(checks) - n} | maximum error {error} m")
