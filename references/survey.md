# Whole-area review

## Establish the evidence

Use the requested boundary including edge slivers and non-drivable space. Keep the source directory private. Record a source register with provider, layer, terms, survey date, access date, CRS, vertical datum, license, attribution and checksums. Keep a frozen copy for rollback. Use the latest permitted data for revisions. Do not request external queries for sensitive locations without appropriate authorization.

Cross-check municipal or regional GIS, current aerials, OpenStreetMap, elevation surveys, and firsthand observations. Check pagination, partial results and duplicate features across tiles. Use the original complete line or polygon for intersection tests. A center point outside a boundary does not exclude a feature crossing it. Keep stable feature ordering for repeatable builds.

## Inspect every approach

Use Apple Maps Look Around on all available streets and approaches. Review both directions and sides, junctions, divided roads, access lanes, dead ends, stairs, parks, trail entrances and elevated or downhill facades. Rotate at each checkpoint. Keep a private log of position, heading, review date, image capture date if shown, observations, source conflicts and hidden angles. A snapped viewpoint can differ from its requested position. Never count a planned viewpoint as reviewed.

If a view is unavailable, cross-check alternate authorized evidence. Record gaps rather than filling the log from assumptions. Keep provider imagery and third-party models out of shared outputs unless expressly authorized.

## Reconcile each feature class

- Compare painted and paved widths, traffic side, one-way direction, dividers, crossings, curb color intervals, lane dashes, parking boxes, loading bays and turning space. Check paint from both approaches.
- Record which junction approaches have lights, stop signs or yield control. Check signal faces, stop positions and observed turning movements independently. Use [the driving guide](driving.md) for timed lights.
- Distinguish a speed hump from a flat warning, crosswalk or patch. Estimate dimensions separately from location evidence. Test the collision surface, wheel path and matching vehicle response.
- Check each structure's footprint, height, use, podium, roof, entrances, setbacks and exposed floors across a slope. Several uses can share a footprint. A single label can hide multiple structures.
- Follow paths to their endpoints. Count flights and landings, reconcile steep tracks, identify missing curb cuts and test clear width at every obstruction. Verify links through existing pavement without duplicating surfaces.
- Check equipment, fences, seating, walls, bins, shelters, lighting and vegetation individually. Model items outside the schema in the private project. Record estimated repetition, occlusion and unresolved gaps.

## Close the review

For each Apple Maps Look Around visit, distinguish the search pin from the actual camera position. Record the panorama coordinates, image date when shown, headings actually inspected, blocked views and the next missing angle. Check both sides and each approach, including the downhill side, foot of stairs and cross streets. If the viewer snaps to another road or repeats an angle, keep the original target open. A match to a generated camera helps find the place again. It cannot close an inspection by itself.

Compare each discrepancy with the most recent dated aerial and municipal layers. Look for replaced buildings, temporary works and service roads visible under trees. Two lines over the same parking aisle can be alternate centerlines. Confirm separate pavement or different levels before adding a second street. Distinguish an unmarked pedestrian connection from a painted crossing. Test signposts, lamps, medians, bushes and shelter footprints against the final paved width and pedestrian route. Check lamp arms against overhead structures separately.

A displayed coordinate can identify an address or a building entrance. Label it as a returned location until the camera can be placed on the road by matching visible junctions and landmarks. Record the heading after the image finishes rotating. Exclude blank frames and intermediate bearings from the reviewed angle count.

The builder produces a 100 m grid clipped to the boundary. Treat every cell as unreviewed until the underlying sources and sight lines have been checked. Work through the full inventory, quantify overlap, locate conflicts, and compare each revision with the previous version. Keep a list of verified changes and a separate list of unresolved issues. Coverage totals show where to check. They cannot certify that every physical object exists in the model.

## Off-street parking

Check the lot's use before placing vehicles. Aerial highlights can be bus roofs, trailers, roof vents, loading bays or reflections. Compare with access tags and the street view. Review structures with rooftop parking separately. Keep the raw imagery outside the package.

Deduplicate overlapping surveys before counting neighboring vehicles. Measure the short repeating distance between cars locally. A rectangular parcel may contain diagonal bays or several different row directions. Compare the result against the aisle and any visible striping. Reject isolated matches again after removing overlaps. Mark inferred occupancy and vehicle types as estimates.

Keep the full parked vehicle envelope clear of traffic, rail tracks, footways, entrances, kerbs, trees and street furniture. Reserve room for vehicles to turn. Verify all four tyre heights on the final collision mesh. Also check the visible surface under the wheels. A supported car may still appear to be parked on grass. Preserve unpaved areas and suppress default stall lines where they conflict with measured rows.

For custom parked props, run `check_parking(faces, envelopes, tyres, keep_clear, margin=0.2, tolerance=0.05)` from [checks.py](../scripts/checks.py). Work in local metres. Provide upward collision triangles from a single road level, one Shapely XY footprint polygon per car, four matching XYZ tyre contact points per car and a list of XY obstacles. Include the full traffic lanes, walking routes, entry and turning envelopes in the obstacle list. Exclude the parked vehicles from the collision triangles. The function rejects separations at or below the margin, missing support and height errors greater than the tolerance. It returns the largest absolute height error. Review overhead clearance and visible surface finishes separately. This optional check runs only when called.

## Junction references and industrial footprints

Keep a stable source identifier for each junction. The same display label may occur at several sites. Compare each point with the nearest tested driving lane and pedestrian route independently. Inspect offsets in the imagery before adding a road. A point can mark a median, a private entrance, a walkway or the centre of a large intersection. Matching a nearby route does not establish its turn permissions or vertical level.

Review industrial structures against imagery and land use. The builder accepts polygon footprints tagged `man_made=storage_tank` or `building=storage_tank` and leaves off residential windows. Supply a single footprint for each shell, retaining the measured outline. Reconcile overlapping building records first. A point gives no radius and is flagged for review. Check inferred heights, roof forms, adjacent service access and the clearance under any overhead structure separately.

## Bus stop equipment

Track a stop as a place to board separately from the stop position in the traffic lane. Reconcile the provider's stable stop code and horizontal offset before assigning street assets. Check the side of the road and level, especially under ramps or near parking entrances. A panorama can be centred on a different road from the one requested. Record the camera and the photographed feature separately.

Use a `bus_stop` point at the centre of the furniture. The importer also accepts `highway=bus_stop` and `public_transport=platform` with `bus=yes` on points. It models the stop flag, roof and bench separately. Set `bench=yes` for a verified bench even when `shelter=no`. Unknown fields trigger a review note and the builder adds only the known equipment plus the stop flag. A shelter tag alone gives no timetable or proof of a particular route.

Check the whole canopy, bench and pole against the footway, stairs, building entrances, parallel lanes and earlier stops. The generic builder checks road, path, building, stop and boundary clearances. It skips cramped or steep sites and adds a review note. Inspect those gaps manually. Also check railings, overhead clearances, signals, trees and parked vehicles on the finished map. When replacing tiled furniture, rebuild affected tiles and verify the old objects have disappeared before packing. Compare saved paths and driving probes before and after.

The generic builder uses non-colliding scenery with unlabelled flags. Keep identifiers and names in the private survey. For a custom layout, record what was omitted, what was reduced to a smaller model and which features are inferred. Check both sides of a roadside sign at street level.

### Duplicate stop signs

A municipal post and a platform can describe the same sign. Import separate observations as a `bus_sign` and a `bus_stop`, both points with the same private `ref`. Keep leading zeroes. Use a stop identifier, never the route number or a shared station name. The builder places platforms first. A single sign shares an existing flag only when the identifier occurs once in each layer, both points have the same closest road on the same side, their separation is at most 15 m and the link crosses no road centreline. This threshold is a screening rule. Check the platform in a street photograph.

Unmatched signs get a review note and a separate placement attempt under the usual clearance rules. A failed platform cannot suppress a sign. Keep roof and bench evidence on the platform. For textured maps, move the matching name panel to the timetable or to the pole below its route plate. Count exported panels by platform. Check the normal of each face and the view from an approaching vehicle.

Inspect the surface under each seat. When extending paving onto a verge, clip the footprint to the original terrain triangles on every affected tile and follow each face in elevation. Preserve the collision layer. Report omitted patches, especially on steep slopes. Inspect the joint between parking bays and the driving aisle as well.

### A stop marker in the road

Compare the original survey points before trying to place a separate sign. A shelter may have space for a panel even when there is no clear spot for another pole. Do not use a displaced candidate pole as evidence of the distance between two sources. Test the case where only a platform fits. Keep conflicting IDs, missing models and repeated codes in the review.

A timetable point may mark the bus on the carriageway. Compare the dated feed to the physical stop, the original mapped point and each intervening road. A point on the opposite side, an ambiguous code or a large offset needs a visual check from both locations. Keep the source offset in the report even when the shelter is confirmed. Pin a reviewed exception to the original feature identity, model and measured footprint. Reject a changed footprint until it is reviewed. Check that there is only one name at the approved site and no second flag at the conflicting location. See [the exported face check](verification.md#name-plates-on-shelters-and-signposts).
