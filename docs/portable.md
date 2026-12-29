# Static assets without Blender

Use the CPU worker for triangle meshes with opaque PBR materials. It runs locally. No Blender executable, bpy, remote inference, or GPU is required. Reference reconstruction remains an authoring task. Supply measurements, inspect inferred surfaces, and build an editable master before optimization.

## Install

Use Python 3.12 with pip and venv. From a full checkout, choose **one** command and a fresh destination. The second option adds the recommended Meshoptimizer simplifier via an existing Node.js and npm installation.

```sh
python tools/modeling.py setup --portable --venv ../modeling-env
python tools/modeling.py setup --portable --meshoptimizer --venv ../modeling-env
```

Activate the environment (`../modeling-env/Scripts/Activate.ps1` in PowerShell, `source ../modeling-env/bin/activate` in Bash), or use its Python executable directly. The installer uses wheels only. A compatible build of every [dependency](../requirements-portable.txt) must exist for your OS, architecture and interpreter. Node is optional. The tested combination was CPython 3.12 x64 on Windows with Node 24 and meshoptimizer 1.3.0. The Python-only route also ran with Node absent from PATH.

## Start with geometry

Keep originals outside the checkout. For a fitted solid in Bob, first inspect `bob spec`. This small mounting plate is an example of a complete source file.

```text
plate = box(0.16,0.07,0.016) | bevel(vertical,0.009,segs=12)
  | cut(cyl(0.011,0.04,at=(-0.05,0,0),segs=64))
  | mat(color=(0.62,0.27,0.06),metallic=0.8,roughness=0.33)
```

Save it as `../plate.pipe` and run `bob eval --json --out ../plate.glb ../plate.pipe`. Review the dimensions, warnings, hole and volume. A single-part export writes the last part. For assemblies preserve separate components and remove lights and cameras from the GLB before submitting it.

With Python alone, use Trimesh to construct profiles, primitive solids or procedural assemblies. Example in a fresh asset directory:

```python
import trimesh
part = trimesh.creation.cylinder(radius=0.025, height=0.012, sections=96)
part.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
    baseColorFactor=[0.6, 0.25, 0.05, 1.0], metallicFactor=0.8, roughnessFactor=0.33))
with open("knob.glb", "xb") as file:
    file.write(part.export(file_type="glb"))
```

Trimesh exports the coordinates you provide. Keep glTF axes (Y up) and meters consistent between paired meshes.

## Build and inspect

Run these commands from the plugin root, substituting your paths. Each output must be new.

```sh
python tools/modeling.py doctor --backend portable
python tools/modeling.py plan ../plate.glb --backend portable
python tools/modeling.py build ../plate.glb --backend portable --triangles 150 --resolution 256 --out ../plate-game
python tools/modeling.py build ../plate-game/model.glb --backend portable --task inspect --out ../inspection
python tools/modeling.py build ../high.glb ../low.glb --backend portable --task bake --out ../baked
python tools/modeling.py build ../plate.glb --backend portable --profile 3d-printing --out ../print
python -B tools/test_portable.py
```

- `--backend auto` prefers a configured or discoverable Blender. Otherwise it selects portable. An invalid explicit Blender override fails visibly. Select `--backend portable` to skip Blender even when installed.
- For optimization, `--simplifier auto` uses Meshoptimizer when available in this environment, otherwise fast-simplification with a shortest-edge fallback for problematic parts. Force `meshoptimizer` or `fast` for reproducible comparisons. The Meshoptimizer adapter calls Node locally. Advanced users can point `MESHOPT_MODULE` at a trusted meshopt_simplifier.js.
- The worker expects self-contained indexed triangle GLBs. Projection accepts base color and metallic/roughness with repeat addressing on UV0. Convert vertex colors, non-repeat samplers, transformed UVs, layered materials, source normal maps, alpha and emission before projection. Rigs, morphs, moving pivots and vertex animation need separate authoring and testing.
- Optimization welds coincident positions on copies and applies [detail-aware reduction](detail-budget.md). Use `--keep-parts` to prevent transfer of repeated shallow relief to host maps. xatlas makes unique UV charts. This route replaces existing UVs and hard-edge normals. It does not infer duplicate surfaces to stack. Paired baking retains the supplied target triangles and uses the entire source as one projection group.
- Ordinary covered texels sample the closest high-resolution surface. For transferred relief, an additional inward ray can select the visible surface above the host. The worker interpolates source colors, roughness, metallic values and normals. It casts hemisphere rays for occlusion. Closest-surface transfer can select the opposite side of thin details. Inspect facing, seams, silhouette and materials under moving light. AO is per projection group during optimization. Normals use +Y. Tangents are generated from the packed UVs and embedded with the model.
- Check `model.glb`, `BaseColor.png`, `Normal.png`, `ORM.png` and `report.json`. Inspect the round trip, projection distances, back-facing pixels and sampled UV coverage. The grazing count flags nearly perpendicular source normals (absolute tangent-space Z below 0.2). Inspect hole rims, thin trim and highlights even when no back-facing pixels appear. The atlas builder can use a different internal packing size. Coverage refers to the final PNG resolution. Texel-center checks cannot exclude subpixel overlap. Topology counts refer to affected parts after a diagnostic position weld. They do not prove absence of self-intersections.
- Print export converts glTF meters to Z-up millimeters, checks shell closure and winding, and reopens the STL. Review thickness and slicing separately. No .blend file is produced by this worker.
