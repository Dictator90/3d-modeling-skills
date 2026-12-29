---
name: pbr-texturing
description: Create reusable metallic-roughness materials in Blender or portable GLB exports from baked maps or tileable surfaces. Use for base color, tangent normals, packed ORM, material sharing and glTF texture export.
---

# PBR Texturing

For end-to-end work read the [shared workflow](../../docs/workflow.md) in the full plugin. Resolve the plugin root two directories above this skill. For a skills-only copy without tools, use a full checkout for automation. Treat other skill names as handoffs and use the host's discovery mechanism.

Run `python tools/modeling.py doctor` and `plan` from that root. When Blender must stay closed, pass `--backend portable` to doctor, plan and build. For static GLB assets without Blender, follow the [portable route](../../docs/portable.md) using `build --backend portable`. Skip Blender-specific examples in that case. Record unsupported operations and inspect outputs before accepting them.

## Choose the material layout

Identify wood, metal, paint, stone and other surface types from the references. Preserve the observed grain direction and physical scale. Reuse shared tileable materials or trim strips for repeated surfaces. Reserve unique atlas space for distinct wear, signage or surface relief. Use a single material where practical and keep moving objects separate. Report material slots and exported primitives independently.

| File | Encoding | Destination |
| --- | --- | --- |
| BaseColor.png | sRGB | Principled base color with no scene lighting |
| Normal.png | Linear data, tangent +Y | Normal Map node in tangent mode |
| ORM.png | Linear data | Red occlusion, green roughness, blue metallic |

1. Derive material values from source shaders or measured material behavior. Use masks to separate exposed metal from paint. Keep cast shadows out of the color texture. Preserve the uncompressed source.
2. Check roughness under a large moving light, and verify that the highlight direction matches the reference. Confirm the normal convention at the destination. If a target expects negative Y, invert the green channel exactly once on a separate delivery copy or in the importer.
3. [pbr.py](scripts/pbr.py) builds a Blender material and packs the three images into the blend. It routes AO to the glTF exporter socket. In Cycles the socket is metadata, so let scene lighting handle occlusion. Do not double-darken contact areas.
4. Confirm the texture color spaces, sampler behavior and embedded image references after export. Check the actual compressed texture at distance. File size does not measure video memory.

```python
import runpy
make = runpy.run_path(str(skill_dir / "scripts" / "pbr.py"))["material"]
mat = make(map_directory)
for obj in working_copies:
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for face in obj.data.polygons:
        face.material_index = 0
```

Use a fresh scene for each independent atlas. The example replaces all slots on purpose. Keep separate materials when transparency, two-sided shading or different sampling rules require them. Hand the actual exported file to `game-asset-qa`.
