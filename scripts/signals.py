"""Generate paired native signal phases from explicit stop approaches."""

import json
from itertools import pairwise

import mesh
import numpy as np
import scene
import shapely as s
from PIL import Image
from survey import left, point

COLORS = [(1, 0.015, 0.01), (1, 0.52, 0.01), (0.015, 1, 0.06)]
STATES = [("redYellow", 1), ("green", 12), ("yellow", 3), ("red", 2)]


def palette():
    scene.material("case", (0.025, 0.03, 0.035))
    for i, color in enumerate(COLORS):
        name = f"lamp{i}"
        mask = name + ".data.png"
        rgb = tuple(255 if i == j else 0 for j in range(3))
        Image.new("RGB", (16, 16), rgb).save(mesh.art / mask)
        scene.material(name, color, emissive=True)
        scene.materials[scene.prefix + name]["Stages"][0].update(
            colorPaletteMap=f"/levels/{scene.level}/art/shapes/{mask}",
            instanceDiffuse=True,
            instanceEmissive=True,
            emissive=True,
            emissiveFactor=[*color, 1],
            emissiveIntensityNits=3200,
        )


def head(support, index, pole, u, z):
    support.slab("trim", pole, z - 0.4, 0.13, 0.13, 3.3, u)
    support.slab("case", pole, z + 2.6, 0.26, 0.54, 1.36, u)
    # One independently addressable, non-colliding shape per approach.
    lenses = mesh.Mesh(f"lenses{index}", False)
    front = pole - 0.14 * u
    for i in range(3):
        h = z + 3.70 - i * 0.42
        support.slab("case", pole - 0.23 * u, h + 0.165, 0.23, 0.4, 0.03, u)
        ring = [
            [*(front - left(u) * 0.15 * np.cos(a)), h + 0.15 * np.sin(a)]
            for a in np.linspace(0, 2 * np.pi, 21)
        ]
        for a, b in pairwise(ring):
            lenses.triangles(f"lamp{i}", [[*front, h], a, b], [(0, 0), (1, 0), (0, 1)])
    lenses.save()
    return mesh.files[-1][0]


def approaches(site, roads, pavement):
    groups = {}
    counts = {}
    occupied = []
    for stop, p in site.of("signal"):
        junction, phase, direction = (
            p.get(k) for k in ("junction", "phase", "direction")
        )
        if (
            any(type(x) is not int for x in (junction, phase, direction))
            or junction < 1
            or phase not in (1, 2)
            or direction not in (-1, 1)
        ):
            raise ValueError(
                "Signal needs integer junction, phase 1 or 2 and direction 1 or -1"
            )
        nearby = [(line, w) for line, w, _ in roads if line.distance(stop) <= 0.5]
        if "expectedApproaches" in p:
            count = p["expectedApproaches"]
            if (
                type(count) is not int
                or count < 2
                or counts.setdefault(junction, count) != count
            ):
                raise ValueError("Inconsistent signal approach count")
        if len(nearby) != 1:
            raise ValueError(
                "Place a signal within 0.5 m of exactly one road centerline"
            )
        line, width = nearby[0]
        center, u = point(line, line.project(stop))
        u *= direction
        side = site.side * left(u)
        lane = center + side * width / 4
        pole = center + side * (width / 2 + 0.65)
        base = s.Point(pole).buffer(0.4)
        if (
            not site.area.covers(base)
            or pavement.intersects(base)
            or any(base.intersects(g) for g in occupied)
            or any(base.intersects(g) for g, _ in site.of("building"))
        ):
            raise ValueError("Signal pole needs clear space outside the pavement")
        occupied.append(base)
        groups.setdefault(junction, []).append((phase, lane, pole, u))
    if any({r[0] for r in rows} != {1, 2} for rows in groups.values()):
        raise ValueError("Each junction must have both signal phases")
    for key, expected in counts.items():
        if len(groups[key]) != expected:
            raise ValueError("Signal approach count differs from the survey")
        for i, (phase, _, _, u) in enumerate(groups[key]):
            if any(
                a == phase and np.dot(u, v) > 0.95 for a, _, _, v in groups[key][:i]
            ):
                raise ValueError("Check for a duplicate inbound direction in one phase")
    return groups.values()


def build(site, roads, pavement):
    groups = approaches(site, roads, pavement)
    if not groups:
        return {}
    palette()
    support = mesh.Mesh("supports")
    instances, controllers, sequences = [], [], []
    bindings = {}
    # Renumber input groups and allocate unique IDs across all three tables.
    for rows in groups:
        sid = 1 + len(instances) + len(controllers) + len(sequences)
        group = f"junction{sid}"
        phases = []
        for cid in (sid + 1, sid + 2):
            states = [{"state": k + "TrafficLight", "duration": t} for k, t in STATES]
            controllers.append(
                {
                    "id": cid,
                    "name": f"cycle{cid}",
                    "type": "lightsBasicEU",
                    "defaultIndex": 4,
                    "isSimple": False,
                    "states": states,
                }
            )
            phases.append(
                {
                    "controllerIds": [cid],
                    "autoReset": True,
                    "totalDuration": sum(t for _, t in STATES),
                }
            )
        sequences.append(
            {
                "id": sid,
                "name": group,
                "startTime": 0,
                "ignoreTimer": False,
                "startDisabled": False,
                "phases": phases,
            }
        )
        for index, (phase, lane, pole, u) in enumerate(rows, sid + 3):
            name = f"approach{index}"
            instances.append(
                {
                    "id": index,
                    "name": name,
                    "group": group,
                    "controllerId": sid + phase,
                    "sequenceId": sid,
                    "startDisabled": False,
                    "dir": [*u, 0],
                    "pos": [*lane, site.surface(lane)[0]],
                }
            )
            shape = head(support, index, pole, u, site.surface(pole)[0])
            bindings[shape] = name
    support.save()
    config = {
        "instances": instances,
        "controllers": controllers,
        "sequences": sequences,
    }
    (scene.root / "signals.json").write_text(json.dumps(config, allow_nan=False))
    return bindings
