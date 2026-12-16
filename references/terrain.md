# Terrain and crossings

## Resolve the levels first

Trace each crossing onto its approaches and identify what is on top. Check rail, driveways, parallel service lanes, stairs and footpaths independently. One rail line can cross a service lane at grade, then pass above through traffic a few metres away. Split the line at the span ends. Remove any underlying ground rails or road paint through the opening. Verify both rails, the underside, portal walls and pier footprints from below and above.

Check repeated elevation values over long slopes against spot heights, adjacent contours and the surveyed edge. A constant value can be a drafting plane. Preserve distinct elevations on parking terraces and on lanes beside cuttings. Shape a visible bank or retaining wall between them. Keep the terrain below the driven surface and check for water inside excavations. Validate the approaches, apex and both edges of a bend. Include the full vehicle width and the overhang of a turning bus.

Use separate collision surfaces wherever one height per horizontal position is insufficient. Fit each ramp end to the final triangles of the receiving surface at both wheel tracks and across the entire width. Sample the last metres of both surfaces, including the join. Check for gaps, steps, sudden changes of grade and excessive crossfall. A clear centerline can still leave one wheel unsupported.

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
