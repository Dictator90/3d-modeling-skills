---
name: texture-baking
description: Bake high-to-low normal, base color and packed ambient occlusion, roughness and metallic maps with Blender Cycles or a portable CPU worker. Use to prepare projection groups, choose ray distances, inspect missed rays and correct baking artifacts.
---

# Texture Baking

For end-to-end work read the [shared workflow](../../docs/workflow.md) in the full plugin. Resolve the plugin root two directories above this skill. For a skills-only copy without tools, use a full checkout for automation. Treat other skill names as handoffs and use the host's discovery mechanism.

Run `python tools/modeling.py doctor` and `plan` from that root. When Blender must stay closed, pass `--backend portable` to doctor, plan and build. For static GLB assets without Blender, follow the [portable route](../../docs/portable.md) using `build --backend portable`. Skip Blender-specific examples in that case. Record unsupported operations and inspect outputs before accepting them.

## Prepare a disposable scene

Keep the native master and unmodified low mesh. Match rest pose, units and scale. Freeze triangle diagonals and shading. Check the target UV channel and exclude stacked copies. Keep source UVs and image dependencies intact.

Build explicit source-to-target groups. Include small relief geometry such as grille holes with its backing. Split touching pieces or translate both sides of each group together on temporary copies. Isolated AO then covers only the group. Never bake removable objects or moving contacts permanently into the surface unless requested.

## Project small relief onto its support

Check the entire projected outline of each feature against its receiver. A shallow crest extending past a rim will be clipped even if every texel on the rim has a valid hit. Keep the exposed outline in geometry. For a fully contained repeated crest, first allocate more pixels to one shared island and check the smallest readable stroke at the intended mip level before increasing the whole atlas.

Use the `low-poly-modeling` feature decisions. Record which high details feed each low surface. Check the footprint against the panel in the correct local frame. Select a receiver by surface coverage and motion, since the nearest object may be a narrow molding. Include the backing and all attached source materials in that projection. Keep the low surface continuous underneath. Use separate temporary cages for opposing faces or nearby hardware when rays cross. Keep clear glass and transmissive parts on appropriate materials.

Transfer the design to base color, roughness and metallic as well as tangent-space normals. A sharp, flat-topped stamp with vertical walls may contribute no rim to a perpendicular normal bake. Check the rim under raking light. Use a bevel on a disposable projection copy or derive a filtered edge normal from measured height when needed. Preserve the original silhouette. Sample fine marks above delivery resolution when aliasing is visible, downsample in the correct color spaces and renormalize tangent normals. Record raw misses, repaired borders and unresolved pixels separately. Padding cannot restore a missing design.

## Project

[project.py](scripts/project.py) supports opaque, direct Principled materials with a single active output and UV-driven textures. It changes scene selection, render settings, target slots and source material assignments. Use copies with independent data. Inspect unsupported procedural coordinates or layered shaders first. For position-dependent texturing, freeze mapping before separating groups.

```python
import runpy
baker = runpy.run_path(str(skill_dir / "scripts" / "project.py"))
# One joined, triangulated target and its aligned high sources in an isolated scene.
output.mkdir(parents=True, exist_ok=False)
images = baker["bake"](target, sources, output, resolution=1024,
    extrusion=0.003, ray_limit=0.010, margin=5, ao_distance=0.015, samples=8)
```

Dimensions above are examples in scene units. Measure the greatest source offset and the nearest unwanted surface. Use the smallest safe cage. If those intervals conflict, split the group or supply a custom cage in Blender. The helper uses **Selected to Active**, tangent-space +Y normals and emission passes for base color and packed ORM. Choose dilation smaller than half the measured island spacing.

## Inspect

- Compare masked bake coverage with the target UV raster. Black color alone cannot distinguish a missed ray from a black surface. Bake a white source pass for an unambiguous hit test.
- Check normal direction on cylindrical parts, thin walls and coils. Scan the blue channel for back-facing projections, inspect the corresponding mesh region and rebake locally. When the source has no useful relief and rays cross adjacent surfaces, a neutral tangent normal on that region can be preferable. Keep the raw pass and document the exception.
- Inspect seams, clipped bevels, padding, AO noise and mip behavior at the intended distance. Compare a clean high render and a baked low render with identical lighting and framing.
- Keep the accumulated results, settings and paths. Supply maps to `pbr-texturing`. A UV, tangent, triangulation or cage change requires a fresh bake.

## Projection groups

Call isolate on temporary source/target groups with the same extrusion, ray_limit and ao_distance values used in bake. It validates every group, centers the combined bounds and checks the clearances. Use restore in a finally block while the original object handles remain valid. Bake on joined duplicates if joining would invalidate the saved handles. The direct Principled source must feed the active Cycles output. A disconnected surface, unsupported graph or missing required color space produces an error.
