"""Offline regression suite using only generated geometry and temporary files."""

import hashlib
import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import shapely as s
from build import main
from survey import Survey, example


class Checks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = example()

    def save(self):
        path = self.root / "input.geojson"
        path.write_text(json.dumps(self.data))
        return path

    def build(self, tag, local=True, side="right"):
        dest = self.root / tag
        main(
            Namespace(
                input=self.save(), output=dest, local=local, side=side, key="trial"
            )
        )
        result = json.loads((dest / "report.json").read_bytes())
        mod = dest / "trial.zip"
        self.assertEqual(result["sha256"], hashlib.sha256(mod.read_bytes()).hexdigest())
        self.assertTrue(result["road_checks"] > 10)
        return dest, result

    def test_replay_and_minimization(self):
        for f in self.data["features"]:
            f["properties"]["name"] = "DO_NOT_EXPORT"
        dest, a = self.build("first")
        self.assertEqual(a["hump_checks"], 14)
        with ZipFile(dest / "trial.zip") as z:
            for item in z.namelist():
                self.assertNotIn(b"DO_NOT_EXPORT", z.read(item))
                self.assertNotIn(Path(item).suffix, (".lua", ".csv", ".ps1", ".log"))
        for f in dest.iterdir():
            if f.is_file():
                self.assertNotIn(b"DO_NOT_EXPORT", f.read_bytes())
        self.assertEqual(a, self.build("second")[1])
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
