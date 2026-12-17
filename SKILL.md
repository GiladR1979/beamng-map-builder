---
name: beamng-map-builder
description: Build, extend and test BeamNG.drive maps from private local data. Use for road geometry, markings, raised humps, timed traffic lights, buildings, paths, stairs, play spaces, survey audits, traffic footage and optional scored driving challenges with a free roam menu.
---

# Build a local BeamNG.drive map

Keep the reusable skill independent of the location. Work in a private folder outside the checkout. Use neutral identifiers. Never copy a previous project's geometry, labels, photos, routes, history, service queries or metadata into the toolkit. A map can identify a place even after labels are removed. Treat a request to publish the skill separately from permission to share a map or media.

## Choose the input

- For a practice run, use the procedural demo. It has no geographic anchor.
- For a real project, use the boundary and sources supplied or authorized for this task. Inspect available local files before requesting missing input. If no geographic scope is available, obtain it privately. Do not guess a default.
- Read [the survey guide](references/survey.md) and [the input contract](references/input.md). Convert current mapping and field evidence into one GeoJSON FeatureCollection. Keep provenance, rights, date, scale, confidence, units and unresolved discrepancies in the private workspace.
- Inspect approach roads, divided carriageways, edge crossings and non-drivable parts throughout the boundary. Record visible, inferred and unreviewed items separately. Report unavailable camera coverage and blocked views.

## Generate and inspect

For large levels, use the [scenery streaming checks](references/verification.md#scenery-streaming) before changing how visual detail loads. Keep driving surfaces and collision data available throughout the level.

For a split beside a bridge, test [every branch](references/terrain.md#forks-beside-a-bridge-or-ramp) against independent endpoints. Check [shelves and paired stops](references/terrain.md#shelves-and-paired-stops) when a lower road shares the same alignment.

For [sloping merges](references/terrain.md#sloping-merges), verify the inside wheel grade, crossing edges and shared navigation endpoint on every lane.

On divided streets, verify [both kerbs and the space between them](references/terrain.md#divided-streets-and-parked-cars). Recheck the exported driving lane and all lamp bases after placing parking rows, including empty spaces.

For street-facing details, check [balcony undersides and canopies](references/verification.md#balcony-undersides-and-canopies) against the exported ground and entrances before packing.

Follow [the build instructions](README.md). Run [the builder](scripts/build.py) from the skill root. Prefer full rebuilds in fresh output directories. Choose a unique neutral level key and the correct traffic side. Keep the original inputs and previous working ZIP until the revision is checked.

1. Confirm the coordinate system, scale, vertical datum and elevation samples before adding props. Split larger source areas into sections. Read [terrain and crossings](references/terrain.md) for slopes, stacked roads, rail, retaining walls and mesh repairs. The generator models a single ground surface. Model grade separation separately. Check [approach edges](references/terrain.md#approach-edges) and both wheel tracks at short intervals, including the first turn beyond a portal. Check [clearance across the full tunnel](references/terrain.md#check-the-full-tunnel-width) between crossing points. Check [continuous cover](references/terrain.md#continuous-roof-coverage) over the entire surveyed footprint, including [rail crossings](references/verification.md#rail-crossings-above-road-cuts). At a [lane merge](references/terrain.md#joining-two-lanes-underground), check every collision layer and any walls crossing the roadway. Check [sloped joins and low openings](references/terrain.md#sloped-joins-and-low-openings) against an independent design. Check [stop access and parking](references/terrain.md#stops-and-parallel-parking) at the correct road level. Reconcile narrow multilane sections with the measured pavement. Check [steps and landings](references/verification.md#steps-and-landings) from both ends.
2. Compare the road union, paths, building footprints and entry heights with evidence. Check [sidewalk heights](references/terrain.md#paving-on-slopes) at corners and centres. Review [junction references and industrial footprints](references/survey.md#junction-references-and-industrial-footprints). A traffic recording needs independently drawn lane paths. Keep access clear around steps, gaps in barriers and play spaces.
3. Specify observed paint explicitly. Check lane count, direction, divided sections, curbs, stop lines, crossings and parking. For [off-street parking](references/survey.md#off-street-parking), verify the lot use and row direction. Test the full parked vehicle footprint and each tyre contact. Verify a raised feature from more than a painted line. The builder changes the asphalt collision mesh and checks its profile in each direction. Label estimated heights and lengths. Check [bus stop equipment](references/survey.md#bus-stop-equipment) on each side of the road. A bench can stand without a roof. Reconcile [duplicate stop signs](references/survey.md#duplicate-stop-signs) across surveys. Inspect [bridge supports](references/verification.md#bridge-support-profiles) from the lower routes.
4. For signals or a playable drive, read [the driving guide](references/driving.md). Count the controlled approaches and verify lights from every inbound lane. Only add `--challenge` when a scripted mod is wanted. Plan the player's route first and stage each other vehicle independently. Verify bus stops and direction, then test traffic recovery, damage, penalties and free roam.
5. Read the generated inventory, coverage table, issue list and hash. Resolve omissions or record their reasons. Add bespoke materials, vegetation, furniture and facades only when supported. The generated structures are schematic. They do not prove visual fidelity.
6. Use [the verification workflow](references/verification.md). Verify [textures on first load](references/verification.md#first-load-texture-check) and compare fresh game pictures with evidence during authorized work. Never label a diagram or an old capture as a screenshot of the current revision. Check [arched bridges](references/verification.md#arched-bridges) from both levels. Test driving, stopping and clearance independently of the archive checks.
7. For a recording, inspect the whole route and every traffic encounter. Flag damage by actor, dropped frames, abrupt position jumps, strange camera moves and any unverified endpoint. Distinguish scripted traffic and synthesized sound from runtime behavior.

## Deliver

When installation is requested, install the verified level ZIP and only the requested companion mod. Preserve a different existing file before replacing it. Keep the game installation read-only. For an authorized handoff include installation instructions and hashes for the same build. Match the requested visibility, check access and compare the actual downloads with the tested copies. State what was tested.

For public releases, start a fresh source tree with only the shared code, instructions and procedural tests. Check the complete file list, commit history, tags, release archives, binary metadata and public links. Keep local inputs, generated levels, captures, work logs, profiles, graph indexes, access tokens and private links out. Do not reuse a repository that has carried private data.
