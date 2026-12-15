"""Generate a level using references to stock materials and local meshes."""

import json
import uuid
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import mesh
import shapely as s
from PIL import Image, ImageDraw

materials = {}
prefix = level = ""
root = None


def material(name, color=(1, 1, 1), base=None, ground="Concrete", rough=0.86, **extra):
    key = prefix + name
    st = {"baseColorFactor": [*color, 1], "roughnessFactor": rough, "metallicFactor": 0}
    if base:
        if base.startswith("/"):
            st["baseColorMap"] = base
        else:
            path = "/assets/materials/" + base
            st.update(
                baseColorMap=path + "_b.color.png",
                normalMap=path + "_nm.normal.png",
                roughnessMap=path + "_r.data.png",
            )
    materials[key] = {
        "class": "Material",
        "name": key,
        "mapTo": key,
        "Stages": [st, {}, {}, {}],
        "groundType": ground,
        "version": 1.5,
        **extra,
    }


def obj(kind, name=None, **kw):
    d = {"class": kind}
    if name:
        d["name"] = name
    return d | kw


def group(path, objects):
    folder = root / "main" / path
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / "items.level.json").open("w") as dest:
        for i, o in enumerate(objects):
            if path:
                o["__parent"] = folder.name
            o["persistentId"] = str(
                uuid.uuid5(uuid.NAMESPACE_URL, f"{level}/{path}/{i}")
            )
            dest.write(json.dumps(o, separators=(",", ":")) + "\n")


def rot(u):
    x, y = map(float, u)
    return [x, y, 0, -y, x, 0, 0, 0, 1]


def world():
    sky = obj(
        "ScatterSky",
        "sunsky",
        azimuth=236,
        elevation=38,
        skyBrightness=40,
        flareType="BNG_SunFlare_3",
        flareScale=2,
        mieScattering=0.00041,
        enableFogFallBack=False,
        sunScale=[1, 0.91, 0.8, 1],
        ambientScale=[1, 0.935, 0.86, 1],
        colorize=[0.22, 0.35, 0.61, 1],
        nightCubemap="nightCubemap",
        useNightCubemap=True,
        moonMat="Moon_Glow_Mat",
    )
    for k, kind in [
        ("ambientScale", "ambient"),
        ("sunScale", "sunscale"),
        ("colorize", "colorize"),
        ("night", "ambient"),
        ("fogScale", "fog"),
        ("nightFog", "fog"),
    ]:
        sky[k + "GradientFile"] = "art/sky_gradients/default/gradient_" + kind + ".png"
    return [
        obj(
            "LevelInfo",
            "theLevelInfo",
            gravity=-9.81,
            fogDensity=0.00037,
            visibleDistance=5600,
            fogAtmosphereHeight=850,
            fogColor=[0.73, 0.806, 0.9, 1],
            globalEnviromentMap="BNG_Sky_02_cubemap",
        ),
        sky,
        obj("TimeOfDay", "tod", startTime=0.132, time=0.132, axisTilt=-17, play=False),
    ]


def palette():
    material(
        "asphalt", (0.48, 0.49, 0.51), "terrain/asphalt/asphalt/t_asphalt", "Asphalt"
    )
    material(
        "soil",
        (0.69, 0.74, 0.56),
        "terrain/rock/terrain_dirt_rocky/t_dirt_rocky",
        "Dirt",
    )
    material("paving", (0.8, 0.75, 0.69), "tileable/concrete/sidewalk1/t_sidewalk1")
    material("dirt", (0.47, 0.32, 0.22), ground="Dirt")
    for key, color in {
        "ivory": (0.83, 0.82, 0.76),
        "amber": (0.91, 0.58, 0.09),
        "wall": (0.58, 0.51, 0.42),
        "pane": (0.055, 0.11, 0.16),
        "trim": (0.26, 0.27, 0.27),
        "leaf": (0.11, 0.24, 0.07),
        "bark": (0.24, 0.14, 0.07),
        "teal": (0.025, 0.40, 0.39),
    }.items():
        material(key, color)


def start(folder, key):
    global root, prefix, level
    level = key
    root = folder / "levels" / key
    prefix = key + "_"
    materials.clear()
    mesh.setup(root / "art/shapes", key)
    palette()


def plan(area, roads, spawn):
    im = Image.new("RGB", (1280, 720), "#123039")
    draw = ImageDraw.Draw(im)
    a, b, c, d = area.bounds
    scale = min(1150 / (c - a), 595 / (d - b))

    def px(x, y):
        return 640 + (x - (a + c) / 2) * scale, 360 - (y - (b + d) / 2) * scale

    for shape, fill, bg in [
        (area, "#266053", "#123039"),
        (roads, "#f7eed5", "#266053"),
    ]:
        for poly in s.get_parts(shape):
            if poly.geom_type != "Polygon":
                continue
            draw.polygon([px(x, y) for x, y in poly.exterior.coords], fill=fill)
            for ring in poly.interiors:
                draw.polygon([px(x, y) for x, y in ring.coords], fill=bg)
    x, y = px(*spawn[:2])
    draw.ellipse(
        (x - 10, y - 10, x + 10, y + 10), fill="#ff7654", outline="#ffffff", width=2
    )
    im.save(root / "preview.jpg", quality=94)


def finish(folder, area, roads, spawn, axis, nav, bindings):
    plan(area, roads, spawn)
    groups = {
        "Environment": world(),
        "Geometry": [],
        "Navigation": nav,
        "PlayerDropPoints": [
            obj(
                "SpawnSphere",
                "start",
                position=spawn,
                rotationMatrix=rot([-axis[1], axis[0]]),
                radius=1,
                dataBlock="SpawnSphereMarker",
            )
        ],
    }
    for name, mid, solid, names in mesh.files:
        if not set(names) <= materials.keys():
            raise ValueError("Unresolved mesh material")
        collision = "Visible Mesh Final" if solid else "None"
        groups["Geometry"].append(
            obj(
                "TSStatic",
                shapeName=f"/levels/{level}/art/shapes/{name}",
                position=mid,
                collisionType=collision,
                decalType=collision,
            )
        )
        if name in bindings:
            groups["Geometry"][-1].update(
                signalInstance=bindings[name],
                dynamic=True,
                useInstanceRenderData=True,
                annotation="TRAFFIC_SIGNALS",
                instanceColor=[1, 1, 1, 1],
                instanceColor1=[0, 0, 0, 1],
                instanceColor2=[0, 0, 0, 1],
            )
    group("", [obj("SimGroup", "MissionGroup")])
    group("MissionGroup", [obj("SimGroup", g) for g in groups])
    for g, items in groups.items():
        group("MissionGroup/" + g, items)
    (mesh.art / "main.materials.json").write_text(json.dumps(materials, indent=2))
    a, b, c, d = area.bounds
    info = {
        "title": level.replace("_", " ").title(),
        "authors": "Local builder",
        "size": [round(c - a), round(d - b)],
        "description": "Generated from local geometry.",
        "suitablefor": "Free roam",
        "previews": ["preview.jpg"],
        "defaultSpawnPointName": "start",
        "spawnPoints": [
            {"name": "Start", "objectname": "start", "preview": "preview.jpg"}
        ],
        "supportsTraffic": False,
        "supportsTimeOfDay": True,
    }
    (root / "info.json").write_text(json.dumps(info, indent=2))
    archive = folder / (level + ".zip")
    with ZipFile(archive, "x") as z:
        for p in sorted(root.rglob("*")):
            if p.is_file():
                entry = ZipInfo(p.relative_to(folder).as_posix())
                z.writestr(
                    entry, p.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=4
                )
    return archive
