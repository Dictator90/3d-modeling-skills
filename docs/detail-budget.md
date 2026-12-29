# Detail-aware optimization

Run `python tools/modeling.py build master.glb --triangles 10000 --resolution 1024 --out ../game`. The Blender and portable workers use the same analysis during static GLB optimization. Set `--backend portable` for a Blender-free build. Supply a new output directory for each run.

## What changes

- Each mesh gets a share of the triangle cap according to its spatial extent, source complexity, integrated edge angles, surface area and, where available, path length relative to radius. These are geometry heuristics. They do not know which parts matter to gameplay or which camera the player will use.
- Uniform circular sweeps with two identifiable cap boundaries and regular rings can be rebuilt along the measured centerline. The resampler spends more sections at bends and transports the cross section along the curve. A second detector retains the turning points of circular solids with a common axis, equally sampled rings and one radius per level.
- The worker uses its regular reducer for irregular parts, unsupported profiles and budgets too small for a reconstruction. A single merged mesh does not expose a separate budget for each logical piece. Keep important parts separate in the master.
- When reduction is needed, groups of at least four similar shallow round solids on a single circular end cap can transfer to the host maps. The detector checks size, thickness, estimated volume, support, orientation and repetition. It can mistake decorative hardware for functional parts. Projected relief loses its independent silhouette and may disappear in lower mip levels.

Use **`--keep-parts`** with `plan` or `build` for optimization when switches, fasteners or other details need independent geometry. The option disables relief transfer. It does not preserve original triangle counts or pivots. A paired bake uses the supplied target instead. Print and inspect jobs never use this optimizer.

## Inspect the result

1. Read `report.json`. The `baked_relief` list names the original parts and their host. Under `detail_budget`, compare each retained part's source count, assigned limit, actual triangles and method. The limit is a local target. The asset cap applies to the whole export. An already-small portable input can bypass reduction entirely.
2. Check entries marked `review`. The worker projects each isolated part before and after reduction into the same local 64 × 64 frame in the XY, YZ and XZ planes of that worker. It skips edge-on views thinner than one pixel. An IoU below 0.90 in any measured view, or no measurable view, prompts review. Subpixel ridges and thin rings can produce noisy scores. A high score cannot certify contact, solid topology, material transfer or motion.
3. Reimport the GLB and compare the closest intended camera with a render of the master. Check seams at collars, the inside of bends, shadows at supports and the smallest transferred details. If relief is too soft, compare a second build with `--keep-parts`. If the silhouette still fails, raise the budget or supply a guided low mesh.

The [desk phone study](backend-study.md) records before and after renders with identical cameras. The regression fixtures in `tools/test_detail_budget.py` require only NumPy.
