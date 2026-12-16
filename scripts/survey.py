"""Offline feature import. Only geometry and supported modeling attributes survive."""

import json
from collections import Counter
from pathlib import Path

import numpy as np
import shapely as s
from scipy.spatial import cKDTree


def example(side="right"):
    """A fictional test track drawn exclusively in local metres."""
    rows = []

    def add(kind, geom, **attributes):
        rows.append(
            {
                "type": "Feature",
                "geometry": json.loads(s.to_geojson(geom)),
                "properties": {"kind": kind, **attributes},
            }
        )

    add("boundary", s.box(-76, -54, 76, 54))
    add("road", s.LineString([(-112, 0), (110, 0)]), width=8, marking="broken")
    add("road", s.LineString([(37, -71), (37, 63)]), width=7, marking="solid")
    add("path", s.LineString([(-92, 10), (20, 10), (20, 38)]))
    add("stairs", s.LineString([(-22, 10), (-22, 25)]))
    for x in range(-70, 71, 14):
        for y, z in ((-45, 0), (0, 0), (10, 0), (25, 1.8), (50, 1.8)):
            add("elevation", s.Point(x, y), z=z)
    add("play", s.box(-31, 25, -9, 39))
    add("building", s.box(47, 16, 62, 32), height=14)
    add("building", s.box(-48, -32, -20, -15), height=8)
    add("hump", s.Point(-8, 0), height=0.08, length=5)
    add("crossing", s.Point(25, 0))
    for x, y, direction, phase in (
        (28, 0, 1, 1),
        (46, 0, -1, 1),
        (37, -10, 1, 2),
        (37, 10, -1, 2),
    ):
        add(
            "signal",
            s.Point(x, y),
            junction=1,
            phase=phase,
            direction=direction,
            expectedApproaches=4,
        )
    lane = 1.7 if side == "left" else -1.7
    add("route", s.LineString([(-56, lane), (55, lane)]), speed=8)
    add("route", s.LineString([(58, -lane), (-55, -lane)]), speed=7)
    for x in range(-60, 60, 12):
        add("tree", s.Point(x, 43))
    return {"type": "FeatureCollection", "features": rows}


def storage_tank(p):
    return "storage_tank" in (p.get("man_made"), p.get("building"))


def kind(p):
    if p.get("kind"):
        return (
            p["kind"]
            if p["kind"]
            in (
                "boundary",
                "road",
                "path",
                "track",
                "stairs",
                "building",
                "tree",
                "bus_stop",
                "bus_sign",
                "hump",
                "crossing",
                "signal",
                "play",
                "route",
                "elevation",
            )
            else "other"
        )
    if p.get("traffic_calming") in ("bump", "hump", "table"):
        return "hump"
    if p.get("natural") == "tree":
        return "tree"
    if p.get("leisure") == "playground":
        return "play"
    if storage_tank(p) or p.get("building") not in (None, "no"):
        return "building"
    h = p.get("highway")
    if h == "bus_stop" or (
        p.get("public_transport") == "platform" and p.get("bus") == "yes"
    ):
        return "bus_stop"
    if h == "crossing":
        return "crossing"
    if h == "steps":
        return "stairs"
    if h in ("footway", "cycleway", "bridleway", "path", "pedestrian"):
        return "path"
    if h == "track":
        return "track"
    if h in (
        "living_street",
        "service",
        "residential",
        "primary",
        "secondary",
        "tertiary",
        "trunk",
        "motorway",
        "unclassified",
        "road",
        "primary_link",
        "secondary_link",
        "tertiary_link",
        "trunk_link",
        "motorway_link",
    ):
        return "road"
    return "other"


def number(p, field, default, low, high):
    value = float(str(p.get(field, default)).removesuffix("m").strip())
    if not low <= value <= high:
        raise ValueError(f"Invalid {field}. Expected {low} to {high} in SI units.")
    return value


class Survey:
    def __init__(self, source, local=False, side="right"):
        self.side = -1 if side == "right" else 1
        data = (
            example(side)
            if source is None
            else json.loads(Path(source).read_text("utf-8-sig"))
        )
        if data.get("type") != "FeatureCollection":
            raise ValueError("Use a GeoJSON FeatureCollection")
        rows = []
        self.flags = []
        for i, f in enumerate(data["features"]):
            p = f.get("properties") or {}
            g = s.from_geojson(json.dumps(f.get("geometry")))
            if g is None or g.is_empty or not g.is_valid:
                raise ValueError(f"Invalid geometry at feature {i}")
            rows.append((i, kind(p), g, p))
        boundary = [g for _, k, g, _ in rows if k == "boundary"]
        if len(boundary) != 1 or boundary[0].geom_type not in (
            "Polygon",
            "MultiPolygon",
        ):
            raise ValueError("Provide one Polygon or MultiPolygon with kind=boundary")
        anchor = s.get_coordinates(boundary[0])[0]

        def project(xy):
            if local or source is None:
                return xy
            if (abs(xy) > [180, 90]).any():
                raise ValueError(
                    "Use longitude and latitude in degrees or specify --local"
                )
            lon, lat = np.radians(xy).T
            a, b = np.radians(anchor)
            return 6371008.8 * np.column_stack(
                (
                    np.cos(lat) * np.sin(lon - a),
                    np.cos(b) * np.sin(lat) - np.sin(b) * np.cos(lat) * np.cos(lon - a),
                )
            )

        def convert(g):
            return s.transform(s.force_2d(g), project)

        outline = convert(boundary[0])
        if (
            not outline.is_valid
            or outline.area < 50
            or outline.area > 16e6
            or max(np.ptp(s.get_coordinates(outline), axis=0)) > 6000
        ):
            raise ValueError(
                "Use a valid local boundary. Divide larger regions into smaller work areas."
            )
        center = np.array(outline.centroid.coords[0])

        def place(g):
            return s.transform(convert(g), lambda xy: xy - center)

        self.area = place(boundary[0])
        self.features = []
        self.review = []
        samples = []
        for i, k, g, p in rows:
            if k == "boundary":
                continue
            projected = place(g)
            if k == "elevation" or k in ("road", "path", "track"):
                xyz = s.get_coordinates(g, include_z=True)
                if k == "elevation" and "z" in p:
                    xyz[:, 2] = float(p["z"])
                for xy, z in zip(s.get_coordinates(projected), xyz[:, 2]):
                    if np.isfinite(z):
                        samples.append([*xy, z])
            if not projected.intersects(self.area):
                continue
            if k == "signal" and projected.geom_type != "Point":
                raise ValueError(f"Signal {i} must be one approach point")
            clipped = projected.intersection(self.area)
            edge = not self.area.covers(projected)
            self.review.append([i, k, edge])
            if p.get("bridge", "no") != "no" or p.get("tunnel", "no") != "no":
                self.flags.append(f"Feature {i} needs grade separation and is omitted")
                continue
            if k == "elevation":
                continue
            if k == "route" and edge:
                raise ValueError(
                    f"Keep the whole filming route inside the boundary, feature {i}"
                )
            keep = 0
            for part in s.get_parts(clipped):
                if (
                    part.geom_type == "LineString"
                    and k in ("road", "path", "track", "stairs", "route")
                    and part.length > 0.5
                    or part.geom_type == "Polygon"
                    and k in ("building", "play")
                    and part.area > 1
                    or part.geom_type == "Point"
                    and k
                    in (
                        "tree",
                        "hump",
                        "crossing",
                        "play",
                        "signal",
                        "bus_stop",
                        "bus_sign",
                    )
                ):
                    pass
                else:
                    continue
                self.features.append((k, part, p))
                keep += 1
            if not keep:
                self.flags.append(
                    f"Feature {i} is unsupported or only touches the edge"
                )
        self.counts = Counter(k for k, _, _ in self.features)
        if not self.counts["road"]:
            raise ValueError("No usable road intersects the boundary")
        self.tree = None
        if samples:
            xyz = np.asarray(samples)
            self.tree = cKDTree(xyz[:, :2])
            self.z = xyz[:, 2] - np.median(xyz[:, 2])
        else:
            self.flags.append("No elevation samples. Terrain is flat.")
        self.humps = []

    def base(self, xy):
        xy = np.atleast_2d(xy)
        if self.tree is None:
            return np.zeros(len(xy))
        if len(self.z) == 1:
            return np.full(len(xy), self.z[0])
        d, ids = self.tree.query(xy, k=min(12, len(self.z)))
        weights = 1 / (4 + d * d) ** 1.5
        return (weights * self.z[ids]).sum(1) / weights.sum(1)

    def surface(self, xy):
        xy = np.atleast_2d(xy)
        z = self.base(xy)
        for center, axis, span, height, length in self.humps:
            delta = xy - center
            t = np.clip(abs(delta @ axis) * 2 / length, 0, 1)
            side = np.clip((span / 2 - abs(delta @ left(axis))) / 0.4, 0, 1)
            z += 0.5 * height * (1 + np.cos(np.pi * t)) * side
        return z

    def of(self, name):
        return [(g, p) for k, g, p in self.features if k == name]


def left(u):
    return np.array([-u[1], u[0]])


def point(line, station):
    xy = np.array(line.interpolate(station).coords[0])
    a = line.interpolate(max(0, station - 0.75))
    b = line.interpolate(min(line.length, station + 0.75))
    v = np.array(b.coords[0]) - a.coords[0]
    if np.linalg.norm(v) < 1e-6:
        raise ValueError("Check for a folded or zero-length line")
    return xy, v / np.linalg.norm(v)
