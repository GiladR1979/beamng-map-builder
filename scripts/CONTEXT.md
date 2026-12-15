# Builder and test tools

## Inputs
Follow [the input contract](../references/input.md) and use [the pinned packages](requirements.txt).

## Process
[Survey](survey.py) normalizes geometry. [Build](build.py), [mesh](mesh.py) and [scene](scene.py) generate the level. [Checks](checks.py) measures the exported road and prepares timed routes.

## Outputs
The new private folder contains a level ZIP, source meshes, reports and an optional test configuration. The [runner](test.ps1) copies the [test extension](mapPreview.lua) only to an isolated profile. The [encoder](film.py) produces an optional video.

## Checks
Run [the offline regression suite](smoke.py). Follow [the runtime guide](../references/verification.md) when an actual launch is authorized.
