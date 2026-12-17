"""Offline regression suite using only generated geometry and temporary files."""

import hashlib
import json
import struct
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import shapely as s
from build import main
from challenge import package
from checks import check_approach, check_span, routes, wheel_tracks
from mesh import triangulate
from signals import approaches
from survey import Survey, example


class Checks(unittest.TestCase):
    def test_stop_panels(self):
        from checks import check_panels

        corners = np.array([[1, 4, 2], [1, 6, 2], [1, 6, 3], [1, 4, 3]], float)
        front = corners[[[0, 1, 2], [0, 2, 3]]]
        back = corners[[[3, 2, 1], [3, 1, 0]]] - [0.08, 0, 0]
        spec = [[1, 5, 2.5, 1, 0, 2, 1], [0.92, 5, 2.5, -1, 0, 2, 1]]
        self.assertEqual(check_panels([back, front + 0.0003], spec), 2)
        for bad in [
            [front],
            [front, front],
            [front, back, back],
            [front[:, ::-1], back],
            [front + [0, 0.01, 0], back],
            [front[[0, 0]], back],
            [front * np.nan, back],
            [corners[[[0, 1, 2], [3, 0, 1]]], back],
        ]:
            with self.assertRaises(ValueError):
                check_panels(bad, spec)
        for bad in [
            [],
            [spec[0], spec[0]],
            [[1, 5, 2.5, 0, 0, 2, 1]],
            [[1, 5, 2.5, 1, 0, -2, 1]],
        ]:
            with self.assertRaises(ValueError):
                check_panels([front, back][: len(bad)], bad)
        for tolerance in [0, -1, float("nan"), 0.5]:
            with self.assertRaises(ValueError):
                check_panels([front, back], spec, tolerance=tolerance)

    def test_resolve_footprints(self):
        from checks import resolve_footprints

        a, b = s.box(3, 1, 6, 5), s.box(10, 2, 15, 4)
        extra = s.box(-7, 0, -6, 1)
        self.assertEqual(resolve_footprints([extra, b, a], [a, b]), [2, 1])
        self.assertEqual(resolve_footprints([s.box(3.001, 1, 6, 5)], [a]), [0])
        for current, reviewed in [
            ([a], [b]),
            ([a, a], [a]),
            ([a], [a, a]),
            ([a], [s.box(4, 2, 5, 4)]),
            ([s.box(4, 2, 5, 4)], [a]),
            ([s.box(4, 1, 7, 5)], [a]),
            ([s.Point(2, 3)], [a]),
            ([], [a]),
            ([a], []),
        ]:
            with self.assertRaises(ValueError):
                resolve_footprints(current, reviewed)

    def test_fixed_routes(self):
        from checks import check_fixed_routes

        a = np.array([[0, 0], [2, 0], [3, 2]], float)
        b = np.array([[0, 0], [0, -2]], float)
        self.assertEqual(check_fixed_routes([a, b], [a, b + 0.0001]), 2)
        drift = b.copy()
        drift[0, 0] = 0.45
        for bad in [drift, b[::-1], b[:1], b * np.nan]:
            with self.assertRaises(ValueError):
                check_fixed_routes([a, b], [a, bad])
        for short in [[], [a]]:
            with self.assertRaises(ValueError):
                check_fixed_routes([a, b], short)

    def test_cover_seams(self):
        from checks import check_cover

        def strip(a, b):
            xy = np.array([[a, 0, 0], [b, 0, 0], [b, 1, 0], [a, 1, 0]], float)
            return xy[[[0, 1, 2], [0, 2, 3]]]

        area = s.box(0, 0, 3, 1)
        floor = strip(0, 3)
        gap = np.vstack([strip(0, 1.031), strip(1.038, 3), strip(2, 3)])
        roof = floor[:, ::-1] + [0, 0, 5]
        partial = gap[:, ::-1] + [0, 0, 5]
        samples = [[x, 0.5, 0] for x in np.arange(0, 3, 0.1)]
        self.assertAlmostEqual(check_span(floor, partial, samples, 4.8), 5)
        with self.assertRaisesRegex(ValueError, "Missing underside"):
            check_cover(floor, partial, area, 4.8)
        with self.assertRaisesRegex(ValueError, "Missing ground"):
            check_cover(gap, roof, area, 4.8)
        split = area.difference(s.box(1, -1, 1.1, 2))
        self.assertAlmostEqual(check_cover(gap, partial, split, 4.8), 5)
        for bad in [
            None,
            s.Point(0, 1),
            s.Polygon(),
            s.Polygon([(0, 0), (1, 1), (0, 1), (1, 0)]),
        ]:
            with self.assertRaises(ValueError):
                check_cover(floor, roof, bad, 4.8)
        for a, b in [(floor, roof[:, ::-1]), (floor[:, ::-1], roof)]:
            with self.assertRaisesRegex(ValueError, "Reversed"):
                check_cover(a, b, area, 4.8)

    def test_cover_slopes(self):
        from checks import check_cover

        floor = np.array([[[0, 0, 0], [6, 0, 0], [0, 6, 0]]], float)
        cap = floor[:, ::-1] + [0, 0, 6]
        cap[:, 1, 2] = 0
        area = s.box(0, 0, 2, 1)
        self.assertAlmostEqual(check_cover(floor, cap, area, 4), 4)
        with self.assertRaisesRegex(ValueError, "clearance"):
            check_cover(floor, cap, area, 4.01)
        # A narrow lower beam inside the footprint sets the actual limit.
        beam = np.array([[[0.8, 0, 3], [0.8, 1, 3], [0.81, 0, 3]]])
        self.assertAlmostEqual(check_cover(floor, np.vstack([cap, beam]), area, 2), 3)

    def test_overhang(self):
        from checks import check_overhang

        a, b, c = [[0, 0, 0], [5, 0, 0], [0, 5, 0]]
        peak = [0.9, 0.9, 2]
        ground = np.array([[a, b, peak], [b, c, peak], [c, a, peak]])
        upper = np.array([[c, b, a]]) + [0, 0, 4]
        self.assertAlmostEqual(check_overhang(ground, upper, 2), 2)
        with self.assertRaisesRegex(ValueError, "2.0000 m"):
            check_overhang(ground, upper, 2.01)
        with self.assertRaisesRegex(ValueError, "Missing ground"):
            check_overhang(ground[[0, 1, 1]], upper, 0)
        # The lowest gap can occur on the inner part of an edge where a ridge
        # enters the overhang from outside its footprint.
        ridge = np.array(
            [[[-3, 1, 2], [7, 1, 2], [2, -4, 0]], [[-3, 1, 2], [7, 1, 2], [2, 10, 0]]]
        )
        test = np.array([[[1, 0, 3], [3, 0, 3], [2, 2, 3]]])
        self.assertAlmostEqual(check_overhang(ridge, test, 1), 1)
        for base, roof, limit in [
            (ground, [], 1),
            (ground * 0, upper, 1),
            (ground, upper, -1),
            (ground, upper * np.nan, 1),
        ]:
            with self.assertRaises(ValueError):
                check_overhang(base, roof, limit)

    def test_edge_links(self):
        from checks import check_edge_links

        edges = np.array(
            [[[0, 0], [2, 0]], [[2, 0], [4, 0]], [[4, 0], [6, 0]]], dtype=float
        )
        roads = ["a", "a", "b"]

        def test(keys, labels, lines):
            return check_edge_links(edges, roads, keys, labels, lines)

        self.assertEqual(test([2, 0], ["b", "a"], edges[[2, 0]] + 0.001), 2)
        # An inserted curb can invalidate a row even when its road stays the same.
        for keys, labels, lines in [
            ([0], ["a"], edges[[1]]),
            ([0], ["b"], edges[[0]]),
            ([0], ["a"], edges[[0], ::-1]),
            ([0], ["a"], edges[[0]] * np.nan),
            ([3], ["b"], edges[[2]]),
            ([-1], ["b"], edges[[2]]),
            ([0.1], ["a"], edges[[0]]),
            ([0, 1], ["a"], edges[[0, 1]]),
            ([0, 1], ["a", "a"], edges[[0]]),
        ]:
            with self.assertRaises(ValueError):
                test(keys, labels, lines)

    def test_platform_match(self):
        from build import bus_stops
        from mesh import Mesh

        site = Survey(self.save(), local=True)
        baseline = site.features.copy()
        for code, xy, n in [
            ("sample", (5, -8), 1),
            ("sample", (0, -8), 1),
            ("sample", (15, -8), 1),
            ("sample", (15.1, -8), 2),
            ("sample", (0, 6), 2),
            ("different", (6, -8), 2),
            (None, (6, -8), 2),
            ("", (6, -8), 2),
        ]:
            site.features = [
                *baseline,
                (
                    "bus_stop",
                    s.Point(0, -8),
                    {"ref": "sample", "shelter": "yes", "bench": "no"},
                ),
                ("bus_sign", s.Point(*xy), {"ref": code}),
            ]
            site.flags.clear()
            m = Mesh("sign", False)
            bus_stops(site, s.box(-20, -4, 20, 4), m)
            self.assertEqual(len(m.parts["amber"]), n, (code, xy))
            self.assertEqual(bool(site.flags), n == 2)
        for extra in ("bus_stop", "bus_sign"):
            site.features = [
                *baseline,
                ("bus_stop", s.Point(0, -8), {"ref": "sample"}),
                ("bus_sign", s.Point(4, -8), {"ref": "sample"}),
                (extra, s.Point(8, -8), {"ref": "sample"}),
            ]
            m = Mesh("ambiguous", False)
            bus_stops(site, s.box(-20, -4, 20, 4), m)
            self.assertEqual(len(m.parts["amber"]), 3)
        site.features = [
            *baseline,
            ("bus_stop", s.Point(0, -3), {"ref": "sample", "shelter": "yes"}),
            ("bus_sign", s.Point(5, -8), {"ref": "sample"}),
        ]
        m = Mesh("standalone", False)
        bus_stops(site, s.box(-20, -4, 20, 4), m)
        self.assertEqual(len(m.parts["amber"]), 1)
        self.assertNotIn("teal", m.parts)

    def test_platform_without_pole_clearance(self):
        from build import bus_stops
        from mesh import Mesh

        site = Survey(self.save(), local=True)
        site.features.extend(
            [
                (
                    "bus_stop",
                    s.Point(0, -8),
                    {"ref": "007", "shelter": "yes", "bench": "no"},
                ),
                ("bus_sign", s.Point(5, -8), {"ref": "007"}),
            ]
        )
        blocked = s.union(s.box(-20, -4, 20, 4), s.box(3, -9, 7, -7))
        site.flags.clear()
        detail = Mesh("shared", False)
        bus_stops(site, blocked, detail)
        self.assertEqual(len(detail.parts["amber"]), 1)
        self.assertIn("teal", detail.parts)
        self.assertEqual(site.flags, [])

    def test_platform_input(self):
        for kind, x in [("bus_stop", -10), ("bus_sign", -6)]:
            self.data["features"].append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [x, -8]},
                    "properties": {
                        "kind": kind,
                        "ref": "synthetic-private-label",
                        "bench": "no",
                        "shelter": "yes",
                    },
                }
            )
        dest, result = self.build("mounts")
        self.assertEqual(result["features"]["bus_sign"], 1)
        self.assertEqual(result["features"]["bus_stop"], 1)
        self.assertNotIn("synthetic-private-label", json.dumps(result))
        with ZipFile(dest / "trial.zip") as z:
            for path in z.namelist():
                self.assertNotIn(b"synthetic-private-label", z.read(path))

    def test_stop_furniture(self):
        from build import bus_stops
        from mesh import Mesh
        from survey import kind

        self.assertEqual(kind({"highway": "bus_stop"}), "bus_stop")
        self.assertEqual(
            kind({"public_transport": "platform", "bus": "yes"}), "bus_stop"
        )
        self.assertNotEqual(
            kind({"public_transport": "platform", "train": "yes"}), "bus_stop"
        )
        site = Survey(self.save(), local=True)
        for roof, seat in [
            ("yes", "yes"),
            ("no", "yes"),
            ("yes", "no"),
            ("no", "no"),
            (None, None),
        ]:
            site.features = [v for v in site.features if v[0] != "bus_stop"]
            site.flags.clear()
            site.features.append(
                ("bus_stop", s.Point(0, -8), {"shelter": roof, "bench": seat})
            )
            m = Mesh("flags", False)
            taken = bus_stops(site, s.box(-20, -4, 20, 4), m)
            self.assertTrue(taken.covers(s.Point(0, -8)))
            self.assertEqual("teal" in m.parts, roof == "yes")
            self.assertEqual("bark" in m.parts, seat == "yes")
            self.assertEqual(bool(site.flags), roof is None)
            self.assertIn("amber", m.parts)
            for pieces in m.parts.values():
                for triangles, _ in pieces:
                    self.assertTrue(
                        s.covers(taken, s.points(triangles[:, :, :2])).all()
                    )

    def test_stop_clearance(self):
        for x, y in [(-20, -8), (-20, -8), (0, 0), (75, -8), (-25, -16), (7, 10)]:
            self.data["features"].append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [x, y]},
                    "properties": {
                        "highway": "bus_stop",
                        "shelter": "yes",
                        "bench": "no",
                        "name": "Private location token",
                        "ref": "do-not-export",
                    },
                }
            )
        dest, result = self.build("platforms")
        self.assertEqual(result["features"]["bus_stop"], 6)
        self.assertEqual(sum("Bus stop omitted" in i for i in result["issues"]), 5)
        with ZipFile(dest / "trial.zip") as z:
            for path in z.namelist():
                for value in [b"Private location token", b"do-not-export"]:
                    self.assertNotIn(value, z.read(path))

    def test_site_surfaces(self):
        from checks import site_surfaces

        base = np.array([[[0, 0, 1], [8, 0, 1], [0, 8, 1]]])
        groups = {
            "asphalt": np.vstack([base, base]),
            "concrete": base + [0, 0, 5],
            "soffit": base[:, ::-1] + [0, 0, 4],
        }
        pts = [[1, 1], [2, 2], [3, 3], [4, 8]]
        shell = {"shed": s.box(0, 0, 2, 2)}
        rows = site_surfaces(groups, pts, shell)
        self.assertEqual(rows[0], ([("asphalt", 1), ("concrete", 6)], ["shed"]))
        self.assertEqual(rows[1], rows[0])
        self.assertEqual(rows[2], (rows[0][0], []))
        self.assertEqual(rows[3], ([], []))
        self.assertEqual(site_surfaces(groups, pts, {})[0][1], [])
        for values in [[], [[np.nan, 1]], [[0, 0, 0]]]:
            with self.assertRaises(ValueError):
                site_surfaces(groups, values, shell)
        with self.assertRaisesRegex(ValueError, "footprints"):
            site_surfaces(groups, pts, {"bad": s.Point(0, 0)})

    def test_drape(self):
        from checks import check_drape

        ground = np.array([[[0, 0, 1], [6, 0, 1.6], [0, 6, 1]]])
        paving = ground + [0, 0, 0.04]
        low, high = check_drape(ground, paving, 0.02, 0.04)
        self.assertAlmostEqual(low, 0.04)
        self.assertAlmostEqual(high, 0.04)
        ridge = np.array([[[1, 1, 1.3], [4, 1, 1.6], [1, 4, 1.3]]])
        with self.assertRaisesRegex(ValueError, "sample 3: offset"):
            check_drape(np.vstack([ground, ridge]), paving, 0, 0.05)
        with self.assertRaisesRegex(ValueError, "missing ground"):
            check_drape(ground[:, ::-1], paving, 0, 0.1)
        paving[0, 1, 2] += 0.08
        with self.assertRaisesRegex(ValueError, "sample 1: offset"):
            check_drape(ground, paving, 0, 0.1)
        for faces, lo, hi in [
            (ground[:, ::-1], 0, 1),
            ([], 0, 1),
            (ground, 2, 1),
            (ground, 0, np.inf),
            (ground * np.nan, 0, 1),
        ]:
            with self.assertRaises(ValueError):
                check_drape(ground, faces, lo, hi)

    def test_storage_tanks(self):
        def mesh(tag):
            dest, result = self.build(tag)
            self.assertEqual(result["features"]["building"], 2)
            with ZipFile(dest / "trial.zip") as z:
                return b"".join(
                    z.read(k) for k in z.namelist() if k.endswith(".dae")
                ), result

        self.assertIn(b"pane-sym", mesh("apartments")[0])
        a, b = [
            f for f in self.data["features"] if f["properties"]["kind"] == "building"
        ]
        a["properties"] = {"man_made": "storage_tank"}
        b["properties"] = {"building": "storage_tank", "height": 8}
        models, result = mesh("tanks")
        self.assertIn(b"wall-sym", models)
        self.assertNotIn(b"pane-sym", models)
        self.assertEqual(sum("tank height" in i for i in result["issues"]), 1)

    def test_cooked_color_and_data(self):
        from checks import check_bc7

        def dds(kind):
            header = bytearray(148)
            header[:4] = b"DDS "
            header[84:88] = b"DX10"
            for k, v in [
                (1, 124),
                (3, 4),
                (4, 8),
                (7, 4),
                (19, 32),
                (32, kind),
                (33, 3),
                (35, 1),
            ]:
                struct.pack_into("<I", header, 4 * k, v)
            return bytes(header) + bytes(80)

        src = dds(99)
        self.assertEqual(check_bc7(src, (8, 4), "color"), 4)
        self.assertEqual(check_bc7(dds(98), (8, 4), "data"), 4)
        for blob in (
            src[:-1],
            src + b"a",
            src[:91],
            b"bad!" + src[4:],
            dds(98),
            src[:28] + bytes(4) + src[32:],
        ):
            with self.assertRaises(ValueError):
                check_bc7(blob, (8, 4), "color")
        for wh, usage in [((8, 8), "color"), ((4, 8), "color"), ((8, 4), "normal")]:
            with self.assertRaises(ValueError):
                check_bc7(src, wh, usage)

    def test_covered_width(self):
        from checks import covered_samples

        ends = np.array([[[0, 2, 0], [0, -2, 0]], [[3, 2, 0.3], [3, -2, 0.3]]])
        grid = covered_samples(ends, step=0.1, across=0.25)
        self.assertEqual(grid.shape, (31 * 17, 3))
        np.testing.assert_allclose(grid[:, 2], grid[:, 0] * 0.1)
        for p in ends.reshape(-1, 3):
            self.assertTrue(np.any(np.all(np.isclose(grid, p), axis=1)))
        faces = ends.reshape(-1, 3)[[[0, 1, 2], [1, 3, 2]]]
        roof = faces + [0, 0, 5.0]
        self.assertAlmostEqual(check_span(faces, roof, grid, 4.5), 5.0)
        # A narrow lip midway between two coarse stations, near one shoulder.
        patch = np.array([[[1.44, 1.69, 3.7], [1.50, 1.85, 3.7], [1.56, 1.69, 3.7]]])
        low = np.vstack([roof, patch])
        self.assertAlmostEqual(check_span(faces, low, ends.reshape(-1, 3), 4.5), 5.0)
        with self.assertRaisesRegex(ValueError, "headroom"):
            check_span(faces, low, grid, 4.5)
        for invalid in (
            ends[:1],
            np.zeros_like(ends),
            ends * [np.nan, 1, 1],
            np.array([ends[0], ends[1, ::-1]]),
        ):
            with self.assertRaises(ValueError):
                covered_samples(invalid)
        with self.assertRaises(ValueError):
            covered_samples(ends, step=0)

    def test_parking(self):
        from checks import check_parking

        lot = np.array(
            [
                [[0, 0, 0], [12, 0, 1.2], [0, 12, 0]],
                [[12, 0, 1.2], [12, 12, 1.2], [0, 12, 0]],
            ]
        )
        cars = [s.box(1, 1, 5, 3), s.box(1, 4, 5, 6)]
        wheels = np.array(
            [
                [[x, y + i, x * 0.1] for x in (1.6, 4.3) for y in (1.3, 2.7)]
                for i in (0, 3)
            ]
        )
        clear = [s.box(6, 0, 9, 8), s.Point(3, 0)]
        self.assertAlmostEqual(check_parking(lot, cars, wheels, clear, margin=0.4), 0)
        for obstruction in (s.Point(2, 2), s.LineString([(5.2, 2), (5.2, 3)])):
            with self.assertRaisesRegex(ValueError, "obstacle"):
                check_parking(lot, cars, wheels, [obstruction], margin=0.3)
        with self.assertRaisesRegex(ValueError, "vehicle"):
            check_parking(lot, cars, wheels, [], margin=1.1)
        with self.assertRaisesRegex(ValueError, "support"):
            check_parking(lot, cars, wheels + [0, 0, 0.4], clear)
        with self.assertRaisesRegex(ValueError, "support"):
            check_parking(lot + np.array([20, 0, 0]), cars, wheels, clear)
        with self.assertRaisesRegex(ValueError, "outside"):
            check_parking(lot, cars, wheels[::-1], clear)
        for bad in (
            wheels[:1],
            wheels[:, :3],
            wheels * np.nan,
            np.repeat(wheels[:, :1], 4, axis=1),
        ):
            with self.assertRaises(ValueError):
                check_parking(lot, cars, bad, clear)
        for bad in (float("nan"), -1):
            with self.assertRaises(ValueError):
                check_parking(lot, cars, wheels, clear, margin=bad)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = example()

    def save(self):
        path = self.root / "input.geojson"
        path.write_text(json.dumps(self.data))
        return path

    def build(self, tag, local=True, side="right", challenge=False):
        dest = self.root / tag
        main(
            Namespace(
                input=self.save(),
                output=dest,
                local=local,
                side=side,
                key="trial",
                challenge=challenge,
            )
        )
        result = json.loads((dest / "report.json").read_bytes())
        mod = dest / "trial.zip"
        self.assertEqual(result["sha256"], hashlib.sha256(mod.read_bytes()).hexdigest())
        self.assertTrue(result["road_checks"] > 10)
        config = json.loads((dest / "test.json").read_bytes())
        self.assertGreaterEqual(result["wheel_checks"], 4)
        self.assertEqual(
            len(config["rays"]),
            sum(result[k] for k in ("road_checks", "wheel_checks", "hump_checks")),
        )
        return dest, result

    def test_replay_and_minimization(self):
        for f in self.data["features"]:
            f["properties"].update(
                {
                    "name": "DO_NOT_EXPORT",
                    "addr:street": "DO_NOT_EXPORT",
                    "operator": "DO_NOT_EXPORT",
                    "description": "DO_NOT_EXPORT",
                }
            )
        dest, a = self.build("first")
        self.assertEqual(a["hump_checks"], 14)
        with ZipFile(dest / "trial.zip") as z:
            for item in z.namelist():
                self.assertNotIn(b"DO_NOT_EXPORT", z.read(item))
                self.assertNotIn(Path(item).suffix, (".lua", ".csv", ".ps1", ".log"))
        for f in dest.iterdir():
            if f.is_file():
                self.assertNotIn(b"DO_NOT_EXPORT", f.read_bytes())
        second, b = self.build("second", challenge=True)
        extra = b.pop("challenge")
        self.assertEqual(a, b)
        self.assertFalse((dest / extra["file"]).exists())
        mod = second / extra["file"]
        self.assertEqual(extra["sha256"], hashlib.sha256(mod.read_bytes()).hexdigest())
        instructions = (second / "INSTALL.txt").read_text()
        for checksum in (a["sha256"], extra["sha256"]):
            self.assertIn(checksum, instructions)
        with ZipFile(mod) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len(z.namelist()), 4)
            for item in z.namelist():
                self.assertTrue(
                    item.startswith(("scripts/mapRun", "lua/ge/extensions/mapRun"))
                )
                for marker in (b"DO_NOT_EXPORT", b"__MODULE__", b"__LEVEL__"):
                    self.assertNotIn(marker, z.read(item))
            data = json.loads(
                z.read(next(n for n in z.namelist() if n.endswith("routes.json")))
            )
            self.assertEqual(len(data), 2)
            self.assertEqual(
                data, json.loads((dest / "test.json").read_bytes())["cars"]
            )
        repeat = package(dest / "trial.zip", a["sha256"], data)
        self.assertEqual(repeat, extra)
        with self.assertRaises(FileExistsError):
            self.build("first")
        with self.assertRaisesRegex(ValueError, "outside"):
            main(
                Namespace(
                    input=None,
                    output=Path(__file__).parent / "ignored",
                    key="trial",
                    side="left",
                    local=True,
                )
            )

    def test_geographic_transform_and_clipping(self):
        self.data["features"] = self.data["features"][:2]
        self.data["features"][1]["properties"] = {"highway": "residential", "width": 7}
        for lat in (-60, 0, 70):
            rows = example()["features"][:2]
            for f in rows:
                g = s.from_geojson(json.dumps(f["geometry"]))

                def degrees(xy, latitude=lat):
                    lon = np.degrees(
                        xy[:, 0] / 6371008.8 / np.cos(np.radians(latitude))
                    )
                    return np.column_stack(
                        [
                            (lon + 360) % 360 - 180,
                            latitude + np.degrees(xy[:, 1] / 6371008.8),
                        ]
                    )

                f["geometry"] = json.loads(s.to_geojson(s.transform(g, degrees)))
            rows[1]["properties"] = {"highway": "residential", "width": 7}
            self.data["features"] = rows
            survey = Survey(self.save())
            self.assertTrue(survey.review[0][2])
            self.assertAlmostEqual(survey.of("road")[0][0].length, 152, delta=0.05)
        dest, summary = self.build("geographic", False, "left")
        self.assertEqual(summary["hump_checks"], 0)
        self.assertEqual(json.loads((dest / "test.json").read_bytes())["cars"], [])
        with ZipFile(dest / "trial.zip") as z:
            self.assertNotIn("levels/trial/signals.json", z.namelist())

    def test_demo_lanes(self):
        for side, expected in [("right", -1.7), ("left", 1.7)]:
            routes = Survey(None, side=side).of("route")
            self.assertAlmostEqual(routes[0][0].coords[0][1], expected)
            self.assertAlmostEqual(routes[1][0].coords[0][1], -expected)
        # An explicit input is already in its intended lanes.
        explicit = Survey(self.save(), True, "left")
        self.assertAlmostEqual(explicit.of("route")[0][0].coords[0][1], -1.7)

    def test_signal_bindings(self):
        dest, _ = self.build("left", side="left")
        with ZipFile(dest / "trial.zip") as z:
            root = "levels/trial/"
            cfg = json.loads(z.read(root + "signals.json"))
            rows = z.read(root + "main/MissionGroup/Geometry/items.level.json")
            items = [json.loads(row) for row in rows.splitlines()]
            lights = [o for o in items if "signalInstance" in o]
            self.assertEqual(len(lights), 4)
            self.assertTrue(
                all(
                    o["useInstanceRenderData"] and o["collisionType"] == "None"
                    for o in lights
                )
            )
            self.assertCountEqual(
                [o["signalInstance"] for o in lights],
                [a["name"] for a in cfg["instances"]],
            )
            self.assertAlmostEqual(cfg["instances"][0]["pos"][1], 2)
            (seq,) = cfg["sequences"]
            ids = [p["controllerIds"][0] for p in seq["phases"]]
            self.assertEqual(ids, [c["id"] for c in cfg["controllers"]])
            self.assertEqual(
                [a["controllerId"] for a in cfg["instances"]],
                [ids[0]] * 2 + [ids[1]] * 2,
            )
            self.assertTrue(all(a["sequenceId"] == seq["id"] for a in cfg["instances"]))
            for i in range(3):
                self.assertIn(root + f"art/shapes/lamp{i}.data.png", z.namelist())

    def test_bad_signals(self):
        for key, value, message in [
            ("direction", 0, "direction"),
            ("junction", "DO_NOT_EXPORT", "junction"),
            ("phase", 1, "both"),
        ]:
            self.data = example()
            for f in self.data["features"]:
                if f["properties"]["kind"] == "signal":
                    f["properties"][key] = value
            site = Survey(self.save(), True)
            roads = [(line, p["width"], p) for line, p in site.of("road")]
            with self.assertRaisesRegex(ValueError, message):
                approaches(site, roads, s.Polygon())

    def test_missing_approach(self):
        signals = [
            f for f in self.data["features"] if f["properties"]["kind"] == "signal"
        ]
        for f in signals:
            f["properties"]["expectedApproaches"] = 4
        self.data["features"].remove(signals[0])
        site = Survey(self.save(), True)
        roads = [(line, p["width"], p) for line, p in site.of("road")]
        with self.assertRaisesRegex(ValueError, "approach count"):
            approaches(site, roads, s.Polygon())

    def test_transit(self):
        traffic = [
            f for f in self.data["features"] if f["properties"]["kind"] == "route"
        ][1]
        p = traffic["properties"]
        p.update(busLine="X2", dwellAt=[30, 75])
        pavement = s.box(-70, -5, 70, 5)
        fleet, _ = routes(Survey(self.save(), True), pavement)
        self.assertEqual(fleet[1]["model"], "citybus")
        self.assertEqual(fleet[1]["line"], "X2")
        self.assertEqual(sum(np.diff([v["t"] for v in fleet[1]["path"]]) == 4), 2)
        for line, stops in [
            ("secret route", []),
            ("X2", [90, 20]),
            ("X2", [999]),
            ("X2", [True]),
        ]:
            p.update(busLine=line, dwellAt=stops)
            with self.assertRaises(ValueError):
                routes(Survey(self.save(), True), pavement)

    def test_grid_seams(self):
        block = s.box(-5, -4, 9, 7).difference(s.box(1, 2, 2, 3))
        faces = triangulate(block, 1.85, phase=(0.381966, 0.707107))
        triangles = s.polygons(faces)
        self.assertAlmostEqual(s.area(triangles).sum(), block.area)
        self.assertLess(block.symmetric_difference(s.union_all(triangles)).area, 1e-8)
        self.assertFalse(np.any(np.isclose(faces, 0)))

    @staticmethod
    def strip(x0=-1, x1=12, y0=-4, y1=4, h=0):
        p = np.array([[x0, y0, h], [x1, y0, h], [x1, y1, h], [x0, y1, h]], float)
        return p[[[0, 1, 2], [0, 2, 3]]]

    def test_raised_edge(self):
        lane = s.LineString(((0, 0), (10, 0)))
        faces = np.vstack([self.strip(), self.strip(1, 2, 2.92, 3.42, 0.32)])
        self.assertEqual(check_approach(faces, lane, 0.12, 0.25)["max_grade"], 0)
        with self.assertRaisesRegex(ValueError, "Check bank"):
            check_approach(faces, lane, 0.12, 0.25, width=7)
        with self.assertRaisesRegex(ValueError, "Check grade"):
            check_approach(faces, lane, 10, 0.25, width=7)
        with self.assertRaisesRegex(ValueError, "Missing support"):
            check_approach(self.strip(), lane, 0.12, 0.25, width=8.2)

    def test_fork_all_branches(self):
        from checks import check_fork

        a = s.LineString([(0, 0), (15, 0)])
        b = s.LineString([(0, 0), (12, 9)])
        faces = self.strip(-3, 18, -4, 13)
        targets = {"main": (15, 0), "ramp": (12, 9)}
        arms = {"main": (a, 3.5), "ramp": (b, 3.2)}

        def run(mesh, branches):
            return check_fork(mesh, (0, 0), targets, branches, 0.12, 0.17)

        self.assertEqual(set(run(faces, arms)), set(targets))
        # A straight-through scan misses a lip past the twelfth metre.
        fault = np.vstack([faces, self.strip(11.1, 11.4, 8.35, 8.75, 0.23)])
        check_approach(fault, a, 0.12, 0.17, width=3.5)
        with self.assertRaisesRegex(ValueError, "ramp"):
            run(fault, arms)
        for bad in (
            {"main": (a, 3.5)},
            {**arms, "ramp": (a, 3.2)},
            {**arms, "ramp": (s.reverse(b), 3.2)},
            {**arms, "ramp": (s.LineString([(1, 0), (12, 9)]), 3.2)},
            {**arms, "ramp": (b, None)},
            {**arms, "spare": (b, 3.2)},
        ):
            with self.assertRaises(ValueError):
                run(faces, bad)

    def test_fork_controls(self):
        from checks import check_fork

        faces = self.strip(-2, 12, -3, 12)
        branches = {
            "a": (s.LineString([(0, 0), (9, 0)]), 3),
            "b": (s.LineString([(0, 0), (0, 9)]), 3),
        }
        for targets in (
            {"a": (9, 0), "b": (9, 0)},
            {"a": (9, 0), "b": (0, np.nan)},
            {"a": (9, 0), "b": (0, 0)},
        ):
            with self.assertRaises(ValueError):
                check_fork(faces, (0, 0), targets, branches, 0.1, 0.2)

    def test_street_margins(self):
        from checks import check_street_margins

        lane = s.LineString([(0, 0), (4, 0), (4, 5)])
        bays = [s.box(1, -4, 3, -2), s.box(6, 1, 8, 5)]
        feet = [s.box(8.46, 2, 8.62, 2.2)]
        self.assertAlmostEqual(check_street_margins([(lane, 3)], feet, bays), 0.46)
        # The bend radius reaches this stall even though the lane nodes miss it.
        with self.assertRaisesRegex(ValueError, "Lane"):
            check_street_margins([(lane, 3)], feet, [s.box(1.8, -2.5, 2.1, -1.4)])
        with self.assertRaisesRegex(ValueError, "Foot"):
            check_street_margins([(lane, 3)], [s.box(8.09, 2.1, 8.32, 2.7)], bays)
        with self.assertRaisesRegex(ValueError, "Lane"):
            check_street_margins([(lane, 3)], [s.box(3, 3, 3.1, 3.1)], bays)

    def test_street_controls(self):
        from checks import check_street_margins

        good = s.LineString([(0, 0), (5, 0)])
        foot = [s.box(0, 4, 0.3, 4.5)]
        bays = [s.box(0, -4, 3, -2)]
        for segment in [
            (good, -1),
            (good, np.nan),
            (s.Point(0, 0), 3),
            (s.LineString([(0, 0, 1), (0, 1, 1)]), 3),
        ]:
            with self.assertRaises(ValueError):
                check_street_margins([segment], foot, bays)
        for outlines in ([], [s.Polygon()], [s.Point(1, 4)], [None]):
            with self.assertRaises(ValueError):
                check_street_margins([(good, 3)], outlines, bays)
        with self.assertRaises(ValueError):
            check_street_margins([(good, 3)], foot, bays, margin=np.inf)

    def test_full_width_slopes(self):
        lane = s.LineString(((0, 0), (10, 0)))
        faces = self.strip()
        faces[:, :, 2] = faces[:, :, 0] * 0.12 + faces[:, :, 1] * 0.04
        for width in (1.6, 6.37, 8):
            a = check_approach(faces, lane, 0.05, 0.13, width=width)
            self.assertAlmostEqual(a["max_grade"], 0.12)
            self.assertAlmostEqual(a["max_bank"], 0.04)
        for w, sp in ((1.5, 0.2), (4, 0), (np.inf, 0.1), (6, np.nan)):
            with self.assertRaises(ValueError):
                check_approach(faces, lane, 0.05, 0.13, width=w, spacing=sp)

    def test_inside_wheel_grade(self):
        # Equal heights along the radii, shorter path on the inside.
        a = np.linspace(-0.2, 1.8, 201)
        arcs = np.array([np.c_[r * np.cos(a), r * np.sin(a), 0.64 * a] for r in (2, 6)])
        faces = np.vstack(
            [
                np.stack((arcs[0, :-1], arcs[1, :-1], arcs[1, 1:]), axis=1),
                np.stack((arcs[0, :-1], arcs[1, 1:], arcs[0, 1:]), axis=1),
            ]
        )
        lane = s.LineString(arcs[:, 20:175, :2].mean(axis=0))
        compact = check_approach(faces, lane, 0.08, 0.24)
        strip = check_approach(faces, lane, 0.08, 0.24, width=1.6)
        self.assertAlmostEqual(compact["max_grade"], strip["max_grade"])
        with self.assertRaisesRegex(ValueError, "Check grade"):
            check_approach(faces, lane, 0.08, 0.20)

    def test_folded_strip(self):
        lane = s.LineString(((0, 0), (5, 0), (5, 4)))
        with self.assertRaisesRegex(ValueError, "Folded approach grid"):
            check_approach(self.strip(-5, 10, -5, 8), lane, 0.10, 0.20)
        with self.assertRaisesRegex(ValueError, "Folded approach grid"):
            check_approach(self.strip(-5, 10, -5, 8), lane, 0.10, 0.20, width=5)

    def test_portal(self):
        lane = s.LineString([(0, 0), (5, 0)])
        faces = np.array([[[-1, -3, 0], [12, -3, 0], [-1, 7, 0]]], dtype=float)
        faces[:, :, 2] = faces[:, :, 1] * 0.02
        result = check_approach(faces, lane, 0.08, 0.20)
        self.assertEqual(result["stations"], 51)
        self.assertAlmostEqual(result["max_bank"], 0.02)
        # A narrow rise between metre stations on the left wheel path.
        bump = np.array([[[1.39, 0.45, 0.33], [1.61, 0.45, 0.33], [1.5, 1.28, 0.33]]])
        with self.assertRaisesRegex(ValueError, "bank at 1.50"):
            check_approach(np.vstack([faces, bump]), lane, 0.08, 0.20)
        with self.assertRaisesRegex(ValueError, "support"):
            check_approach(faces + [1.1, 0, 0], lane, 0.08, 0.20)
        faces[:, :, 2] += faces[:, :, 0] * 0.28
        with self.assertRaisesRegex(ValueError, "grade"):
            check_approach(faces, lane, 0.08, 0.20)
        with self.assertRaisesRegex(ValueError, "positive"):
            check_approach(faces, lane, 0.08, 0.20, step=0)

    def test_posted_opening(self):
        from checks import check_low_hits

        plan = [[1, -1, 4, 0, 3, 5.35], [1, 1, 4, 2, 3.02, 5.35]]
        actual = [[1, 1, 4, 2, 3.02, 2.33], [1, -1, 4, 0, 3, 2.35]]
        self.assertAlmostEqual(check_low_hits(plan, actual, 2.20), 2.33)
        for failed in (
            actual[1:],
            actual + actual,
            [*actual, [2, 0, 4, 1, 3, 2.35]],
            [],
        ):
            with self.assertRaises(ValueError):
                check_low_hits(plan, failed, 2.20)
        with self.assertRaises(ValueError):
            check_low_hits(plan + plan, actual, 2.20)
        with self.assertRaises(ValueError):
            check_low_hits(plan, actual, 2.34)
        for k, wrong in enumerate((1.1, 0, 4.1, 2.1, 3.24, 2.40)):
            broken = np.array(actual, float)
            broken[0, k] = wrong
            with self.assertRaises(ValueError):
                check_low_hits(plan, broken, 2.20)
        with self.assertRaises(ValueError):
            check_low_hits(plan, actual, np.nan)

    def test_inclined_joint(self):
        from checks import check_transition

        ramp = self.strip()
        ramp[:, :, 2] = 0.145 * ramp[:, :, 0]
        points = [[1, 1, 0.145], [1.4, 1, 0.203], [1.8, 1, 0.261]]
        self.assertAlmostEqual(check_transition(ramp, points, 0.16, 0.01), 0.145)
        # All stations look close to design alone, but the brief step is too high.
        edge = self.strip(1.38, 1.42, 0.9, 1.1, 0.217)
        with self.assertRaisesRegex(ValueError, "residual"):
            check_transition(np.vstack([ramp, edge]), points, 0.2, 0.01)
        with self.assertRaisesRegex(ValueError, "grade"):
            check_transition(ramp, points, 0.14, 0.01)
        for broken in (
            [],
            points[:1],
            points[:1] * 2,
            [[1, 1, 0.14], [2, 1, np.nan]],
            points + [[14, 1, 2.03]],
        ):
            with self.assertRaises(ValueError):
                check_transition(ramp, broken, 0.17, 0.01)

    def test_join(self):
        from checks import check_join

        road = np.array([[[0, 0, 1], [6, 0, 1.6], [0, 6, 1]]])
        q = [[1, 1, 1.1], [2, 1, 1.2]]
        other = road - [0, 0, 0.03]
        self.assertAlmostEqual(check_join(road, other, q, 0.05), 0.03)
        hidden = np.vstack([other, road - [0, 0, 0.38]])
        roof = road[:, ::-1] + [0, 0, 5]
        self.assertAlmostEqual(check_span(np.vstack([road, hidden]), roof, q, 4.5), 5)
        with self.assertRaisesRegex(ValueError, "spread at sample 0"):
            check_join(road, hidden, q, 0.05)
        with self.assertRaisesRegex(ValueError, "support at sample 1"):
            check_join(road, other - [3.5, 0, 0], q, 1)
        with self.assertRaisesRegex(ValueError, "support at sample 0"):
            check_join(road[:, ::-1], road, q, 0.05)
        with self.assertRaisesRegex(ValueError, "height at sample 0"):
            check_join(road, other, [[1, 1, 3]], 0.05)
        for points, limit in [([], 1), (q, -1), (q, np.nan), ([[0, 0, np.inf]], 1)]:
            with self.assertRaises(ValueError):
                check_join(road, other, points, limit)

    def test_stair_landing(self):
        from build import stair_treads

        line = s.LineString([(0, 0), (2, 0)])
        road = s.box(-4, -4, 0.25, 4)
        steps = list(stair_treads(line, 2.5, 4, road))
        self.assertEqual([r[0] for r in steps], [1, 2, 3])
        for _, center, axis, shape in steps:
            self.assertFalse(road.intersects(shape))
            self.assertAlmostEqual(shape.area, 2.5 * 0.512)
            self.assertTrue(shape.contains(s.Point(center)))
            self.assertAlmostEqual(np.linalg.norm(axis), 1)
        # The full width of the stair reaches a wall off the mapped axis.
        wall = s.box(1.95, 1, 2.05, 2)
        self.assertFalse(line.intersects(wall))
        self.assertTrue(steps[-1][-1].intersects(wall))
        self.assertEqual(len(list(stair_treads(line, 2.5, 4, road.union(wall)))), 2)

    def test_wall_uv(self):
        from checks import check_uv

        wall = np.array([[[0, 0, 0], [1, 0, 0], [1, 0, 0.25]]], dtype=float)
        with self.assertRaisesRegex(ValueError, "collapsed at triangle 0"):
            check_uv(wall, wall[:, :, :2])
        self.assertEqual(check_uv(wall, wall[:, :, [0, 2]]), 1)
        tilted = wall.copy()
        tilted[0, 1:, 1] = 1
        self.assertEqual(check_uv(tilted, tilted[:, :, [1, 2]]), 1)
        for uv in [wall[:, :, :1], np.full((1, 3, 2), np.nan)]:
            with self.assertRaises(ValueError):
                check_uv(wall, uv)

    def test_layers(self):
        deck = np.array([[[0.0, 0.0, 1.0], [6.0, 0.0, 1.6], [0.0, 6.0, 1.0]]])
        soffit = deck[:, ::-1] + [0, 0, 5]
        q = [[1, 1, 1.1], [2, 1, 1.2]]
        self.assertAlmostEqual(check_span(deck, soffit, q, 4.6), 5.0)
        with self.assertRaisesRegex(ValueError, "headroom at sample 0"):
            check_span(deck, np.vstack([soffit, soffit - [0, 0, 1]]), q, 4.6)
        with self.assertRaisesRegex(ValueError, "overhead at sample 1"):
            check_span(deck, soffit - [3.5, 0, 0], q, 4.6)
        with self.assertRaisesRegex(ValueError, "support"):
            check_span(deck[:, ::-1], soffit, q, 4.6)
        with self.assertRaisesRegex(ValueError, "support"):
            check_span(deck + [0, 0, 0.3], soffit, q, 4.6)
        with self.assertRaises(ValueError):
            check_span(deck, soffit, q, float("nan"))

    def test_wheels(self):
        site = Survey(self.save(), True)
        tracks = np.array(wheel_tracks(site, np.zeros(2), np.array([1.0, 0.0])))
        self.assertGreater(len(tracks), 400)
        self.assertEqual(len(tracks) % 2, 0)
        np.testing.assert_allclose(
            np.linalg.norm(tracks[::2, :2] - tracks[1::2, :2], axis=1), 1.6
        )
        np.testing.assert_allclose(tracks[:, 2], site.surface(tracks[:, :2]))

    def test_challenge_starts(self):
        level = self.root / "trial.zip"
        with self.assertRaisesRegex(ValueError, "player route"):
            package(level, "", [])
        actor = {"path": [{"x": 0, "y": 0}]}
        with self.assertRaisesRegex(ValueError, "6 m"):
            package(level, "", [actor, actor])

    def test_invalid_inputs(self):
        self.data["features"].pop(0)
        with self.assertRaisesRegex(ValueError, "boundary"):
            Survey(self.save(), True)
        self.data = example()
        self.data["features"][1]["properties"]["width"] = -2
        with self.assertRaisesRegex(ValueError, "width"):
            self.build("bad")


if __name__ == "__main__":
    unittest.main(verbosity=2)
