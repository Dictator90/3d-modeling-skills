# Choosing a workflow

Run [modeling.py](../tools/modeling.py) with the host's Python 3.10+ and use paths supplied by the user. Run `doctor` first. Use `doctor --backend portable` to skip launching Blender entirely. Use the Python executable from an activated environment or the host's Python launcher. On Windows try `py -3.12`, on macOS and Linux try `python3`. If Python is missing, offer installation instructions. Bob is optional. Do not silently install, publish, overwrite files or change a global environment.

## Routing

Run `plan` with the input paths and desired profile. It returns an ordered list of skills. Follow that list in the current host, preserving the user's constraints. No text prompt or image is sent to a service by these scripts.

- For photographs or reference sheets, use the reference workflow first. Establish dimensions and camera assumptions before authoring geometry. An existing model can accompany the photos. Do not promise exact hidden surfaces.
- For one master mesh, use the optimization sequence. For two explicitly identified surfaces, pass the high mesh first and low mesh second with `--task bake`. Never infer their roles from filenames.
- For an audit, select `--task inspect`. Do not modify the source. If asked to print, use the 3D printing profile. Check physical scale, wall thickness, tolerances, unsupported regions, separate shells and slicer preview.
- Existing rigs, shape keys, hard articulation, authored UV requirements, alpha, normal-mapped and layered materials require a guided pass. Preserve those inputs and work on separate copies. Check feature agreement before accepting an automated result.

The GLB preflight checks embedded texture references and the UV channel requested by each textured primitive. Texture extensions (including coordinate transforms) require guided review. Blender checks image decoding during import. A successful plan alone does not guarantee a successful bake.

## Profiles

| Option | Default target | Maps | AO samples | Intended review |
| --- | ---: | ---: | ---: | --- |
| mobile | 5,000 triangles | 1,024 | 8 | Small screen and texture cost |
| desktop | 20,000 triangles | 2,048 | 16 | Close-ups and mip changes |
| cinematic | 150,000 triangles | 4,096 | 32 | Surface transitions and highlights |
| 3d-printing | Original mesh | None | None | Millimeter STL and slicer review |

These are starting budgets per asset. Override them to match the brief. The defaults are stored in [profiles.json](../tools/profiles.json). The print path assumes meters in GLB and exports numeric millimeter coordinates. It checks topology, dimensions and triangle count on re-import. STL has no embedded unit. This check cannot establish physical printability.

## Static GLB workers

Use [the CPU route](portable.md) when Blender is unavailable or the user requests independent processing. The portable worker generates GLB and PNG files. The Blender route also saves a native scene. The following examples select automatically.

```sh
python tools/modeling.py plan front.png side.png --profile desktop
python tools/modeling.py build master.glb --out trial --profile mobile
python tools/modeling.py build master.glb target.glb --task bake --out pair --resolution 1024
python tools/modeling.py build master.glb --task inspect --out inspection
python tools/modeling.py build master.glb --profile 3d-printing --out stl-check
```

Use a new directory outside the plugin for every build. The planner inspects GLB headers, embedded resources and declared materials before selecting the worker. Use a self-contained GLB with binary image views. External image and buffer URIs require a guided import. The Blender worker separately checks image decoding, transforms and scene data. The worker starts a separate Blender process with factory settings and disabled auto-execution. A failed operation may leave diagnostics in the output directory. Only a completed operation writes `report.json`. Inspect the report and renders before accepting any result.

For static GLB optimization the worker uses [detail-aware reduction](detail-budget.md) and a newly projected atlas. It flattens transforms to world space and replaces UVs and material slots on the low copies. It does not preserve pivots, transfer existing normal textures, detect stackable duplicates automatically or construct a runtime LOD chain. Use the guided steps for these cases. No atlas sharing is assumed across independent runs.

The two-input bake expects aligned geometry and a triangle count under the selected cap. It projects the assembly as one group. For tightly spaced surfaces, manually define isolated groups and individual projection distances using the baking skill. The Blender optimization and paired bake paths produce `model.blend`, `model.glb`, `BaseColor.png`, `Normal.png` and `ORM.png`. Compare the output to the source under matched cameras and inspect back-facing pixels, missing rays, normal seams, fine features and material response. Review the intended device separately.
