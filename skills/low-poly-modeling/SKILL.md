---
name: low-poly-modeling
description: Create low-poly 3D models with Blender or portable simplifiers, game meshes, retopology and levels of detail (LODs) from a detailed master. Use for triangle budgets, preserving silhouettes, simplifying repeated parts and preparing a frozen bake target.
---

# Low Poly Modeling

For end-to-end work read the [shared workflow](../../docs/workflow.md) in the full plugin. Resolve the plugin root two directories above this skill. For a skills-only copy without tools, use a full checkout for automation. Treat other skill names as handoffs and use the host's discovery mechanism.

Run `python tools/modeling.py doctor` and `plan` from that root. When Blender must stay closed, pass `--backend portable` to doctor, plan and build. For static GLB assets without Blender, follow the [portable route](../../docs/portable.md) using `build --backend portable`. Skip Blender-specific examples in that case. Record unsupported operations and inspect outputs before accepting them.

Work on copies. Record the source units, dimensions, rest pose, moving groups and closest intended camera. Save an editable version before applying modifiers. Specify whether the requested budget counts exported triangles per asset, per instance or across an assembly.

## Decide what needs geometry before reducing the mesh

Apply this pass to each distinct asset and each moving group in a batch. Preserve the editable high-poly master. Start from the simplest surface that holds the outline, fits and motion at the closest playable view. Treat the triangle budget as a ceiling. A successful simplification command can still leave redundant geometry.

1. Orbit the object and check grazing angles, the underside, the open state and any inspection close-up. Keep actual through-holes, seams with visible gaps, grip clearance, hinges, contacts, deformation loops and removable parts. Keep a projection that casts an important independent shadow or has visible parallax. Record why a small feature needs geometry.
2. **Bake shallow attached relief by default.** Group each inlay, emblem, rivet head, upholstery nail, shallow groove, raised strip or fine bevel with its actual receiving face on the same rigid part. Keep the high detail as a projection source. Remove its mesh and any supporting cuts from the low copy. A raised mark on each side of a box needs a receiver on each side. A working clasp still needs its moving lever, even when its screw heads can be baked.
3. **Rebuild broad faces.** Remove coplanar interior loops, redundant rings, center fans and long slivers inherited from subdivision. For a padded seat, spend segments on the rolled perimeter and use a sparse crown. A flat four-corner center needs one quad before export, two triangles after. Preserve extra loops only for visible curvature, shading, deformation or an interface. Retest the silhouette after each reduction. A generic decimation ratio cannot make this decision for you.
4. Share UVs only for matching shape, finish, grain orientation and projected detail. Rotate repeated legs so the ornament remains on the outside. Bake one representative, then transfer its UVs to the corresponding copies. Reserve separate space for asymmetry, unique wear and lightmaps. See `smart-uv-mapping`.
5. Check every receiver with and without maps. The wireframe should show the supporting surface alone. The baked view should recover the original motif, material boundary and changing highlights under moving light. If a stamp vanishes, projects onto a neighboring rail or appears twice, correct its grouping, cage, texel density or UV orientation and rebake. Retain the smallest necessary shape where maps fail at the intended distance.

For review, show matching high-poly, textured low-poly and reimported low-poly wireframe views. Include the previous wireframe when revising a dense mesh. Report triangle counts, texture sizes, deliberate UV reuse and visible compromises. A single hero render cannot validate the rest of a batch.

## Allocate the budget

Static GLB optimization runs [detail-aware allocation](../../docs/detail-budget.md) automatically. Check `detail_budget` and `baked_relief` in the report. When repeated details must remain independent, use `--keep-parts`. Inspect the worst isolated projections and compare the actual asset from the nearest camera before accepting it.

1. Measure the evaluated source. Identify the largest contributors and features that affect silhouettes, contact, shadows and articulation. Capture front, rear and detail views with consistent cameras.
2. Keep the outer profiles, interface edges and attachment points. Move engravings, shallow holes and fine fillets to maps where the silhouette allows. Keep an actual opening if the camera can see through it. Track details omitted in each variant.
3. For parametric surfaces reduce radial sections and longitudinal samples separately. For a circular section with radius R and n sides, the maximum radial error is R × (1 − cos(π/n)). Project that error at the closest view. Increase samples around bends, tight coils and moving interfaces. Check for self-crossing after the change.
4. For hard surfaces dissolve interior planar edges while preserving material, UV and sharp boundaries. For organic or deforming meshes rebuild loops around joints and test posed silhouettes. Restrict automated decimation to stable regions. Keep mode and threshold in the report.
5. Produce each variant from the same master. Count repeated components and lower the cost of the largest offender first. Avoid padding the count with invisible faces. Preserve named moving groups with real pivots.

## Finish

Plan seams and repeated parts with `smart-uv-mapping`. Freeze the final triangle diagonals and split normals before baking. Check hard edges against UV seams. Rebuild the bake after changes to topology, smoothing, tangent basis or UVs.

Run [prepare.py](scripts/prepare.py) in Blender on independent mesh copies. The helper does not reduce polygons automatically. It freezes the chosen mesh and rejects an over-budget result.

```python
import runpy
tools = runpy.run_path(str(skill_dir / "scripts" / "prepare.py"))
tools["triangulate"](working_copies)
report = tools["inventory"](working_copies, triangle_limit)
```

Here and in the related skills, `skill_dir` is the path to the skill containing the helper. Record per-part counts, editable sources, frozen targets and the differences seen at each intended distance. Confirm final counts on re-import with `game-asset-qa`.
