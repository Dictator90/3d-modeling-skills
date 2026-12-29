# Desk phone study

[3D Modeling Skills](../README.md) · [Measurements in JSON](measurements.json)

Two agents independently modeled the same desk phone from the same reference sheet. Each had about twelve minutes. The images below show the original design on the left and the two exported models rendered in Blender.

![Front comparison of the desk phone](images/front.png)

**Reference-Accurate 3D matched the assembled phone more closely.** Look at the gap below the handle and the point where the left earpiece meets the upright. Other placed the receiver higher, but its shape was closer to the front reference once measured separately. Other also used about one third as many triangles.

## Shape and placement

![Front silhouette differences with amber for the reference and teal for the model](images/front_diff.png)

Amber marks areas covered only by the reference. Teal marks areas covered only by the model. Gray shows overlap. Some ambiguous cord regions were excluded.

| Measurement | Reference-Accurate 3D | Other |
| --- | ---: | ---: |
| Front silhouette IoU ↑ | **92.5%** | 85.9% |
| Rear silhouette IoU ↑ | **76.4%** | 71.0% |
| Front mean contour distance ↓ | **9.52 px** | 19.11 px |
| Rear mean contour distance ↓ | **16.35 px** | 20.89 px |
| Front receiver IoU in place ↑ | **84.3%** | 61.3% |
| Front receiver IoU after centering ↑ | 85.8% | **90.9%** |
| Rear receiver IoU after centering ↑ | **89.7%** | 86.8% |
| Key center error, RMSE ↓ | 16.15 px | **12.73 px** |

Intersection over union (IoU) divides the overlapping silhouette area by the combined area. A high score describes agreement in one projection. It says little about hidden geometry or surface finish. Centering the receiver allows translation only, keeping rotation and scale unchanged.

![Close-ups of the receiver and keypad](images/details.png)

The keypad shows why individual landmarks matter. Other placed the key centers closer to the drawing even though its overall front silhouette matched less closely. Both renders have lighter keys and metal trim than the reference.

![Rear housing and cord comparison](images/rear.png)

The rear view exposes a shared error. Both housings extend higher than the drawing. A further pass should check the rear profile against the receiver supports before adjusting the finish.

## Geometry and effort

| Check | Reference-Accurate 3D | Other |
| --- | ---: | ---: |
| First complete model | 2m 05s | 6m 22s |
| Final GLB | 10m 04s | 11m 04s |
| Total including agent checks | 11m 46s | 11m 52s |
| Triangles | 205,840 | 71,774 |
| Meshes with a UV layer / total | 38 / 154 | 63 / 78 |
| Open or non-manifold edges | 0 | 178 |
| Degenerate faces | 0 | 5 |
| Intersecting triangle pairs within meshes | 0 | 1,091 |
| Receiver lift samples with housing overlap | 0 / 101 | 0 / 101 |

Of the 1,091 intersecting pairs in Other, 1,077 were in the coiled cord. Several triangle pairs can represent one visible defect. The UV counts indicate layer presence only. Neither model was verified for texture baking or real-time performance.

## Test conditions and limits

- Two agents using the same underlying model worked in separate folders on one machine. Each received only its assigned workflow, the same sheet and the same brief. Neither received a prior mesh or feedback from the other run. The receiver width was 400 mm.
- Both GLBs were imported without manual corrections into Blender 5.2.2 LTS. The renders use Cycles with matching light and perspective directions. Front and rear azimuths were −27° and 153°, with elevations of 16.4° and 10.2°.
- Each view was aligned by projected receiver width, horizontal midpoint and the lower edge of the feet. Reference masks were traced by hand. Distances use the original measurement resolution, before resizing for these panels.
- Mesh checks welded coincident vertices within 0.001 mm in diagnostic copies. The self-intersection check considered nonadjacent triangles within each mesh. It did not cover every pair of separate objects.
- The receiver moved vertically from 0 to 50 mm in 0.5 mm steps. The test excluded the cable and contacts within the receiver. It can miss complete containment or collisions between samples.
- This is one time-limited comparison from the modeling workflow before packaging. The agents used different modeling tools. The results cannot isolate the effect of the instructions alone or predict performance on another asset.

The package includes the rendered comparisons and selected measurements. The original source scenes and GLBs are outside this distribution.

## Geometry count clarification

The original master GLB has 16 zero-area triangles before diagnostic welding. The table above reports the welded result of zero. The raw triangles occur in two buttons and three sockets. The stored export was not rewritten.
