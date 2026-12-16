# Local input contract

Supply UTF-8 GeoJSON with a single FeatureCollection. The only required features are one explicit boundary and a road with enough room for a spawn. A 30 m straight section at least 6 m wide is a useful starting point. Use `properties.kind` below. Attribute lengths are metres and speeds are metres per second. Coordinates may include a third value for elevation. Leave unknown Z values out.

| Kind | Geometry | Attributes and behavior |
| --- | --- | --- |
| boundary | Polygon or MultiPolygon | Includes interior holes. Ways are intersected with the whole polygon. |
| road | LineString | Centerline. Width defaults to 6.6. Optional lanes, oneway, marking, color and interval. |
| elevation | Point | Use numeric z or coordinate Z in the same vertical datum as the roads. |
| building | Polygon | Use height or building:levels. Simple walls, roof and window panels. |
| path, track | LineString | Width controls the walkable strip. Separate paving and unsealed surfaces. |
| stairs | LineString | Ordered bottom to top or descending. Optional signed rise, step_count and width. Match both landings to surveyed ground. |
| play | Point or Polygon | Approximate play equipment where clearance allows. |
| tree | Point | Optional height. Simplified canopy and trunk. |
| bus_stop | Point | Place the equipment centre off the pavement and paths. Set `shelter` and `bench` independently to `yes` or `no`. Missing evidence is reported. |
| hump | Point | Snaps to the nearest road. Optional height and length. Defaults are 0.08 and 4.5. |
| crossing | Point | Zebra paint oriented across the nearest road. No height change. |
| signal | Point | One approach on a road centerline. Set integer junction, phase and direction as described in [the driving guide](driving.md). |
| route | LineString | First route is the player. Later routes provide timed traffic. Optional speed and start delay in seconds under delay. |

The importer recognizes common highway, building, natural, leisure and traffic_calming tags on GeoJSON features. Transform source-specific schemas into this contract first. Use numeric widths without units or a trailing m. Convert other units beforehand. A source record with several roles may need separate features.

## Coordinates and scope

For geographic input, longitude comes first. A local tangent approximation on a sphere handles small areas on either side of the date line. For accurate survey scale use a suitable projected CRS, then pass local coordinates with `--local`. The output recenters horizontal coordinates and subtracts the median sampled elevation. It does not retain the geographic anchor.

One build supports a footprint of 50 m² to 16 km² with a maximum span of 6 km. Use smaller sections for dense geometry. These are implementation limits. Merge and smooth adjoining sections in a separate project if you need a continuous larger level. Densify steep roads and bends with surveyed heights. Terrain uses weighted nearby samples. With none, the builder reports a flat fallback.

## Modeling choices

Specify marking as broken, solid or double. Omit it on unmarked streets. Use color yellow for amber lines. Interval controls broken-line repetition. Separate one-way lines for divided roads. The side flag controls spawn offset, signal placement and warning triangles. Verify local lane rules in game. Scripted routes follow your drawn geometry.

The hump uses a cosine profile with tapered edges. It is one continuous asphalt surface. Review the shape where the measured cross-section differs. Keep bumps away from junctions, boundaries and steep breaks in grade. Overlapping profiles require manual work.

Only submit valid geometry. Bridges and tunnels are flagged and skipped, and require manual separation from the surface below. Avoid extreme widths and short disconnected road fragments. Check reported exclusions and every edge in the [survey guide](survey.md).

## Make a private template

Run this from the skill directory after installing the dependencies. Edit the file outside the repository. The procedural example uses local metres. For a left-hand template use `example('left')` in Python and build with `--side left`. The demo switches lanes automatically. Imported routes always keep their supplied positions.

```powershell
& $python -c "import sys,json,pathlib; sys.path.insert(0,'scripts'); from survey import example; pathlib.Path(sys.argv[1]).open('x',encoding='utf8').write(json.dumps(example(),indent=2))" "$HOME/MapWork/template.geojson"
```

For an independent bus sign survey, supply one point per sign with `kind=bus_sign` and an optional private `ref` matching the platform. See [duplicate stop signs](survey.md#duplicate-stop-signs) for the checks. Use a string when a reference contains leading zeroes.
