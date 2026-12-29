# Three triangle budgets for one desk phone

[3D Modeling Skills](../README.md) · [Measurements](lod-metrics.json)

These measurements and panels use the repeat bake for 0.3.0. Translated duplicates copy frozen triangles from each representative. Motion was retested after GLB import. [Raw metrics](lod-metrics.json) include exact file sizes. The master is the 205,840-triangle model from the [reference study](comparison.md). Here the target is the **3D master**. Every preview was rendered from a fresh GLB import in Blender 5.2.2 LTS using Cycles with the same lighting, camera and framing for that view.

![Four models rendered in the same view](images/lod-front.png)

| Mesh | Triangles | Exported vertices | Front IoU | Rear IoU | GLB size |
| --- | ---: | ---: | ---: | ---: | ---: |
| Master | 205,840 | — | 100% | 100% | 14.19 MB |
| 10K | 10,000 | 7,945 | 99.37% | 99.39% | 1.84 MB |
| 5K | 5,000 | 4,650 | 99.17% | 99.15% | 1.64 MB |
| 2.5K | 2,500 | 2,649 | 98.76% | 98.64% | 1.54 MB |

Silhouette IoU measures the intersection divided by the union of the alpha masks at a threshold of 128/255. Front and rear views use 900 × 860 and 720 × 620 pixels respectively. The metric does not score material quality, surface relief or animation. File sizes use decimal MB.

## Inspect the edges

![Receiver and cord detail on all four meshes](images/lod-detail.png)

The **5K mesh** is a useful starting point for a medium view. The extra radial segments on the **10K mesh** help the receiver rim in close-ups. The **2.5K mesh** shows angular turns on the cord, a faceted earpiece and simplified keys. Reserve it for smaller screen sizes. All three still have narrower highlights and less consistent edge shading than the master.

## What was baked

Each version was rebuilt from the same source dimensions. The number of rings, radial sides and profile sections varied by budget. The grille perforations and small rim details were projected onto the earpiece plates. The smallest version drops socket geometry and some hardware.

Each GLB contains three rigid objects and one material with its own 1024 × 1024 base color, +Y tangent normal and packed ORM set. Repeated translated parts reuse the representative UVs. The three variants have different layouts, so their atlases cannot be swapped. A production LOD chain sharing one texture set would require another UV pass.

![Map rows for the 10K, 5K and 2.5K meshes](images/lod-maps.png)

The 10K and 5K variants each reuse 35 parts. The smallest reuses 17. Distinct UV islands cover 52.2%, 52.6% and 54.6% of the respective atlases before dilation. No unexpected overlaps were detected at sampled texel centers. Padding, irregular shapes and hidden faces leave room for further packing work. The test did not include a separate lightmap UV set.

Projection used a 4.5 mm extrusion, 11 mm ray limit, 5 px dilation and grouped AO with an 18 mm distance. Isolated groups prevent neighboring parts from casting permanent shadows across moving joints. Adjacent coil turns caused back-facing normal projections. The final maps use neutral tangent normals on the coil and on remaining texels with a blue value below 0.49. The tube therefore relies on smooth mesh shading. The raw bakes remain in the test workspace.

## Verification limits

Each export retained its triangle budget, pivot locations, UV channel and material maps. A 0.001 mm diagnostic weld found no open or non-manifold edges. The separate low-poly parts had no detected intersections between nonadjacent triangles within each part. The receiver cleared the stationary housing at 101 samples from 0 to 50 mm. The cord was excluded and remains static. Key geometry is part of the base.

This study did not test a game engine, texture compression, automatic LOD switching or performance on a mobile device.
