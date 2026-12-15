"""Package only validated route samples and the level-scoped challenge extension."""

import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def package(level, digest, cars):
    if not cars:
        raise ValueError("--challenge needs a player route")
    for i, car in enumerate(cars):
        a = car["path"][0]
        for other in cars[:i]:
            b = other["path"][0]
            gap = 16 if "line" in car or "line" in other else 6
            if (a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2 < gap**2:
                raise ValueError(f"Separate challenge starts by at least {gap} m")
    key = level.stem
    module = "mapRun" + hashlib.sha256(key.encode()).hexdigest()[:12]
    root = f"scripts/{module}"
    boot = (
        f'setExtensionUnloadMode("{module}", "manual")\nextensions.load("{module}")\n'
    )
    files = {
        f"{root}/modScript.lua": boot,
        f"{root}/routes.json": json.dumps(cars, allow_nan=False, separators=(",", ":")),
    }
    for suffix, path in [
        (".lua", f"lua/ge/extensions/{module}.lua"),
        (".js", f"{root}/menu.js"),
    ]:
        source = Path(__file__).with_suffix(suffix).read_text(encoding="utf8")
        files[path] = source.replace("__MODULE__", module).replace("__LEVEL__", key)
    mod = level.with_name(key + "_challenge.zip")
    with ZipFile(mod, "x") as archive:
        for name, body in files.items():
            archive.writestr(ZipInfo(name), body.encode(), compress_type=ZIP_DEFLATED)
    checksum = hashlib.sha256(mod.read_bytes()).hexdigest()
    instructions = f"""Clean Drive

1. Close BeamNG.drive. Open the active user folder from the launcher.
2. Back up older copies of these mods outside the mods folder.
3. Copy {level.name} into mods for the level. Leave the ZIP intact.
4. For the optional game, also copy {mod.name} into mods. Enable both mods.
5. In Freeroam, load {key.replace("_", " ").title()}. Choose Start drive or Free roam.
   Follow the guide through each checkpoint. Keep the car undamaged.
   Use a fresh vehicle for a retry. Reload the level to bring the menu back.

To uninstall, remove the corresponding ZIP files with the game closed.
Requires BeamNG.drive and its stock vehicles. Review scripted mods before enabling them.

SHA-256
{digest}  {level.name}
{checksum}  {mod.name}
"""
    (level.parent / "INSTALL.txt").write_text(instructions, encoding="utf8")
    print("Built", mod.name, checksum)
    return {"file": mod.name, "sha256": checksum, "traffic": len(cars) - 1}
