# Check and record a local build

## Offline first

Run the [smoke tests](../scripts/smoke.py) and build into a new directory. Compare SHA-256 on repeat builds with the same inputs, dependency versions and environment. Review reported issues, input row indices, boundaries and collision elevations. Probes use the exported triangles in the ZIP. Each hump adds seven sample positions along each of two travel strips. The error tolerance is 14 mm for these probes and 100 mm for ordinary road samples. These are numerical checks, not field measurements.

Inspect connecting roads, steep transitions, landings, spawning, camera clearance, path obstacles, materials and the skyline. The offline checker measures pavement only. Walk routes and inspect other collision surfaces independently. Do not replace a previously working level until the new one has passed the intended checks.

For signal or challenge builds, complete the [driving checks](driving.md) separately. The Windows runner installs only the level ZIP. The offline report leaves visual review and game validation pending.

## Optional Windows test

The Windows runner is experimental. Run only when the user permits a game launch and the display can tolerate a possible startup window. Wait for existing game sessions to close. Do not run while someone needs uninterrupted display or audio. The runner requests a hidden headless display, null audio, a 12 FPS limit and a fresh test profile. It stops its own process if it detects a visible window or exceeds its time budget. A startup guard cannot guarantee that a window will never appear.

Set the game root to the installed directory. Set TestParent to a writable absolute folder without spaces. Use PowerShell 7. Keep the internal camera viewport enabled for screenshots.

```powershell
$build = "$HOME/MapWork/demo-01"
& ./scripts/test.ps1 -Build $build -GameRoot $env:BEAMNG_HOME -TestParent $env:MAP_TEST_PARENT
```

Without routes the runner checks the surface and takes a spawn picture. With routes it attempts a timed drive and spaced previews. Use `-Record` for a new full take. The first route controls the player. Other routes provide scripted vehicles. Use smooth lines inside the pavement, appropriate speed, and staggered delays. Check visibility and avoid crossing conflicts. Independent route lines do not automatically follow the legal direction of travel.

The runner reports a private test directory. Inspect its engine log for null sound, headless output, collision counts, errors and normal shutdown. Check the actual exit code. If a session fails or times out, preserve evidence and inspect the cause before retrying. Do not kill unrelated processes or disable the window guard. The offline report remains a snapshot of the pre-launch checks.

## Video

A complete take needs consecutive JPEG frames, track.json and FFmpeg with libx264. Supply the exact result directory printed by the runner. Choose a new output name.

```powershell
& $python scripts/film.py $take "$HOME/MapWork/drive.mp4" --ambient
```

Omit `--ambient` for silent video. The optional stereo soundtrack is synthesized from recorded motion. No microphone or desktop audio is captured. The encoder checks cadence, player travel, damage, stopping and frame count. Inspect the entire take for visual errors, other vehicle damage and route accuracy. Verify decode on the destination when available. Do not claim actual game capture on the strength of a synthetic encoder test.

For before-and-after comparisons, drive the same lane in both builds. Match position along the road, check lateral deviation and subtract the earlier car elevation. Report the road profile separately from suspension travel. Mark any vertical exaggeration on charts.

## Handoff

Record checksums and acceptance results in the private project. Keep earlier working copies. Back up the final ZIP only when requested and confirm the remote size and hash. Keep a rebuild kit separate from the playable mod. Publish only an expressly authorized set of reviewed files. A ZIP, screenshot or route can disclose a place without containing text.
