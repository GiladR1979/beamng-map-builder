# Signals and driving challenges

Use the [input contract](input.md) for geometry. Keep route names, evidence, coordinates and gameplay notes in the private project. The demo uses only an invented junction in local metres.

## Control a junction

Add one `kind=signal` Point **on the road centerline at each inbound stopping position**. Put the point within 0.5 m of exactly one centerline, before the intersection. The builder derives the lane and roadside pole from the width and traffic side. A point at the center of the intersection is ambiguous.

| Integer property | Meaning |
| --- | --- |
| `junction` | A positive number shared by the approaches to this intersection. The export assigns fresh IDs. |
| `phase` | 1 or 2. Approaches that can move together share a phase. Each junction needs both. |
| `direction` | 1 for travel along the ordered road vertices, -1 for travel against them. |

For a simple four-way crossing, pair opposing approaches on one road in phase 1 and the other two in phase 2. Add only observed signalized approaches. Leave yield-controlled exits unsignaled. Review the individual stop positions, sight lines, pole clearances and lens direction from both travel directions.

The map contains native `signals.json` controllers, sequences and switchable lens meshes. Each phase defaults to 1 second red with amber, 12 green, 3 amber and 2 red. These are example timings. Confirm a full cycle in the game. For dedicated turn phases, pedestrian signals, multi-lane placement or nonstandard cycles, customize the private project and verify each conflict separately. The builder does not infer right of way or certify a real signal plan.

## Design a drive

1. Draw the player lane as the **first** `route`. Start on a straight section with room for the selected car. The start and destination are the first and last points. Keep the full line inside the boundary and its 1.05 m buffer on pavement. Use a simple continuous line at least 16 m long.
2. Draw each scripted vehicle on its own subsequent route. Set `speed` in m/s and `delay` in seconds. Starts must be at least 6 m apart. The delay controls departure, so allow room for waiting cars. Scripted traffic follows paths independently of the signal cycle. Check approach timing at several player speeds.
3. Add `--challenge` to the [build command](../README.md). Read the report and resolve geometry issues. Retain the matched map ZIP, companion ZIP and `INSTALL.txt`. Never distribute the test profile or source survey as part of a playable download.
4. Load the level in Freeroam with both mods enabled. Choose **Start drive** with an undamaged vehicle. Follow the direction and distance display through the checkpoints. Start with 1,000 points. Passing within 3 m of a scripted vehicle's reference point costs 100 once per vehicle. Any reported player damage ends the run, including at the finish. Reset the car before retrying. **Free roam** dismisses the menu for the session. Reload the level to choose again.

## Extend a private scenario

Keep custom events outside the shared skill. Use distances along the selected lane and relative positions. For each event record its trigger, one-time effect, reset and control run.

| Event | Check |
| --- | --- |
| Blocked driveway or wide U-turn | Leave an escape path. Resolve a delay once even if contact lasts several frames. |
| Following driver at a yield | Arm after forward progress. Trigger only when the player subsequently stops in the yield area. Test a continuous drive as a control. |
| Crossing conflict | Time a distinct vehicle to enter across through traffic. Verify contact between the intended actors independently of player damage. |
| Road debris | Detect the wheel crossing, add a short-lived mark and a sound, then remove both on retry. Test a clean pass beside the debris. |

These are design patterns for custom events. The generated challenge implements route guidance, close passes and damage checks. It does not add bespoke hazards automatically.

## Accept a release

Test the map alone first. Then test the paired installation, menu after a slow load, free roam, clean finish, close pass, damage, retry, vehicle reset, map change and return. Verify spawned traffic and the overlay disappear after the run. Check an unrelated level stays unaffected. The [recording runner](verification.md) loads only the level and cannot validate the companion.

Keep a private record of build hashes and game version. After any change, test both archives again. For an authorized public download, inspect filenames, embedded metadata, sample geometry, output text and archive contents. Open the shared link without owner privileges and compare the downloaded files with the checksums in `INSTALL.txt`. A route can identify a place even when every label is gone.
