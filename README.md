# BeamNG Map Builder

A location-independent Codex skill and local Python builder for BeamNG.drive. Supply your own boundary and geometry or start with a fictional track. The tool produces a level ZIP, a plan preview, a coverage table and collision checks. No geographic dataset, game files or real-world footage are bundled.

## Install the skill

Download the [release ZIP](https://github.com/GiladR1979/beamng-map-builder/releases/latest/download/beamng-map-builder.zip). Extract the `beamng-map-builder` folder into your Codex skills directory. Invoke `$beamng-map-builder` or follow [SKILL.md](SKILL.md) directly. The skill ZIP is for Codex. The generated level ZIP is for the game.

## Try it offline

Use Python 3.11 and uv. The first dependency install can need internet. From the skill directory in PowerShell, choose a new output folder.

```powershell
uv venv --python 3.11 .venv
$python = ".venv/Scripts/python.exe"
uv pip install --python $python -r scripts/requirements.txt
& $python scripts/smoke.py
& $python scripts/build.py --demo --output "$HOME/MapWork/demo-01"
```

The fictional demo includes a four-approach junction with timed signals, a raised surface, crossing paint, buildings, paths, stairs, play equipment and two timed routes. The geometry tests run without starting BeamNG.drive.

The report counts road, wheel and hump samples separately. Wheel samples cover the spawn and both sides of every timed route. For custom bridges and underpasses, see [terrain and crossings](references/terrain.md) for a separate clearance test. The demo builder creates a single ground surface.

## Add a driving challenge

Use `--challenge` to generate **Clean Drive** alongside the same standalone level.

```powershell
& $python scripts/build.py --demo --challenge --output "$HOME/MapWork/demo-02"
```

Follow the generated `INSTALL.txt`. Install `local_drive.zip` alone for the map. Add `local_drive_challenge.zip` for a **Start drive / Free roam** choice. The first route guides the player, and later routes provide timed traffic. A close pass costs points. Damage ends the drive. Both ZIPs have SHA-256 checksums.

See [Signals and driving challenges](references/driving.md) to design a junction, make your own drive or test a paired release. The challenge is an experimental Lua mod. Its traffic follows timed paths and can cross a red light.

You can specify an expected signal approach count, give a stock city bus a short line code and schedule boarding stops. The challenge tries to restore lost traffic at clear, distant starts. Test the fleet in the game before publishing.

## Build from your own data

Prepare a GeoJSON file following [the input contract](references/input.md). Include a boundary and one or more drivable lines. Specify widths and elevations where possible. Use `--local` for XY coordinates in metres. Otherwise the input is WGS84 longitude and latitude. Use `--side left` for left-hand traffic. Pick a neutral level key.

```powershell
& $python scripts/build.py --input "$HOME/MapWork/source.geojson" --key trial_map --output "$HOME/MapWork/build-01"
```

Review `report.json`, `inventory.csv` and `coverage.csv`. Copy only the generated `trial_map.zip` into the active game user folder's mods directory. The offline builder works without an installed game. Driving requires BeamNG.drive and its stock assets.

## What is verified

The offline checks exercise repeatable builds, clipping, projection, output privacy, signal bindings, challenge packaging and probes against the exported road mesh. They do not validate a running game or real-world completeness. The experimental [Windows test and recording workflow](references/verification.md) only loads the map. Test the optional menu and challenge separately in BeamNG.drive. Keep the window guard enabled and avoid launching while a display must stay uninterrupted.

For larger or more detailed reconstructions, start with [the survey guide](references/survey.md). The generator provides basic exterior meshes and a single ground surface. It does not automatically survey a place, reconstruct overpasses or produce photographic facades. All real data stays in a separate workspace by design.
