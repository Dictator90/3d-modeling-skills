# The same phone with and without Blender

![Source, Blender, Meshoptimizer and Python results](images/backend-front.png)

Version 0.5.0 uses [geometry-aware triangle allocation](detail-budget.md). All three workflows started from the same 205,840-triangle static GLB with 154 parts. Each used a cap of 10,000 triangles, three 1024 × 1024 maps and eight AO samples. No manual retopology or touch-up was used. The [hand-authored LOD study](lod-study.md) is a separate experiment.

| Output | Triangles | Front / rear silhouette IoU | Surface error p95 | UV coverage | GLB bytes | Build time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blender 5.2.2 + Cycles | 9,946 | 99.78% / 99.76% | 0.275 mm | 41.61% | 2,494,880 | 161.13 s |
| Portable Meshoptimizer | 9,934 | 99.70% / 99.68% | 0.342 mm | 56.11% | 2,058,748 | 15.72 s |
| Portable Python | 9,944 | 99.71% / 99.65% | 0.525 mm | 56.72% | 1,999,140 | 16.98 s |

Blender achieved the lowest surface and color errors on this model. Meshoptimizer was quickest in this run. Python exported the smallest file. Check the [rear](images/backend-rear.png), [receiver](images/backend-detail.png) and [keypad](images/backend-keys.png) before choosing a variant.

## What changed on the cord

![Before and after on the same camera](images/detail-update.png)

| Cord silhouette IoU | v0.4.0 | v0.5.0 |
| --- | ---: | ---: |
| Blender | 93.52% | 98.35% |
| Meshoptimizer | 92.61% | 97.25% |
| Python | 84.45% | 97.39% |

All three runs reconstructed four circular sweeps and eight turned solids. They projected 86 raised details onto two end caps, leaving 68 parts. In a separate Python run, `--keep-parts` retained all 154 parts at 9,946 triangles. The small dots look softer in the transferred maps. The shoulder highlight and lower brass seam still differ from the original.

![Exported triangles on the receiver, collar and lead](images/topology-detail.png)

Compare [all three exported meshes](images/topology.png). The [whole Blender mesh](images/topology-front.png) shows the tradeoff. The coiled section uses 3,004 triangles and the curved lead uses 452. Long thin triangles remain on the upper housing. The colors distinguish parts in the wireframe only. These are triangulated static game meshes. No quad edit cage or animation rig is included.

## Measurement limits

- Each worker created its own simplified mesh, unique UV atlas, color, tangent normal and packed ORM maps. The portable builds used no Blender APIs or processes. For visual comparison, each exported GLB was imported into the same Blender Cycles studio with fixed camera, lighting and six samples. Wireframe views use a separate diagnostic shader.
- Silhouette IoU is intersection over union of alpha masks at a threshold of 128, without realignment. The cord comparison uses pixels x in [0, 100) and y in [319, 530) of the 800 × 540 receiver render, starting in the top left. This crop measures part of the bend and first coils. It differs from the automatic isolated 64 × 64 checks. The latter flagged 27, 20 and 44 retained parts respectively for inspection, including thin rims and small hardware.
- Mean absolute RGB errors over intersecting front foreground pixels were 2.14, 2.90 and 3.02 out of 255. Render noise contributes to these differences.
- Surface error measures nearest-triangle distance from 100,000 points sampled by area in each direction with seed 42. The reverse p95 values were 0.283, 0.353 and 0.501 mm. Output-to-master p99 values were 0.541, 0.572 and 0.780 mm. Nearby surfaces can mask errors in individual parts.
- No sampled atlas conflicts or degenerate output triangles were detected. After diagnostic welding, all three outputs passed closure and winding checks. These checks do not certify clearance, self-intersection, animation or target-device performance.
- Back-facing normal texels remain a review item. Blender flagged 3,823 covered samples, Meshoptimizer 136 and Python 361. Projection methods and UV footprints differ.
- Times cover one successful local Windows x64 CLI build per worker, including startup, baking, export and re-import. They exclude installation, unsuccessful trials and studio rendering. Some jobs ran concurrently. Times do not establish a general speed ratio.

## Repeat the experiment

Use the [portable setup](portable.md), Node with Meshoptimizer for the second build and Blender for the first. Substitute a local, self-contained master. The original model is outside the distribution. The [recorded measurements](backend-metrics.json) use bl, js and cpu. The [crop scores](detail-metrics.json) also include the previous b4, portable2 and fast results.

```sh
python tools/modeling.py build ../phone.glb --backend blender --triangles 10000 --resolution 1024 --out ../blender
python tools/modeling.py build ../phone.glb --backend portable --simplifier meshoptimizer --triangles 10000 --resolution 1024 --out ../meshoptimizer
python tools/modeling.py build ../phone.glb --backend portable --simplifier fast --triangles 10000 --resolution 1024 --out ../python
```
