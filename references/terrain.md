# Terrain and crossings

## Resolve the levels first

Trace each crossing onto its approaches and identify what is on top. Check rail, driveways, parallel service lanes, stairs and footpaths independently. One rail line can cross a service lane at grade, then pass above through traffic a few metres away. Split the line at the span ends. Remove any underlying ground rails or road paint through the opening. Verify both rails, the underside, portal walls and pier footprints from below and above.

Check repeated elevation values over long slopes against spot heights, adjacent contours and the surveyed edge. A constant value can be a drafting plane. Preserve distinct elevations on parking terraces and on lanes beside cuttings. Shape a visible bank or retaining wall between them. Keep the terrain below the driven surface and check for water inside excavations. Validate the approaches, apex and both edges of a bend. Include the full vehicle width and the overhang of a turning bus.

Use separate collision surfaces wherever one height per horizontal position is insufficient. Fit each ramp end to the final triangles of the receiving surface at both wheel tracks and across the entire width. Sample the last metres of both surfaces, including the join. Check for gaps, steps, sudden changes of grade and excessive crossfall. A clear centerline can still leave one wheel unsupported.

## Sample a bend or portal

Use `check_approach` from [checks.py](../scripts/checks.py) on the final, transformed XYZ triangles of a single driven level. Include both ends of the join and any hillside or wall faces that could carry a wheel. Leave overhead decks out. Draw an XY lane centerline through the bend. The following check uses fictional geometry and illustrative slope limits.

```python
import shapely as s
from checks import check_approach

faces = [[[-2, -3, 0], [20, -3, 0], [-2, 9, 0]]]
lane = s.LineString([(0, 0), (3, 0), (5, 1)])
result = check_approach(faces, lane, bank_limit=.08, grade_limit=.20, track=1.6)
```

The default interval is at most 0.10 m. This helps detect a short rise along one wheel path between coarse stations. For each station the function takes the highest upward hit at the center and both wheels. Missing support fails. Bank is the absolute difference in wheel heights divided by track width. Grade is the largest ratio of vertical change to horizontal distance between consecutive samples on the same track. Both are ratios. Choose limits for the site and vehicle. Use a smaller interval for a narrow feature and repeat at the outside edges. Include engine tests in both directions.

## Check a covered section

The single-surface generator does not create bridges. For custom geometry, use `check_span` in [checks.py](../scripts/checks.py) after export. Supply two independent arrays of triangles shaped `(faces, 3, 3)` in level XYZ metres, with object transforms already applied. Separate the upward lower road from the overhead assembly. Include the lowest beams and underside faces in the assembly. Exclude the floor and unrelated lower levels. Keep the sample set inside the intended covered footprint.

```python
from checks import check_span

# Fictional two-face test, run with scripts on the Python import path.
road = [[[0, 0, 0], [8, 0, 0], [0, 8, 0]]]
beam = [[[0, 8, 5], [8, 0, 5], [0, 0, 5]]]
assert check_span(road, beam, [[2, 2, 0], [2, 4, 0]], required=4.6) == 5
```

Each sample is an expected lower-road XYZ. Choose the required clearance from evidence and the intended vehicle envelope. The function compares the highest upward road face with the expected height within 0.10 m by default, then measures to the lowest overhead face of either winding. Missing floors, missing cover and low headroom fail with a zero-based sample index. The return value is the minimum sampled clearance in metres. Check piers, vertical walls and side clearance by footprint and driving tests. Vertical rays alone can miss those obstacles.

## Diagnose a missed ray

Locate the reported index in the matching private test configuration. Check object transforms, winding, material boundaries and support on the packed mesh. Compare small offsets in both axes and diagonally. A sequence of misses along one axis can indicate a ray on a long triangle edge. A wider cluster can indicate a hole or an unmodeled step. Inspect the triangles before changing the geometry.

For a confirmed shared-vertex problem, retriangulate locally or move the internal node with all incident faces together. Keep the perimeter fixed. Check positive projected areas, the total area, matching boundaries, surface deviation and normals. Rebuild neighboring tiles if an edge changed. Repeat the original failed sample and drive the transition both ways. Never drop the sample or widen the tolerance to hide a failure.

For straight routes aligned with a regular pavement grid, change the grid origin before clipping the pavement. The [builder](../scripts/build.py) uses a fixed fractional offset in each axis. The [triangulator](../scripts/mesh.py) computes both sides of each shared grid edge from the same integer index. Neither operation shifts a survey location. Check coverage after clipping, including any holes. This reduces coincident edges and does not guarantee every ray will hit.

After blending a portal into the terrain, repeat the clearance checks against the extended walls. A wall that cleared the original endpoint may now cross the first turn. Clip only the wall facing the same-level approach and keep the opposite bank. Verify the floor, sight line and swept width on both sides.

## Compare near and distant views

When a surveyed divider or bay replaces a generated strip, reserve the footprint in the generic pass. Retain survey lines as clearance controls. Inspect the new surface from the driver seat. A second sidewalk only a few centimetres higher can hide an entire painted island while every collision check passes.

Inspect hills from a distance as well as at street level. Coloring each triangle independently can create hard wedges on otherwise continuous terrain. Use a shared world-space texture projection and shading normals across tile seams. Use only vegetation or soil estimates that the project's source permissions allow, with original texture detail. Keep any separately surveyed rock faces. On a shading-only rebuild compare all exported positions, face indices or reconstructed triangles and collision flags with the prior geometry. Repeat the game checks.

Changing a terrain material name can silently disable a later overlay. Trace material names through every consumer, including shoulder paint, paths and parking. Test old and new identifiers where both builds are supported. Check the area covered, exclusions and vertical offset on a complete regeneration as well as on a cached rebuild.

## Narrow multilane roads

Compare the lane count with the width actually assigned by the builder. Sample several sections away from each junction and intersect the full perpendicular line with all paving polygons. Include intervals entirely on one side. A road centerline may lie outside its own carriageway. Check the companion carriageway and the median before selecting an interval. Confirm the visible lane arrows, separation and parking use in the field. Avoid treating one wide junction apron as road-width evidence.

When the pavement is offset, fit the direction and center as well as the width. Preserve each shared node of a branch, including connections at interior shape points. Let unshared points follow the deformation smoothly. Reject reversed segments, loops and broken junctions. Compare the fraction of samples supported by the measured pavement before and after. Repeat for both sides. Rebuild grading, pavement, lane paint, junction signals, posts, parking, paths and vegetation after a change. Verify the resulting lane geometry against the game collision surface.

## Check the full tunnel width

A crossing at the center of a span can pass while a bank or a short diagonal triangle cuts into the lane at either end. Inspect the *finished* terrain, the lower collision floor, the underside of every covering surface and the visible lining. Include both shoulders, every bend, the gaps between model vertices, forks, and the transitions between open and covered pavement. Check from the driver seat in both directions.

Use `covered_samples(sections, step=0.14, across=0.25)` in `scripts/checks.py` to prepare samples for `check_span`. Pass successive pairs of expected left and right XYZ road points, in travel order, in metres. The grid includes the ends and bounds both edge spacing and cross-lane spacing. Supply separate strips for different grades or cambers. Split at forks, changes in cover and tight corners. Use smaller steps near thin features. The function rejects folded strips. Test the open cut separately for wheel support, clear sight lines and obstructions.

Match any suspect sample to the exported triangle that crosses it. Add local vertices where long triangles span a steep bank. Shape only the covered area, preserve pavement and ties above and below and repeat the checks against the new export. Distinguish an intentional end wall from an obstructed lane by verifying the terminal geometry and every possible connecting way. Check the last approach cross section and leave no open edges. Record margins and unresolved areas. Sampling cannot guarantee clearance everywhere.

### Continuous roof coverage

A missing section of roof can fit between two sample rows. Trace the entire expected covered area from the survey, independently of the roof mesh. Include the enclosed stretch between the two upper turnarounds even when the terrain has a slot at the tracks. Exclude the open approaches. Split the survey at genuine daylight openings.

Call `checks.check_cover(ground, underside, footprint, minimum)`. Use upward floor and downward roof XYZ triangles with shape (N, 3, 3) in the same local frame in metres. Exclude vertical walls and unrelated levels. Supply a valid Shapely Polygon or MultiPolygon in XY and the required clearance in metres. For each layer the check clips the faces to the footprint and tests their union for holes. It rejects uncovered areas larger than 1e-9 square metres, so duplicated faces cannot compensate for a gap. It returns the lowest vertical clearance at the vertices of every clipped overlap, including new corners at crossing edges. It raises ValueError for missing coverage, incorrect winding or insufficient clearance.

Check upper-level pavement support independently. Test the road beside walls and the space below trim, lights and signs. In the game inspect both ends at wheel height, especially where a solid roof interrupts a longer cutting.

## Joining two lanes underground

Test both sources of collision at a merge. A top-down ray can follow the higher surface all the way across a lower strip. In the common area, call `checks.check_join(first, second, samples, max_spread, tolerance=0.10)` with each lane's upward road triangles in level coordinates and a dense grid of expected XYZ points inside their shared footprint. Set both limits in metres. The function requires support from each lane, checks the difference between the highest and lowest hit at each position, checks both heights against the design, and returns the largest spread. Include diagonals and both transitions. Exclude genuinely separated decks. A single shared replacement surface needs the support and grade tests on that surface instead.

When two ribbons fight for the same lane, triangulate their combined footprint once. Keep the original outer edges and approach heights. Blend heights across the shared pavement and check crossfall, the clearance under the roof and both connections to exposed pavement. Test the full width of the final mesh in the engine. At a dead end, keep the stop wall past the final driveable station, inspect the end from the driver's seat and check the lane above it.

Inspect building walls separately. A vertical ray can travel alongside a wall that crosses a lane. Intersect each wall segment with the buffered road footprint. Split at the boundary and lift only the section over the road, preserving the façade above. Verify the whole roof and the remaining walls against the highest road point under them. An implausibly low roof warrants a fresh survey.

## Paving on slopes

A flat triangle can be below a bank at its centre while its corners are above the ground. Another can float well above a hollow. Use `checks.check_drape(ground, faces, minimum, maximum)` on the final upward terrain and sidewalk XYZ triangles from a single level. Both limits are nonnegative vertical distances in metres. This optional check measures the three corners and centroid against the highest supporting face, rejects missing ground and returns the smallest and largest measured offsets. A failure identifies the zero-based paving triangle and sample. The centre is sample 3.

Split failing triangles along changes in ground slope. Refit their shared vertices together and repeat the checks after rounding the exported mesh. Keep steps, landings, supported decks and intentional overhangs separate. Four samples can miss a narrow ridge or seam. Intersect the two triangulations for a continuous bound where necessary. Inspect at wheel height as well as from above.

## Approach edges

A raised outer shoulder can be invisible at the centre and both tyre tracks. For every bridge and portal with a ground connection, export the collision triangles from the same road level and include the first bend. Pass the usable width in metres to `check_approach(faces, lane, bank_limit, grade_limit, width=usable, step=0.05, spacing=0.15)`. Width is centred on the lane. The function retains both wheel tracks, checks the two outer edges, measures bank between adjacent samples and computes grade using actual distance along each offset. The default without width checks just three lines. A folded grid means the inside lines turn back. Split the surface into narrower overlapping strips and follow each actual lane. Sampled checks can miss gaps smaller than the spacing.

When adjusting a tie-in, keep the collision deck fixed and blend the exposed ground along the surveyed approach. Check for another road above or below before moving any vertex. A long triangle can enter a bank between good samples, so add guide points at the edges and identical vertices on both sides of every affected tile seam. Check matching elevations along the common boundaries. Refit sidewalk faces, retaining walls, lane paint and street furniture to the new terrain. Inspect sidewalk corners and centroids again before the in-game drive.

## Sloped joins and low openings

Check one continuous line of collision samples in travel order with `check_transition(faces, samples, grade_limit, residual_limit, tolerance=0.03)`. The inputs are upward collision triangles at one road level and an ordered list of designed XYZ stations. Sample more densely at the joint. Grade is rise divided by horizontal distance. A 14% ramp should rise 49 mm over 35 cm. Compare the measured rise with that expected rise. The residual limit controls the error in this difference, in metres. Also set an absolute height tolerance and use `check_join` on the overlap to catch buried duplicate layers. Verify the crossfall and full width separately.

When a surveyed road passes under a low bridge, keep its posted restriction, estimated interior height and actual vehicle clearance separate. Test each lane around the centre pier and both directions with an appropriate vehicle. Exclude unsuitable traffic from that link. Measure the roof and any railway above independently.

Use `check_low_hits(expected, observed, minimum)` to compare an independent plan with **all** short upward rays returned in the game. Both tables have six columns, one row per station and track. Supply integer station ID, integer track ID, world X, world Y, road Z, then expected ceiling Z in the first table or measured vertical clearance in the second. Distances are metres. Require positive headroom and use the same probe origin in both tables. Defaults allow 5 mm in any axis for the origin and 25 mm for the ceiling. The test rejects missing, duplicate, extra and misplaced returns. It cannot prove that the entire roof is present between probes. Test full coverage on the exported triangles, then drive the route.

## Stops and parallel parking

A road axis through parking can leave a large gap to a correctly located stop. Verify the lane against pavement edges, kerb pairs and overhead imagery. Use a matching municipal direction when neighbouring streets run close together. Keep shared junction and path nodes, compare actual intersections and sample both wheel tracks before and after a change. Avoid extrapolating across long gaps in the survey.

On an elevated sidewalk, seat the pole on the exported paving and measure the path to the kerb on that level. The terrain beneath the bridge can give a valid but unrelated height. A broad decorative finish can have holes near the boarding edge. Check successive points between the waiting area and the road. Record steep banks separately and leave accessibility unverified until measured.

## Forks beside a bridge or ramp

Draw a control point at the split and one beyond the blend on **each** continuation. Survey the endpoints independently of the paths being checked. Start with a 12 m scan and extend it around the first bend or to the next joint if a problem could lie farther out. A short straight central trace can miss a step under a tyre on the turning arm.

Pass the exported, upward-facing triangles on one road level to `check_fork(faces, origin, targets, arms, bank_limit, grade_limit)`. The origin is a pair of XY coordinates in metres. Supply two dictionaries with the same branch names. In targets, give the XY end control for each name. In arms, give a pair containing an outward XY LineString and the full width to test in metres. Use separate lanes around tight bends if a swept sampling grid folds over itself. The function checks the complete strip on every branch at 10 cm intervals and no more than 15 cm across. Adjust step and spacing to the mesh. The default endpoint tolerance is 4 cm. A branch must reach its own endpoint. The function cannot discover branches missing from the reference survey.

Measure the seam against both surfaces before combining them, including the last section of the ramp. A higher overlapping face can mask a second road layer. Fit a common edge elevation where two arms meet and taper the slope into each branch separately. Recheck parked vehicles, the underside, the lower road and all unrelated ends of each edited link.

## Sloping merges

Sweep the ramp, each through lane and their shared edge. The inside tyre covers less horizontal distance in a bend. Use the station and track with the steepest grade to locate the responsible triangle. A grade along the centre can miss a short dip farther out. Trace long triangle edges through crossing markings and include the outer vertices when fitting the road. Check the exported positions again on both sides of every tile seam.

Continue the deck slope instead of following the ground underneath it. Ease the surfaces together before the first shared wheel track. Record inferred heights separately. Confirm that incoming and outgoing navigation links meet at one point in three dimensions without doubling back along the ramp. Repeat a moving test in every permitted direction. Keep the earlier release in place if the engine records errors, including errors it reports as repaired.

## Shelves and paired stops

Where a street runs beside a lower access road, compare heights across the entire parking space or platform. A stop can be closer to the lower road in plan. Identify the served lane by the boarding edge, barriers and direction of travel. Build the retaining face and walk from that lane. Sample the exported top, both ends, the route to the kerb and the swept lower lane. Compare four tyre positions on a parking shelf with the actual road surface. Exclude travel lanes, paths and obstructions. Some municipal pavement outlines include marked parking.

Compare stop identifiers, seat and canopy counts, name panels and orientation separately after every road fit. A separate pole can keep the total sign count constant while a shelter disappears. A pair of canopies at a single marked stop can share a route flag. Preserve the boarding gap. Record uncertainty about height, shelter position and accessibility.

## Divided streets and parked cars

Look for opposite one-way traffic, two parallel inner kerbs and a break in the paved surface. At each station check pavement on the road side of each kerb and the gap at both edges and the middle. Break the strip at every missing observation, change of opposing road, turn, slip lane, crossing or overlapping strip. Check the exported faces against paths, rail, bridge limits, driveways and both lanes. Overhead foliage can hide bare ground. Document observed planting separately from inferred finishes.

A lane beside parallel parking can be narrower than the road class suggests. Match the incoming and outgoing navigation links by both endpoints, check the shared elevations and preserve the approach lane counts. Use the full width available to moving traffic between the parked vehicles and median. Test the final route along bends, including tapers. Mark the driveway crosses without obstructing the entrances.

After building the parking rows, place poles again with every space reserved. Recover the base polygons from the export. Pass lists of (XY LineString, full width in metres), pole base polygons and occupied or empty bay polygons on one elevation to `check_street_margins(lanes, feet, bays, margin=0.2)`. It returns the smallest separation between groups and rejects contact within the supplied margin. The lane sweep uses a radius of half the width including around corners and ends. Use a constant width per link or split it where the width changes. Check each deck separately. This test cannot measure overhead arms, footings below ground or collisions within a group. Check arm clearance against every overhead span and use `check_parking` for vehicle contacts.
