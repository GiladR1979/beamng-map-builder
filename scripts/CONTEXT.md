# Builder and test tools

## Inputs
Follow [the input contract](../references/input.md) and use [the pinned packages](requirements.txt).

## Process
[Survey](survey.py) normalizes geometry. [Build](build.py), [mesh](mesh.py) and [scene](scene.py) generate the level. [Checks](checks.py) measures the exported road and prepares timed routes.

[Signals](signals.py) binds dynamic heads to native controllers. The optional [packager](challenge.py) combines checked routes with the [level extension](challenge.lua) and [menu](challenge.js). Follow the [driving guide](../references/driving.md) for play tests.

## Outputs
The new private folder contains a level ZIP, source meshes, reports and a test configuration. Challenge builds add a companion ZIP and installation instructions. The [runner](test.ps1) copies the [test extension](mapPreview.lua) only to an isolated profile. The [encoder](film.py) produces an optional video.

## Checks
Run [the offline regression suite](smoke.py). Use the optional [clearance check](../references/terrain.md) with private exported geometry for multi-level structures. Follow [the runtime guide](../references/verification.md) when an actual launch is authorized.
