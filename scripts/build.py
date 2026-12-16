"""Build a private, deterministic BeamNG mod from a user-defined survey."""

import argparse
import csv
import hashlib
import re
from collections import Counter
from itertools import pairwise
from pathlib import Path

import numpy as np
import scene
import shapely as s
import signals
from mesh import Mesh, triangulate
from survey import Survey, left, number, point, storage_tank


def roadwork(site, roads, pavement):
    paint = Mesh("markings", False)

    def stripe(poly, color="ivory"):
        if not poly.is_empty and poly.area > 0.001:
            paint.surface(color, poly, lambda xy: site.surface(xy) + 0.014, 2, 0.24)

    def bar(center, u, length, width, color="ivory"):
        a = u * length / 2
        b = left(u) * width / 2
        rect = s.Polygon(
            [center - a - b, center + a - b, center + a + b, center - a + b]
        )
        if pavement.covers(rect):
            stripe(rect, color)

    specials = []
    for kind in ("hump", "crossing"):
        for pos, p in site.of(kind):
            line, width, _ = min(roads, key=lambda row: row[0].distance(pos))
            center, u = point(line, line.project(pos))
            if line.distance(pos) > width / 2:
                raise ValueError("Road feature does not lie on a modeled road")
            if kind == "hump":
                h = number(p, "height", 0.08, 0.01, 0.24)
                length = number(p, "length", 4.5, 1.5, 12)
                if any(
                    np.linalg.norm(center - c) < (length + l) / 2
                    for c, _, _, _, l in site.humps
                ):
                    raise ValueError("Overlapping raised surfaces require review")
                site.humps.append((center, u, width, h, length))
            else:
                length = 3.0
            specials.append((kind, center, u, width, length))
    for k, c, u, w, length in specials:
        if k == "crossing":
            for d in np.arange(-w / 2 + 0.5, w / 2, 0.85):
                bar(c + left(u) * d, u, length, 0.42)
        else:
            for sign in (-1, 1):
                v = u * sign
                end = c - v * length / 2
                bar(end, v, 0.17, w - 0.6)
                base = end + v * 0.16 + left(v) * w / 4 * site.side
                triangle = s.Polygon(
                    [
                        base - left(v) * 0.42,
                        base + v * min(1.55, length * 0.38),
                        base + left(v) * 0.42,
                    ]
                )
                if pavement.covers(triangle):
                    stripe(triangle)
    nav = []
    probes = []
    spawns = []
    safe = pavement.buffer(-0.35)
    s.prepare(safe)
    for idx, (line, w, p) in enumerate(roads):
        samples = s.get_coordinates(line.segmentize(1.8))
        heights = site.surface(samples)
        probes.extend(
            np.column_stack([samples, heights])[
                s.contains_xy(safe, *samples.T)
            ].tolist()
        )
        one = p.get("oneway") in ("yes", "1", 1, True, "-1")
        if str(p.get("oneway")) == "-1":
            line = s.reverse(line)
        lane_count = int(number(p, "lanes", 1 if one else 2, 1, 12))
        xy = s.get_coordinates(line.simplify(0.12).segmentize(8))
        nodes = (
            np.column_stack((xy, site.surface(xy) + 0.04, np.full(len(xy), w)))
            .round(4)
            .tolist()
        )
        nav.append(
            scene.obj(
                "DecalRoad",
                position=nodes[0][:3],
                nodes=nodes,
                drivability=1,
                oneWay=one,
                lanesLeft=0 if one else lane_count // 2,
                lanesRight=lane_count if one else lane_count - lane_count // 2,
                material="road_invisible",
                overObjects=True,
                improvedSpline=True,
            )
        )
        for d in np.arange(7, line.length - 6, 6):
            c, u = point(line, d)
            q = c + left(u) * site.side * (w / 4 if not one and w >= 5.6 else 0)
            if any(np.linalg.norm(q - x) < l / 2 + 4 for _, x, _, _, l in specials):
                continue
            if safe.covers(
                s.LineString([q - u * 2.7, q + u * 2.7]).buffer(1.05, cap_style="flat")
            ):
                ahead = s.LineString([q, q + u * 20]).buffer(1, cap_style="flat")
                spawns.append((ahead.intersection(safe).area, q, u))
        if p.get("marking") not in ("solid", "broken", "double"):
            continue
        color = "amber" if p.get("color") == "yellow" else "ivory"
        dash = p["marking"] == "broken"
        step = number(p, "interval", 4.5, 2, 30) if dash else 0.65
        for d in np.arange(step / 2, line.length, step):
            c, u = point(line, d)
            if any(np.linalg.norm(c - x) < l / 2 + 1.5 for _, x, _, _, l in specials):
                continue
            if any(
                j != idx and other.distance(s.Point(c)) < ow / 2 + 0.6
                for j, (other, ow, _) in enumerate(roads)
            ):
                continue
            for off in [-0.14, 0.14] if p["marking"] == "double" else [0]:
                bar(
                    c + left(u) * off,
                    u,
                    step * 0.44 if dash else step + 0.002,
                    0.12,
                    color,
                )
    if not spawns:
        raise ValueError("No clear spawn. Include a longer or wider road.")
    _, start, axis = max(spawns, key=lambda r: r[0])
    road = Mesh("road")
    faces = triangulate(pavement, 1.85, phase=(0.381966, 0.707107))
    for c, u, w, h, length in site.humps:
        close = (
            np.linalg.norm(faces.mean(axis=1) - c, axis=1) < np.hypot(w, length) / 2 + 3
        )
        patch, faces = faces[close], faces[~close]
        for _ in range(4):
            a, b, d = patch.transpose(1, 0, 2)
            ab, bc, ca = (a + b) / 2, (b + d) / 2, (d + a) / 2
            patch = (
                np.array([[a, ab, ca], [ab, b, bc], [ca, bc, d], [ab, bc, ca]])
                .transpose(0, 2, 1, 3)
                .reshape(-1, 3, 2)
            )
        xy = patch.reshape(-1, 2)
        road.triangles("asphalt", np.column_stack([xy, site.surface(xy)]), xy / 5)
    if len(faces):
        xy = faces.reshape(-1, 2)
        road.triangles("asphalt", np.column_stack([xy, site.surface(xy)]), xy / 5)
    road.save()
    if paint.parts:
        paint.save()
    return start, axis, nav, probes


def stair_treads(line, width, count, pavement):
    """Return each surviving step with the same footprint as its exported slab."""
    run = line.length / count
    for j in range(count):
        center, axis = point(line, (j + 0.5) * run)
        a = axis * ((run + 0.012) / 2)
        b = left(axis) * (width / 2)
        shape = s.Polygon(
            [center - a - b, center + a - b, center + a + b, center - a + b]
        )
        if not pavement.intersects(shape):
            yield j, center, axis, shape


def platform_ref(tags):
    """Use only a nonempty reference. Preserve leading zeroes."""
    value = tags.get("ref")
    return str(value).strip() if type(value) in (str, int) else ""


def shared_platform(pos, ref, placed, lines):
    if not ref or ref not in placed:
        return False
    anchor = placed[ref]
    if anchor.distance(pos) > 15:
        return False
    # A divided road or a junction can put distinct platforms close together.
    i = lines.nearest(pos)
    if lines.nearest(anchor) != i:
        return False
    line = lines.geometries[i]

    def side(p):
        lane, u = point(line, line.project(p))
        return (np.array(p.coords[0]) - lane) @ left(u)

    if side(pos) * side(anchor) <= 0:
        return False
    return (
        anchor.equals(pos)
        or not lines.query(s.LineString([anchor, pos]), predicate="intersects").size
    )


def bus_stops(site, obstacles, detail):
    """Place only surveyed furniture and retain the whole footprint for clearance."""
    stops = site.of("bus_stop")
    signs = site.of("bus_sign")
    if not stops and not signs:
        return obstacles
    lines = s.STRtree([g for g, _ in site.of("road")])
    nstops = Counter(platform_ref(t) for _, t in stops)
    nsigns = Counter(platform_ref(t) for _, t in signs)
    placed = {}
    for i, (pos, tags) in enumerate(stops + signs):
        ref = platform_ref(tags)
        independent = i >= len(stops)
        if independent:
            if nsigns[ref] == 1 and shared_platform(pos, ref, placed, lines):
                continue
            site.flags.append("Separate sign. Check stop reference, side and position.")
            tags = {"shelter": "no", "bench": "no"}
        c = np.asarray(pos.coords[0])
        line = lines.geometries[lines.nearest(pos)]
        at = line.project(pos)
        lane, axis = point(line, at)
        normal = left(axis)
        if (lane - c) @ normal < 0:
            normal = -normal
        roof = tags.get("shelter") == "yes"
        bench = tags.get("bench") == "yes"
        if any(tags.get(k) not in ("yes", "no") for k in ("shelter", "bench")):
            site.flags.append("Bus stop furniture partly unknown. Check the platform.")
        size = (1.86, 0.78) if roof else (1.49, 0.46) if bench else (0.37, 0.16)
        footprint = s.Polygon(
            [
                c + axis * x * size[0] + normal * y * size[1]
                for x, y in [(-1, -1), (-1, 1), (1, 1), (1, -1)]
            ]
        )
        z = site.base(c)[0]
        ground = site.base(s.get_coordinates(footprint))
        if (
            line.distance(pos) > 22
            or not site.area.covers(footprint)
            or obstacles.distance(footprint) < 0.20
            or abs(ground - z).max() > 0.21
        ):
            site.flags.append(
                "Bus stop omitted. Check road, grade, access and footprint."
            )
            continue
        obstacles = obstacles.union(footprint)
        if not independent and ref and nstops[ref] == 1:
            placed[ref] = pos
        pole = c + axis * (1.49 if roof else 1.13 if bench else 0)
        detail.slab("trim", pole, z - 0.34, 0.08, 0.08, 2.59, axis)
        detail.slab("amber", pole, z + 1.68, 0.61, 0.08, 0.5, axis)
        detail.slab("ivory", pole, z + 2.18, 0.61, 0.08, 0.12, axis)
        if roof:
            detail.slab("teal", c, z + 2.34, 3.62, 1.46, 0.095, axis)
            for sign in (-1, 1):
                detail.slab(
                    "trim",
                    c + sign * axis * 1.54 - normal * 0.44,
                    z - 0.34,
                    0.09,
                    0.10,
                    2.74,
                    axis,
                )
            detail.slab("pane", c - normal * 0.55, z + 0.22, 0.96, 0.067, 1.86, axis)
            detail.slab("ivory", c - normal * 0.50, z + 0.69, 0.82, 0.04, 1.28, axis)
        if bench:
            for sign in (-1, 1):
                detail.slab(
                    "trim", c + axis * 0.65 * sign, z - 0.34, 0.087, 0.27, 0.81, axis
                )
            for j in range(4):
                detail.slab(
                    "bark",
                    c + normal * 0.117 * (j - 1.5),
                    z + 0.45,
                    1.78,
                    0.097,
                    0.058,
                    axis,
                )
    return obstacles


def scenery(site, pavement):
    ground = Mesh("ground")
    bank = site.area.buffer(25).difference(pavement.buffer(-0.18))
    ground.surface("soil", bank, lambda xy: site.base(xy) - 0.08, 8, 3.8)
    ground.save()
    features = Mesh("features")
    detail = Mesh("detail", False)
    paths = []
    for kind in ("path", "track", "stairs"):
        for line, p in site.of(kind):
            width = number(p, "width", 2.7 if kind == "track" else 1.55, 0.45, 9)
            shape = line.buffer(width / 2, cap_style="flat").difference(pavement)
            paths.append(shape)
            if shape.area < 0.1:
                continue
            if kind != "stairs":
                features.surface(
                    "dirt" if kind == "track" else "paving",
                    shape,
                    lambda xy: site.base(xy) + 0.025,
                    3,
                    0.9,
                )
                continue
            z0, z1 = site.base(s.get_coordinates(line)[[0, -1]])
            rise = number(p, "rise", z1 - z0, -100, 100)
            if abs(rise) < 0.05:
                site.flags.append(
                    "A stair flight lacks vertical evidence. Check landing heights."
                )
            count = int(
                number(
                    p,
                    "step_count",
                    max(1, round(max(abs(rise) / 0.16, line.length / 0.45))),
                    1,
                    1200,
                )
            )
            shown = 0
            for j, c, u, footprint in stair_treads(line, width, count, pavement):
                paths.append(footprint)
                shown += 1
                z = z0 + rise * (j + 1) / count
                features.slab(
                    "paving", c, z - 0.24, line.length / count + 0.012, width, 0.24, u
                )
            if shown < count:
                site.flags.append(
                    f"Road overlap removed {count - shown} of {count} steps. Check the landings."
                )
    circulation = pavement.union(s.union_all(paths)).buffer(0.25)
    blocks = []
    for poly, p in site.of("building"):
        tank = storage_tank(p)
        if tank and "height" not in p:
            site.flags.append(
                "Storage tank height estimated. Verify the roof elevation."
            )
        if poly.intersection(pavement).area > 0.01:
            site.flags.append(
                "Building overlaps pavement. Review the road width or footprint."
            )
        shape = poly.difference(circulation)
        if shape.area < 2:
            continue
        levels = int(number(p, "building:levels", 2, 1, 200))
        height = number(p, "height", 3.1 * levels, 1, 800)
        levels = int(number(p, "building:levels", max(1, round(height / 3.1)), 1, 200))
        for body in s.get_parts(s.orient_polygons(shape)):
            if body.geom_type != "Polygon" or body.area < 2:
                continue
            blocks.append(body)
            heights = site.base(s.get_coordinates(body))
            z = heights.mean()
            roof = z + height
            features.surface("trim", body, roof)
            for ring in [body.exterior, *body.interiors]:
                for a, b in pairwise(s.get_coordinates(ring)):
                    features.face("wall", a, b, heights.min() - 0.5, roof)
                    if tank:
                        continue
                    span = np.linalg.norm(b - a)
                    if span < 2.6:
                        continue
                    u = (b - a) / span
                    count = max(1, int(span / 3.3))
                    for j in range(count):
                        c = a + (b - a) * (j + 0.5) / count - left(u) * 0.04
                        for floor in range(levels):
                            base = z + (floor + 0.27) * height / levels
                            detail.face(
                                "pane",
                                c - u * 0.7,
                                c + u * 0.7,
                                base,
                                base + height / levels * 0.44,
                            )
    obstacles = circulation.union(s.union_all(blocks))
    obstacles = bus_stops(site, obstacles, detail)
    for pos, p in site.of("tree"):
        c = np.array(pos.coords[0])
        if obstacles.distance(pos) < 0.9:
            site.flags.append("Tree omitted to keep access clear.")
            continue
        h = number(p, "height", 5.5, 1, 80)
        base = site.base(c)[0]
        features.slab("bark", c, base - 0.25, 0.24, 0.24, h * 0.62)
        for j in range(3):
            u = np.array([np.cos(j * 1.1), np.sin(j * 1.1)])
            detail.slab(
                "leaf",
                c,
                base + h * (0.47 + j * 0.13),
                h * (0.53 - 0.06 * j),
                h * 0.39,
                h * 0.27,
                u,
            )
    for g, _ in site.of("play"):
        spot = g if g.geom_type == "Point" else g.representative_point()
        if obstacles.distance(spot) < 2.9:
            site.flags.append(
                "Play equipment needs manual placement near a path or building."
            )
            continue
        c = np.array(spot.coords[0])
        z = site.base(c)[0]
        features.slab("teal", c, z - 0.12, 4.4, 3.2, 0.2)
        for dx in (-1.35, 1.35):
            features.slab("amber", c + [dx, 0], z, 0.11, 0.11, 2.4)
        features.slab("amber", c, z + 2.36, 2.9, 0.12, 0.12)
        for dx in (-0.35, 0.35):
            detail.slab("trim", c + [dx, 0], z + 0.65, 0.025, 0.025, 1.73)
        features.slab("ivory", c, z + 0.58, 0.78, 0.38, 0.09)
    for batch in (features, detail):
        if batch.parts:
            batch.save()


def main(args):
    dest = args.output.resolve()
    if dest.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Choose a private output folder outside this repository")
    if not re.fullmatch("[a-z][a-z0-9_]{2,35}", args.key):
        raise ValueError("Use a neutral lowercase level key")
    site = Survey(args.input, args.local, args.side)
    dest.mkdir(parents=True, exist_ok=False)
    scene.start(dest, args.key)
    roads = [(line, number(p, "width", 6.6, 2.5, 50), p) for line, p in site.of("road")]
    pavement = s.union_all(
        [line.buffer(w / 2, quad_segs=6) for line, w, _ in roads]
    ).intersection(site.area)
    s.prepare(pavement)
    start, axis, nav, rays = roadwork(site, roads, pavement)
    scenery(site, pavement)
    spawn = [*start, site.surface(start)[0] + 0.52]
    bindings = signals.build(site, roads, pavement)
    path = scene.finish(dest, site.area, pavement, spawn, axis, nav, bindings)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    from checks import report

    report(
        dest,
        site,
        pavement,
        start,
        axis,
        rays,
        path,
        digest,
        getattr(args, "challenge", False),
    )
    with (dest / "inventory.csv").open("w", newline="", encoding="utf8") as f:
        table = csv.writer(f)
        table.writerow(["input_index", "feature_kind", "crosses_boundary"])
        table.writerows(site.review)
    print("Verified", path.name, digest)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    choice = cli.add_mutually_exclusive_group(required=True)
    choice.add_argument("--input", type=Path)
    choice.add_argument("--demo", action="store_true")
    cli.add_argument("--local", action="store_true")
    cli.add_argument(
        "--challenge",
        action="store_true",
        help="Also build a separate scored drive mod from the routes",
    )
    cli.add_argument("--key", default="local_drive")
    cli.add_argument("--side", choices=["left", "right"], default="right")
    cli.add_argument("--output", type=Path, required=True)
    main(cli.parse_args())
