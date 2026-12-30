---
name: smart-uv-mapping
description: Plan and pack UV layouts with Blender or xatlas for baked or tiled textures. Use to identify stackable parts, choose seam placement and texel density, create trim layouts and audit UV coverage before baking.
---

# Smart UV Mapping

For end-to-end work read the [shared workflow](../../docs/workflow.md) in the full plugin. Resolve the plugin root two directories above this skill. For a skills-only copy without tools, use a full checkout for automation. Treat other skill names as handoffs and use the host's discovery mechanism.

Run `python tools/modeling.py doctor` and `plan` from that root. When Blender must stay closed, pass `--backend portable` to doctor, plan and build. For static GLB assets without Blender, follow the [portable route](../../docs/portable.md) using `build --backend portable`. Skip Blender-specific examples in that case. Record unsupported operations and inspect outputs before accepting them.

## Plan reuse before cutting seams

- Classify each surface as unique, repeating, mirrored or tiled. Share an island only when all sampled channels can be shared. For repeated hardware, bake one representative. Store the copy-to-source map. Exclude duplicates from projection and occupancy checks.
- Opposite sides can share wood grain if orientation and scale agree. Keep the same grain direction along the length of a board. Mirror text, wear, logos and asymmetric normals only when the design calls for it. Rotated or mirrored copies require a tangent-handedness check after engine import.
- If only the color repeats, keep the unique normal or occlusion on a separate layout or use a tiling detail layer. A shared albedo does not justify sharing a contact shadow. Use decals for unique marks if feasible.
- For trim sheets align the long axis with the repeat direction. Allow wrap only on repeatable tiles. For baked lighting supply a separate, unique, padded layout in 0–1 when required. Never copy a stacked channel as a lightmap.

For baked ornament, compare the entire receiving surface and its attached details before sharing an island. Check which side faces outward on each rotated leg or repeating panel. Reuse a representative only when pattern direction, materials, UV handedness and intended shading agree. Keep unique clues, labels, wear and lighting data separate. Confirm the result on the textured assembly.

## Layout and checks

1. Estimate required pixels from the closest viewing distance. Divide visible pixel span by physical length to get a starting pixels-per-unit target. Increase density on readable labels, reduce it under the base. Measure world-space area with transforms accounted for.
2. Split shading discontinuities, hide cuts and straighten repeated strips. Use a longitudinal cut plus end caps on tubes. Split a long strip at stable intervals. Check a numbered grid for stretch, orientation and folded triangles.
3. Pack only the distinct representatives. Choose gutter and dilation for the smallest tested mip. Check actual spacing after packing, including borders. If thin islands have no covered texels, enlarge them or change the layout.
4. In Blender use [atlas.py](scripts/atlas.py) on clean copies. Use the same triangle order for each repeated part. The automatic projection is a starting point for rigid pieces. Supply manually unwrapped objects in `prepared`.
5. Check [coverage.py](scripts/coverage.py) before projection. It samples triangle interiors at texel centers. Record sampled conflicts, geometric area and occupied pixels separately. Subpixel overlaps and gaps require a separate geometric or visual check. Check the final export again after intentional reuse.

```python
import runpy
atlas = runpy.run_path(str(skill_dir / "scripts" / "atlas.py"))
coverage = runpy.run_path(str(skill_dir / "scripts" / "coverage.py"))
atlas["pack"](representatives, resolution=1024, gutter=5, prepared=custom_strips)
owners, audit = coverage["ownership"](representatives, 1024)
if audit["conflict_pixels"]:
    raise ValueError("Inspect unexpected overlaps before projection")
# Assign to a separate copy excluded from the bake.
atlas["reuse"](representative, translated_copy)
```

The reuse helper checks positions and corner order for translated copies. Confirm material equivalence and shading manually. Hand the isolated representatives and their source groups to `texture-baking`.

Freeze representative triangles before making translated mesh copies. Clone the frozen data and apply the translation instead of triangulating matching n-gons independently. If copies already exist, validate the topology and world transform, then compare the final diagonals and tangent handedness before signing off.
