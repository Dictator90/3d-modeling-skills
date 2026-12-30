---
name: game-asset-qa
description: Verify a finished 3D asset, game-ready mesh or GLB against a source model. Use for budget checks, mesh and UV diagnostics, PBR references, motion sampling, LOD comparison and delivery reports.
---

# Game Asset QA

For end-to-end work read the [shared workflow](../../docs/workflow.md) in the full plugin. Resolve the plugin root two directories above this skill. For a skills-only copy without tools, use a full checkout for automation. Treat other skill names as handoffs and use the host's discovery mechanism.

Run `python tools/modeling.py doctor` and `plan` from that root. When Blender must stay closed, pass `--backend portable` to doctor, plan and build. For static GLB assets without Blender, follow the [portable route](../../docs/portable.md) using `build --backend portable`. Skip Blender-specific examples in that case. Record unsupported operations and inspect outputs before accepting them.

## Define the acceptance criteria

Record the triangle and material budget, units, required formats, pivots, UV channels, moving parts, texture conventions, target views and device. Name the items outside scope. Keep measured, visually reviewed and untested items separate.

## Verify the actual delivery file

1. Save the editable source first. Open an empty scene and import the exported file. Compare world bounds, axes, rest transforms, parent hierarchy, winding and object names. Count exported vertices as well as triangles. UV and normal splits can raise vertex counts.
2. Run [inspect_asset.py](scripts/inspect_asset.py) from Blender. Supply static evaluated mesh copies. Inspect the raw mesh first. For split export vertices, optionally diagnose seams with a documented, scale-appropriate weld on a temporary copy. A weld can hide intentional boundaries or merge adjacent surfaces.
3. For each atlas, check texture paths, channel meanings, color spaces and normal orientation. Count unintended UV overlaps separately from intentional stacking with `smart-uv-mapping`. A layer count alone cannot show valid mapping. Sample small islands at reduced mip levels.
4. Test moving parts through the actual range. Declare the collision pairs, excluded contacts and sample count. Surface overlap can miss containment or collisions between samples. Test rigged or deforming parts with evaluated meshes at each frame.
5. Render the master and each variant at the same camera, scale, lighting and exposure. Compare silhouettes, close-up highlights, thin gaps, normal seams and material changes. Record the worst local differences. Select each LOD at its intended screen size. Never equate silhouette overlap with overall quality.

```python
import runpy
checks = runpy.run_path(str(skill_dir / "scripts" / "inspect_asset.py"))
export = checks["glb_summary"](file_path)
raw = checks["mesh_report"](imported_meshes)
assert raw["triangles"] == export["triangles"] <= budget
# Example only for a rigid lift in a meter-scale scene.
hits = checks["sample_lift"](stationary, moving, (0, 0, 0.05), 101)
```

The GLB helper counts indexed triangle primitives once per stored mesh. Compare instance counts separately if a mesh is reused. It checks declared texture slots, not the sampled pixels. Run a real import to verify data and inspect the resulting materials.

## Check the cost of the visible detail

For each distinct model in a batch, compare the exported wireframe, untextured mesh and baked result at the same camera. Flag dense radial fans on flat centers, support loops on straight spans, hidden decoration meshes, and relief retained both as geometry and as a bake. Verify that every intended mark appears on the correct facing surface at the target mip level. Inspect moving groups separately. If a small projection survives, document its effect on silhouette, contact, shadow, motion or inspection. Recheck the exported mesh after the fix. Report which views were inspected visually and which assets only passed automated checks.

## Report

Provide a per-variant table, the source and export paths, map settings, known defects and same-camera comparisons. State whether the engine and target hardware were tested. Never infer frame time, draw calls or texture residency solely from file size.

## Reporting conventions

Use report=True in sample_lift to record fixed and moving object counts, translation and samples checked. Groups must be nonempty and disjoint with at least two samples. Re-run the lift after importing the actual file. Top-level geometry counts and raw describe unmodified world-space triangles. The welded block reports topology on a separate diagnostic copy. The area threshold defaults to 1e-14 squared scene units. exported_vertices counts unique POSITION accessor records. primitive_position_records counts shared data again per primitive. Neither is a GPU memory estimate.
