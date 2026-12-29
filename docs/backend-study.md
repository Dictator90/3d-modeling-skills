# The same phone with and without Blender

![Source, Blender, Meshoptimizer and Python results](images/backend-front.png)

One static 205,840-triangle GLB, 154 parts, a cap of 10,000 triangles, three 1024 × 1024 maps and eight AO samples per workflow. All three builds started from the master. No manual retopology or touch-up was used. The older [hand-authored LOD study](lod-study.md) is a separate experiment.

| Output | Triangles | Front / rear silhouette IoU | Surface error p95 | UV coverage | GLB bytes | Build time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blender 5.2.2 + Cycles | 9,848 | 99.66% / 99.64% | 0.663 mm | 43.18% | 3,062,312 | 183.22 s |
| Portable + Meshoptimizer | 9,898 | 99.55% / 99.55% | 0.538 mm | 54.77% | 2,191,392 | 14.80 s |
| Portable + Python simplifier | 9,864 | 99.21% / 99.04% | 0.967 mm | 54.65% | 2,190,020 | 15.41 s |

**Blender** gave the closest silhouettes and lowest color error on all four views. It also produced an editable scene. **Meshoptimizer** gave the smallest 95th-percentile surface distance and the fastest build in this run. The brass trim and receiver highlights still differ. The **Python-only** route preserved the overall form with larger errors on the cord, feet and receiver ends. Check the [rear](images/backend-rear.png), [receiver](images/backend-detail.png) and [keypad](images/backend-keys.png) before choosing a variant.

## How to read the measurements

- Each worker created its own simplified mesh, UV atlas, color, tangent normal and packed ORM maps. The portable builds used no Blender APIs or processes. For visual comparison only, every finished GLB was imported into the same Blender Cycles studio with fixed camera, lighting and six samples. The PNGs are evaluation renders. No generative image reconstruction was used.
- Silhouette IoU is intersection over union of the alpha masks at a threshold of 128, without per-object realignment. Color error is mean absolute RGB difference on intersecting foreground pixels in the final 8-bit renders. Front errors were 2.62, 3.05 and 3.57 out of 255 respectively. Render noise contributes to these differences.
- Surface error is the distance from a point on the output mesh to the nearest triangle on the master. We sampled 100,000 points by area in each direction with seed 42. The reverse p95 values were 0.663, 0.533 and 0.968 mm. At p99 the output-to-master values were 0.681, 0.785 and 1.518 mm. Close surfaces can mask errors in individual parts.
- No sampled atlas conflicts or degenerate output triangles were detected. After diagnostic welding, the three outputs passed closure and winding checks. The original had 16 zero-area triangles. No rig, animation, engine performance, independent moving part clearance or self-intersection guarantee is implied.
- Back-facing normal texels remain a review item. The Blender pass flagged 4,129 covered samples, Meshoptimizer 449 and Python 835. The two projection methods and UV footprints differ. These counts are diagnostics, not a quality ranking.
- Times cover one successful local Windows x64 CLI build per worker, including startup, baking, export and re-import. They exclude dependency installation, unsuccessful trials and studio rendering. One sample per workflow cannot establish a general speed ratio.

## Repeat the experiment

Use the [portable setup](portable.md), Node with Meshoptimizer for the second build and Blender for the first. Substitute a local, self-contained master. The original phone model is outside the distribution. The [recorded measurements](backend-metrics.json) use the run labels b4 (Blender), portable2 (Meshoptimizer) and fast (Python).

```sh
python tools/modeling.py build ../phone.glb --backend blender --triangles 10000 --resolution 1024 --out ../blender
python tools/modeling.py build ../phone.glb --backend portable --simplifier meshoptimizer --triangles 10000 --resolution 1024 --out ../meshoptimizer
python tools/modeling.py build ../phone.glb --backend portable --simplifier fast --triangles 10000 --resolution 1024 --out ../python
```
