"""Batched COLLADA export. Local XY in metres, Z up, UV origin lower left."""

import hashlib
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely as s
from checks import check_uv

art = None
files = []
prefix = ""


def setup(folder, key):
    global art, prefix
    files.clear()
    art = Path(folder)
    art.mkdir(exist_ok=True, parents=True)
    prefix = key + "_"


def triangulate(poly, step=None, phase=(0.0, 0.0)):
    if step:
        # A grid through the origin can put an entire straight wheel path
        # on cell seams. Offset the grid without moving the road or tests.
        dx, dy = np.asarray(phase) * step
        a, b, c, d = np.asarray(poly.bounds) - [dx, dy, dx, dy]
        y, x = np.mgrid[
            int(b // step) : int(d // step) + 1, int(a // step) : int(c // step) + 1
        ]
        x, y = x.ravel(), y.ravel()
        cells = s.box(
            x * step + dx, y * step + dy, (x + 1) * step + dx, (y + 1) * step + dy
        )
        s.prepare(poly)
        chunks = s.intersection(cells[s.intersects(poly, cells)], poly)
    else:
        chunks = poly
    triangles = s.get_parts(s.constrained_delaunay_triangles(chunks))
    xy = s.get_coordinates(triangles).reshape(-1, 4, 2)[:, :3].copy()
    # GEOS returns clockwise or counterclockwise triangles.
    u, v = xy[:, 1] - xy[:, 0], xy[:, 2] - xy[:, 0]
    det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    xy[det < 0] = xy[det < 0, ::-1]
    return xy[abs(det) > 1e-6]


class Mesh:
    def __init__(self, name, solid=True):
        self.name = name
        self.solid = solid
        self.parts = defaultdict(list)

    def triangles(self, m, xyz, uv):
        self.parts[m].append(
            (np.asarray(xyz).reshape(-1, 3, 3), np.asarray(uv).reshape(-1, 3, 2))
        )

    def quad(self, m, a, b, c, d, uv=None):
        if uv is None:
            uv = ((0, 0), (1, 0), (1, 1), (0, 1))
        self.triangles(
            m, [a, b, c, a, c, d], [uv[0], uv[1], uv[2], uv[0], uv[2], uv[3]]
        )

    def slab(self, m, p, z, w, d, h, u=(1, 0)):
        x, y = p
        a, b = u[0] * w / 2, u[1] * w / 2
        c, e = -u[1] * d / 2, u[0] * d / 2
        q = [
            (x - a - c, y - b - e),
            (x + a - c, y + b - e),
            (x + a + c, y + b + e),
            (x - a + c, y - b + e),
        ]
        low = [(*t, z) for t in q]
        high = [(*t, z + h) for t in q]
        coords = np.array(low + high)
        self.triangles(m, coords[BOX], BOX_UV)

    def face(self, m, a, b, z1, z2, uv=None):
        self.quad(m, (*a, z1), (*b, z1), (*b, z2), (*a, z2), uv)

    def surface(self, m, poly, z, scale=4, step=None):
        q = triangulate(poly, step)
        xy = q.reshape(-1, 2)
        h = z(xy) if callable(z) else np.full(len(xy), z)
        self.triangles(m, np.column_stack((xy, h)), xy / scale)

    def save(self):
        # Keep each node below the engine's 16-bit vertex index limit.
        batch = []
        count = total = 0
        index = 0
        for m, parts in self.parts.items():
            a, b = [np.concatenate(col) for col in zip(*parts)]
            for start in range(0, len(a), 17500):
                xyz = a[start : start + 17500]
                uv = b[start : start + 17500]
                if count + len(xyz) > 19000:
                    export(self.name, index, batch, self.solid)
                    batch = []
                    index += 1
                    count = 0
                batch.append((prefix + m, xyz, uv))
                count += len(xyz)
                total += len(xyz)
        if batch:
            export(self.name, index, batch, self.solid)
        print(self.name, total, "triangles", index + 1, "chunks", flush=True)
        self.parts.clear()


BOX = np.array(
    [[i, j, j + 4, i, j + 4, i + 4] for i, j in [(0, 1), (1, 2), (2, 3), (3, 0)]]
    + [[4, 5, 6, 4, 6, 7], [3, 2, 1, 3, 1, 0]]
)
BOX_UV = np.tile([[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]], (6, 1))


def export(name, index, batch, solid):
    path = art / f"{name}_{index:02}.dae"
    a = np.concatenate([v for _, v, _ in batch]).round(4)
    uv = np.concatenate([u for _, _, u in batch])
    normals = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    lens = np.linalg.norm(normals, axis=1)
    norms = normals / np.maximum(1e-10, lens[:, None])
    valid = lens > 1e-7
    try:
        check_uv(a, uv)
    except ValueError as exc:
        raise ValueError(f"{name} batch {index}: {exc}") from exc
    mid = ((a.min(axis=(0, 1)) + a.max(axis=(0, 1))) / 2).round(1)
    if name == "road":
        # Adjacent collision chunks must use exactly the same floating point frame.
        mid = np.zeros(3)
    # One position/normal/UV index per corner, deduplicated within this chunk.
    keys = np.column_stack(
        [
            (a - mid).reshape(-1, 3),
            np.repeat(norms.round(4), 3, axis=0),
            uv.reshape(-1, 2).round(5),
        ]
    )
    keys, ix = np.unique(keys, axis=0, return_inverse=True)
    ix = ix.reshape(-1, 3)
    names = list(dict.fromkeys(k for k, _, _ in batch))
    with path.open("w", encoding="ascii") as stream:

        def put(x):
            stream.write(x + "\n")

        put(
            '<?xml version="1.0" encoding="utf-8"?><COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">'
        )
        put(
            '<asset><created>1980-01-01T00:00:00Z</created><modified>1980-01-01T00:00:00Z</modified><unit meter="1" name="meter"/><up_axis>Z_UP</up_axis></asset><library_effects>'
        )
        for k in names:
            put(
                f'<effect id="{k}-fx"><profile_COMMON><technique sid="common"><lambert><diffuse><color>0.7 0.7 0.7 1</color></diffuse></lambert></technique></profile_COMMON></effect>'
            )
        put("</library_effects><library_materials>")
        for k in names:
            put(
                f'<material id="{k}-mat" name="{k}"><instance_effect url="#{k}-fx"/></material>'
            )
        put(
            '</library_materials><library_geometries><geometry id="block-mesh" name="block"><mesh>'
        )
        for key, col, fields, fmt in [
            ("pos", 0, "XYZ", "%.4f"),
            ("norm", 3, "XYZ", "%.4f"),
            ("uv", 6, "ST", "%.5f"),
        ]:
            arr = keys[:, col : col + len(fields)]
            put(f'<source id="{key}"><float_array id="{key}-a" count="{arr.size}">')
            put(" ".join(map(fmt.__mod__, arr.ravel())))
            put(
                f'</float_array><technique_common><accessor source="#{key}-a" count="{len(keys)}" stride="{len(fields)}">'
            )
            for f in fields:
                put(f'<param name="{f}" type="float"/>')
            put("</accessor></technique_common></source>")
        put(
            '<vertices id="verts"><input semantic="POSITION" source="#pos"/></vertices>'
        )
        i = 0
        for k, v, _ in batch:
            ids = ix[i : i + len(v)][valid[i : i + len(v)]]
            i += len(v)
            if not len(ids):
                continue
            put(
                f'<triangles material="{k}-sym" count="{len(ids)}"><input semantic="VERTEX" source="#verts" offset="0"/><input semantic="NORMAL" source="#norm" offset="1"/><input semantic="TEXCOORD" source="#uv" offset="2" set="0"/><p>'
            )
            put(" ".join(f"{n} {n} {n}" for n in ids.ravel()))
            put("</p></triangles>")
        put(
            '</mesh></geometry></library_geometries><library_visual_scenes><visual_scene id="Scene" name="Scene"><node id="block1" name="block1" type="NODE"><instance_geometry url="#block-mesh"><bind_material><technique_common>'
        )
        for k in names:
            put(f'<instance_material symbol="{k}-sym" target="#{k}-mat"/>')
        put(
            '</technique_common></bind_material></instance_geometry></node></visual_scene></library_visual_scenes><scene><instance_visual_scene url="#Scene"/></scene></COLLADA>'
        )
    # BeamNG caches the compiled shape by path. A reproducible ZIP has fixed dates.
    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    path = path.replace(path.with_stem(path.stem + "_" + digest))
    files.append((path.name, mid.tolist(), solid, names))
