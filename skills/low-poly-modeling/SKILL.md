---
name: low-poly-modeling
description: Create low-poly 3D models with Blender or portable simplifiers, game meshes, retopology and levels of detail (LODs) from a detailed master. Use for triangle budgets, preserving silhouettes, simplifying repeated parts and preparing a frozen bake target.
---

# Low Poly Modeling

For end-to-end work read the [shared workflow](../../docs/workflow.md) in the full plugin. Resolve the plugin root two directories above this skill. For a skills-only copy without tools, use a full checkout for automation. Treat other skill names as handoffs and use the host's discovery mechanism.

Run `python tools/modeling.py doctor` and `plan` from that root. When Blender must stay closed, pass `--backend portable` to doctor, plan and build. For static GLB assets without Blender, follow the [portable route](../../docs/portable.md) using `build --backend portable`. Skip Blender-specific examples in that case. Record unsupported operations and inspect outputs before accepting them.

Work on copies. Record the source units, dimensions, rest pose, moving groups and closest intended camera. Save an editable version before applying modifiers. Specify whether the requested budget counts exported triangles per asset, per instance or across an assembly.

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
