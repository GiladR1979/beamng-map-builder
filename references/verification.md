# Check and record a local build

## Offline first

Run the [smoke tests](../scripts/smoke.py) and build into a new directory. Compare SHA-256 on repeat builds with the same inputs, dependency versions and environment. Review reported issues, input row indices, boundaries and collision elevations. Probes use the exported triangles in the ZIP. Each hump adds seven sample positions along each of two travel strips. The error tolerance is 14 mm for these probes and 100 mm for ordinary road samples. These are numerical checks, not field measurements.

The builder also checks four positions around the spawn and pairs of wheel positions at intervals of at most one metre on each timed route. These use a 70 mm tolerance and assumed track widths of 1.60 m for cars and 2.10 m for buses. Confirm the actual vehicle envelope separately. The private test configuration stores road samples first, then wheels and humps. Engine failures log the first twelve zero-based indices and the number of nearby hits. These neighboring rays help diagnose the fault. The original failure still stops the test.

Inspect connecting roads, steep transitions, landings, spawning, camera clearance, path obstacles, materials and the skyline. The automatic archive check measures pavement only. Walk routes and inspect other collision surfaces independently. Follow [terrain and crossings](terrain.md) to check stacked levels. Do not replace a previously working level until the new one has passed the intended checks.

When capturing screenshots, wait for the requested frame to finish writing before moving the camera. Check for duplicates, blank frames and old pictures left by a different run. If you repack with new picker images, compare every other archive entry with the tested build and rerun the final ZIP. Record each start, route, distance, speed and damage separately. Retain the archive hash alongside the report and check the installed copy.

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

## First-load texture check

Test one launch without depending on the developer's texture cache. A successful conversion message can appear while the visible surface still carries a temporary import label. Compare a close street view with a distant view at the first launch and again after a reload. Include signboards and hills. Search the game log for texture conversion and missing resources.

For custom textures, follow the [BeamNG Texture Cooker instructions](https://documentation.beamng.com/modding/materials/texture_cooker/). Keep each original in the private workspace. Give changed artwork a unique filename based on its contents. Use the appropriate color, normal or data suffix. Convert in the isolated test profile. Compare the decoded result with the source, including dimensions, color space, mip levels and legibility. Equal dimensions alone will not detect a cached sign atlas showing old text.

For distribution include the matching converted DDS files. Keep the full virtual PNG texture references in the material definitions. Make the final texture paths distinct from the names used during conversion so the test profile cannot supply the same cache entries by mistake. Check every local texture reference against the actual archive. Keep the conversion build out of the public folder.

For a two-dimensional DX10 BC7 texture, run `check_bc7(dds_bytes, (width, height), "color")` from `scripts/checks.py` against the packed file. Use `"data"` for a linear BC7 data texture. Read dimensions from the original. The function returns the verified mip count and checks the format and exact payload length. It does not decode pixels or validate other encodings. Inspect the decoded result and the in-game view separately.

## Steps and landings

Keep a row for every source stair path, including paths awaiting review and those on bridges or in tunnels. For exposed flights, sample the center and both edges of each step on the exported ground. Retain observed widths. Compare the source count with slope and run before choosing the spacing. Record any estimate. Split the handrail at cuts, landings and gaps in the path. Check for shafts, floating rails, buried treads, overlap with driving lanes and a last step that lands on bare soil where a footpath should connect. Check each end at pedestrian height and inspect the junction from a car as well. Record visual detail separately from tested collision.

Project vertical risers and side panels onto distance along the face and vertical height. A plan view maps both ends of a vertical edge to one texture point, which can turn a stone pattern into stripes. The exporter runs `checks.check_uv(faces, uv)` after rounding the coordinates to the same precision as the file. If it fails, check the indicated triangle of that batch. Inspect vertical and diagonal panels under daylight in the game.

The offline builder constructs one rectangle per tread with the exported length, width and orientation. It skips treads that would enter the roadway and reports their number. It also keeps the tread polygons clear when cutting buildings and placing trees or equipment. When adding a retaining wall, rail or hedge, check its entire footprint against those final rectangles. A stair rerouted away from the mapped centerline can otherwise run straight through a wall. Review the landing against the actual curb and sidewalk.

## Arched bridges

Separate the full approach length from the length of the openings. Use current road and path levels to fit the arches, especially if a valley was filled or a lower road was added. Verify a curved soffit under each span with a row of samples on both sides of the crown. Measure the minimum clearance over each lower roadway and footway at full width. A road surface probe from above can stop on the deck. A ray from below can hit the arch even though the upper carriageway is clear. Check the parapets and posts against the upper road only at relevant heights. Drive on top and beneath the bridge in every permitted direction and inspect both elevations from outside.

## Classifying apparent junction gaps

Before adding a connecting road, check the [junction references](survey.md#junction-references-and-industrial-footprints) against the final collision mesh. The builder can have a paved area in a place without a road centreline. Ground may continue below a building. A ray reaching asphalt through an open floor does not prove public access.

Call `checks.site_surfaces(layers, points, footprints)` with a dictionary of material or deck names to XYZ triangles, a list of XY marker positions and a dictionary of building identifiers to Shapely polygons or multipolygons. Use a shared coordinate system in metres. The result has one pair per marker. The first list contains all distinct upward hits as (label, elevation) pairs in ascending height order. The second lists the buildings covering the point, including boundary touches. An empty list of hits indicates a gap in the supplied faces.

Compare both lists to the actual traffic level, headroom and entry permissions. Keep signal phases, route connectivity and wheel support as separate checks. Check the view from both ends of a parking aisle before deciding whether a turn is allowed. An open exit may have a no-entry sign facing the road.

## Bridge support profiles

Use street views from the lower route to distinguish round columns, ribbed rectangular piers, capitals and bearings. Record which dimensions are estimates. Check the exported shape from two heights and measure the full collision footprint against the edges of lower roads, footpaths and tracks. Include trim in headroom checks wherever it projects beyond the solid. Repeat wheel, navigation and vertical clearance tests at both levels. A road centreline test alone misses a wide footing or an overhanging cap.

### False slopes under decks

A terrain model can include the top of an elevated road in the ground below. Look for sudden rises in an otherwise open lower parking lot and inferred retaining walls across access. Use a photo from below to identify the usable space. Survey the lower carriageway and match the parking surface to that level. Taper any correction before both upper ramp ends. Preserve the tile seams. Refit pier footings, paving, curbs, signs, parked vehicles and lane paint to the corrected ground. Run `checks.check_approach` on the lower lane separately from each upper ramp. Measure a grid over the turning area as well as both wheel paths. Inspect headroom and both connections again in the game.

### Stale frontage references

Adding a single curb edge can shift the row numbers of unrelated streets. Save the road identifier and both directed XY endpoints when deriving walls or planted areas. After any geometry change, call `checks.check_edge_links(edges, road_ids, rows, expected_roads, expected_edges, tolerance=0.01)` using local metres. The first two arguments are the current edge table and corresponding road identifiers. Supply a nonempty vector of zero-based integer indices from the previous pass and its saved identifiers and endpoints in matching order. Each edge is a pair of XY points. The check returns the row count and raises a ValueError when the geometry, road or reference fails validation. Rebuild all affected sampling and frontage layers before evaluating reported staircase and entrance conflicts.

### Balcony undersides and canopies

Keep measured footprints, entrances and known uses separate from inferred details. Place doors and balcony slabs on the same spacing and vertical reference as the facade windows. Check the side returns meet the front rail, each opening reaches a floor, and no decorative geometry has vehicle collision. Keep the complete projection clear of adjacent buildings, streets and routes on foot. Save the original wall endpoints and check each exported vertex against the permitted volume after transforms and rounding.

Check the whole underside over sloping ground. A raised patch or the high corner of a canopy can sit between sample points. Call `checks.check_overhang(ground, underside, minimum)` in a shared frame in metres. Each geometry argument contains nonvertical XYZ triangles with shape (N, 3, 3). Supply the local floor plus any overhead surfaces that should stay below the projection, excluding unrelated stacked decks. The function measures the smallest vertical gap at every vertex of the clipped overlaps, including edge intersections. It accepts either winding and returns the minimum gap in metres. Missing coverage, invalid input or insufficient clearance raises ValueError. Repeat with the canopy included and the smaller separation required above that canopy. Inspect both ends at street height in the game.

### Building openings after a road update

A clearance pass can restore a building that was previously cut away. This can renumber unrelated buildings, leaving a tunnel entrance sealed by the wrong wall. Save the reviewed polygons in a private, fixed coordinate frame. Run `checks.resolve_footprints(current, reviewed, min_overlap=0.995)` with the new and original lists of Shapely polygons. It returns current row numbers in the order of the reviewed polygons. Each match must cover at least the specified fraction of both footprints. Missing, ambiguous and reused matches raise ValueError. Review genuine splits and changed outlines individually. Check the affected approaches against the exported collision triangles and drive through each opening again.

### Protecting a surveyed bend

Fit road centres to a street survey only where the pavement and approach directions agree. Check the lane centre and both wheel paths independently. Reject newly disconnected or crossing roads and check the space beside building walls. Preserve the endpoints of bridge and tunnel approaches as well as the full shape of any hand-fitted bends. A shared junction can move when a neighbouring road is adjusted. Freeze its coordinates before collecting displacements and carry the constraint through interpolation.

Pass paired lists of directed XY or XYZ lines in local metres to `checks.check_fixed_routes(original, revised, tolerance=0.001)`. It checks every corresponding vertex and returns the number of routes. Supply the same vertex sampling, orientation and order in both lists. A different number of vertices or excessive displacement raises ValueError. Check clearance against the final road width and island outline after grading. Look at the road from each direction in the game.

### Name plates on shelters and signposts

Build the expected panel list from the approved placements before exporting. Keep one row for each visible side. Match the two triangles of each face after applying all transforms to level coordinates. Pass the corners in winding order and keep the two triangles together. The list order may change.

Call `checks.check_panels(faces, expected, tolerance=0.002)`. The first argument has shape (N, 2, 3, 3) for N triangle pairs in metres. Each expected row gives centre X, Y and Z, outward unit normal X and Y, width and height for one upright rectangle. Separate the front and back of a post by more than twice the tolerance. The default allows 2 mm of centre error and 2 mm per local corner coordinate. The function returns the number of matched faces. It rejects missing, ambiguous, duplicated, reversed, degenerate or incorrectly split panels. Also check text, reading direction, roof occlusion and visibility from both approaches in the game.

## Scenery streaming

Keep the ground, road and walking surfaces, bridge decks, tunnel support, navigation and signals resident. Start with an explicit list of noncolliding detail families. Where needed, split off-road solids into a separate list. Preserve any structural piece carrying a vehicle. Export world bounds from transformed vertices, including overhangs. A pivot can be far from the closest edge. Verify that every source placement appears exactly once with the original transform, collision and decal settings.

In the level's own mainLevel.lua, track the player and detached camera independently. Prefetch in the velocity direction with a capped distance. Keep the unload radius wider than the furthest prefetch distance. Replace stale queues on jumps. Bound work per frame, retire distant objects, prioritize close pieces, and clean up on unload. Test repeated returns and vehicle changes.

One tested configuration for a custom level script uses these settings. The procedural builder does not enable streaming automatically.

- Request meshes within 520 m of the vehicle, camera or a point projected 5 s ahead along the vehicle velocity, capped at 280 m. Remove a mesh only when both vehicle and camera are farther than 850 m from its bounds. The 800 m maximum forward reach leaves 50 m before removal.
- Replan immediately when the car or camera moves over 40 m from the previous plan. Otherwise check after at least 0.15 s for more than 4 m of movement or a shift of more than 20 m in the projected point.
- Process removals first, then load nearest first. Yield after 6 operations, 2 ms of measured work or one addition farther than 250 m from both car and camera, whichever comes first. Measure the slowest operation separately because the time check happens after each operation.

For a capacity estimate, measure total land area, resident geometry and peak local detail separately. Compare progressively larger or denser builds at the same settings and traffic count. Track peak system commit, available memory, graphics memory, frame times and simulation speed. A stationary car with a moving camera tests scenery loading. Verify the actual drive separately before quoting a playable size.

Check compiled copies of both resident and streamed shapes. Compare the first street view from a clean profile with a full restart using the same archive and profile. A matching object count can hide missing surface detail. Verify visible paint, trim and capture completion before accepting timings. Document any first-visit differences and whether restarting resolves them.

On engine builds using GPU culling, inspect the registry messages when adding shapes. Repeated static registry builds can cause severe stalls and memory growth. Test setting dynamic to true on temporary TSStatic objects before registration and canSave to false. Set collisionType and decalType to None only for decoration. Preserve Visible Mesh Final for original collision shells using that mode. Confirm visibility, shadows and physical contact in the target engine.

### Vehicle-aware collision loading

The following two configurations were tested with custom level scripts in BeamNG.drive 0.41. Distances are in metres. Choose them according to speed, road density, sight distance and the cost of a physical refresh. The values are examples.

| Scale | Detail in / out | Lookahead | Player radius | Recenter after | Other vehicle radius | Retain beyond radius | Forest cell |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| City | 520 / 850 | 5 s up to 280 | 1350 | 710 | 740 | 320 | 320 |
| Neighborhood | 245 / 410 | 4 s up to 140 | 515 | 245 | 290 | 110 | 140 |

Check active vehicles every quarter second and handle large player jumps immediately. Group nearby traffic into overlapping regions. For a new plan, add an anchor if the vehicle has less than 60% of a secondary radius left inside existing coverage. Replan at 20% remaining. Retire distant pieces, then add the closest ones first. A detached camera may request art without displacing traffic coverage. Separate camera-only work from physical refreshes.

When using native forest data, retain a real seed for each species. Preserve the position, orientation and scale of every other instance in spatial files. Process up to 96 plants per operation and keep track of partially completed files across reversals. In these examples the physical queue yields after 12 operations or 2 ms. Budget visual work separately. A single operation or engine rebuild can take longer.

Batch changed solids for the whole vehicle group. Skip identical sets and call `be:reloadCollision(false,true)` once after vehicle jobs settle. In 0.41 this still rebuilds a global collision tree. Measure wall time between frames including the worst pause. Engine update deltas can hide a pause lasting over a second. Verify roof or wall rays from two distant locations before travel, after moving and after returning. Then cross the recenter distance in a moving vehicle with active traffic. Record progress, damage, collision refresh count and the number that actually moved. Recheck bridges and every spawn. Include deferred solids in offline clearance tests.

For quick iterations, cache only exact content-addressed assets. Prepare an immutable archive without the level script, copy it and append the updated script once. Invalidate the archive when any geometry, input, placement, index, material, engine format or setting changes. Check unique paths, CRCs and the final hash. Use short telemetry runs between full checks. Keep test extensions, logs and private survey data outside the playable archive.

Test with a clean profile and again with cached meshes. When bundling compiled shapes, use only the game's matching output for content-addressed original sources and retain their editable fallback. Verify that the first drive avoids source imports for streamed details. Inspect near and far views after the queue settles. Measure continuous motion separately from jumps, record frame time percentiles and peak stalls, and compare actual scene counts with the active set after a return trip. Check system memory headroom before comparing runs. Object deletion alone does not prove cache eviction.

## Rail crossings above road cuts

Intersect all tracks with all lowered routes, including tracks recorded at ground level. Record each crossing and its upper and lower geometry. Review where ballast, sleepers and rails continue over an opening. A pair of tracks may share a support. A single track can cross several distinct roads.

Use one interval for removing the terrain paint and placing the raised track. Inspect the rail tops, gradient and both joins. Check the lower face against the entire surveyed crossing using [continuous roof coverage](terrain.md#continuous-roof-coverage). Test both lower lanes in the game. Inspect the view along the tracks as well as up from below. Identify decorative decks separately from collision surfaces and working rail vehicles.
