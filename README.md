# 3D Modeling Skills

**Universal AI Agent Skills for 3D Asset Creation**

Build an editable model from references or optimize a high-poly asset you already have. Six skills cover modeling, UV layout, baking, materials and inspection. Static GLB processing runs with or without Blender.

[Install for your agent](docs/agents.md) · [Work without Blender](docs/portable.md) · [Compare three workflows](docs/backend-study.md)

Codex, Claude Code and Gemini CLI have native integration files. Workspace entry points are available for Cursor, GitHub Copilot and OpenCode. See the [verification table](docs/agents.md) for what was tested.

| Skill | What it does |
| --- | --- |
| [Reference-Accurate 3D](skills/reference-accurate-3d/SKILL.md) | Match profiles, details and moving parts to references |
| [Low Poly Modeling](skills/low-poly-modeling/SKILL.md) | Plan levels of detail, rebuild profiles and freeze triangles |
| [Smart UV Mapping](skills/smart-uv-mapping/SKILL.md) | Reuse matching surfaces and measure atlas coverage |
| [Texture Baking](skills/texture-baking/SKILL.md) | Project color, tangent normals and packed ORM from the master |
| [PBR Texturing](skills/pbr-texturing/SKILL.md) | Connect the maps and embed them in a Blender material |
| [Game Asset QA](skills/game-asset-qa/SKILL.md) | Check the export, including triangle counts, UVs and clearances |

## Start here

Run `python tools/agents.py` to discover local agent CLIs. For the portable workflow, [set up its environment first](docs/portable.md). From the repository or extracted plugin root, use a local Python 3.10+ interpreter for planning. Replace `python` with `py -3.12` on Windows or `python3` on macOS and Linux as needed.

```sh
python tools/modeling.py doctor
python tools/modeling.py plan master.glb --profile mobile
python tools/modeling.py build master.glb --profile mobile --out ../phone-test
```

Use your actual input path and a new output directory. The planner routes photos, source models, paired bakes, inspections and print jobs. The default worker uses Blender when discoverable. Choose `--backend portable` for the CPU workflow or `--backend blender` for Cycles. Reference authoring and complex assemblies use the guided skills. [Read the profile defaults, examples and limitations](docs/workflow.md).

The detector checks PATH, common Blender locations, the running Python environment and installed numerical packages. Set `BLENDER_BIN` or `BOB_BIN` for custom locations. Use `python tools/modeling.py --blender PATH doctor` to test an explicit executable. Bob detection checks executable presence only.

The optional numerical tools can be installed into a **new** environment outside the plugin with `python tools/modeling.py setup --venv ../modeling-env`. Use Python 3.12 with venv and pip support. Activate the new environment before running numerical checks. The installer uses binary wheels and never overwrites an existing environment.

## Blender and portable results

![Three automatic builds from the same phone under identical lighting](docs/images/backend-front.png)

Version 0.5.0 adds [detail-aware optimization](docs/detail-budget.md) to both workers. At the same 10,000-triangle cap, the Python build improved cord silhouette IoU from 84.45% to 97.39%. Blender reached 98.35%. These are local measurements on one asset. [Inspect the renders, wireframes, surface errors and limitations](docs/backend-study.md).

## High poly to baked meshes

![One master and three baked low-poly models under identical lighting](docs/images/lod-front.png)

The 5,000-triangle variant retained **99.17% front silhouette IoU** against the 205,840-triangle master. [Compare close-ups, baked maps and limitations](docs/lod-study.md).

## Modeling from a reference

![Desk phone reference, Reference-Accurate 3D and Other under matched lighting](docs/images/front.png)

In this desk phone study, Reference-Accurate 3D matched **92.5%** of the front silhouette by intersection over union. Other reached **85.9%** with fewer triangles and more precise key placement. [See the rear view, close-ups, overlays and test conditions](docs/comparison.md).

## Try it

The examples use Codex skill names. Use the corresponding skill in your agent.

Attach a reference sheet and give your agent a known dimension if you have one.

> Use $reference-accurate-3d to build this desk phone in Blender. The receiver is 400 mm wide. Keep it movable. Show a clay render next to the reference, check the lift and re-import the GLB to verify its scale.

For an existing model, attach the source file and the target view.

> Use $reference-accurate-3d to compare this revision with the previous one. Keep the camera fixed. Check the handle profile, the gaps around the hinges and the location of each fastener. Show me the differences before changing the mesh.

For a high-poly source, specify the budgets, texture size and intended use.

> Use $low-poly-modeling and $smart-uv-mapping to create 10,000, 5,000 and 2,500 triangle variants. Use $texture-baking and $pbr-texturing for 1024 px maps. Run $game-asset-qa on the exported files and compare the same close-up across all variants.

Use the guided workflow when the asset needs custom topology, instancing, pivots or projection groups. The numerical tools listed below are separate from Blender’s bundled Python.

## Install from a local checkout

Use a Codex CLI with `codex plugin` support. Clone the repository first.

```sh
git clone https://github.com/Dictator90/3d-modeling-skills.git
cd 3d-modeling-skills
```

From the repository root, run these commands in PowerShell.

```powershell
codex plugin marketplace add (Get-Location).Path
codex plugin add 3d-modeling-skills@modeling-tools
codex plugin list --json -m modeling-tools
```

In a POSIX shell, replace `(Get-Location).Path` with `"$PWD"`. Start a new Codex session and invoke `$reference-accurate-3d`. Keep the checkout in place as the local marketplace source.

The checkout includes a local marketplace at `.agents/plugins/marketplace.json`. A standalone plugin archive contains the plugin itself and omits the marketplace. For local CLI installation, use the checkout. See the [plugin packaging guide](https://developers.openai.com/plugins/build/plugins) for host integration.

## Tools and dependencies

The plugin supplies instructions and scripts. It does not install Blender, download models or start a service. The host needs access to the files and tools you want to use.

| Task | Tool |
| --- | --- |
| Static GLB optimization, UVs, PBR baking, inspection and STL | [Portable CPU tools](docs/portable.md) or Blender |
| Editable Blender scenes, studio rendering and motion checks | Blender, tested with 5.2.2 LTS |
| Track revisions and detect regressions | Python 3.10+ standard library |
| Compare masks, fit sections and measure curvature | Python 3.12 with the [tested dependencies](requirements.txt) |
| Create dimensioned solids or repeated parts | Optional Bob CLI with `bob spec` and `bob eval` |

For the numerical tools, activate an isolated Python 3.12 environment and run `python -m pip install -r requirements.txt` from the repository root. Blender uses its own Python for motion checks.

## How a review works

1. **Register the views.** Set scale, camera and crop. Mark the parts that the references leave ambiguous.
2. **Check the shape.** Compare clay renders, silhouettes and named features. Measure small details separately so a good outline cannot hide a misplaced part.
3. **Test the assembly.** Inspect the evaluated mesh at rest and through its range of motion. Record the pairs checked and the number of samples.
4. **Verify the export.** Re-import the file and inspect scale, axes, pivots, geometry and material assignments. Record any untested requirements.

The scripts need prepared inputs such as masks, feature traces or named mesh groups. A single photo leaves hidden surfaces uncertain. The workflow records those assumptions alongside the measurements.

[Skill instructions](skills/reference-accurate-3d/SKILL.md) · [Image comparison](skills/reference-accurate-3d/references/modeling-workflow.md) · [Cross-sections](skills/reference-accurate-3d/references/section-family.md) · [Fabric folds](skills/reference-accurate-3d/references/cloth-fold-maps.md) · [Motion](skills/reference-accurate-3d/references/motion-clearance.md) · [Review plans](skills/reference-accurate-3d/references/staged-review.md)

## Run the checks

For portable builds run `python -B tools/test_portable.py`. For agent packaging run `python -B tools/test_agents.py`. With Blender and the numerical dependencies available, run `python -B tools/check.py` from the plugin root for the full suite including CLI and negative tests. The following commands run individual checks with Blender on PATH.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python skills/game-asset-qa/scripts/test_pipeline.py
cd skills/reference-accurate-3d
python -B scripts/test_review.py -v
python scripts/reference_qa.py self-test
python scripts/fit_cross_sections.py self-test
python scripts/directional_curvature.py self-test
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/rig_clearance_qa.py -- --self-test
```

These checks use synthetic fixtures. The [desk phone study](docs/comparison.md) documents a separate modeling run.

## License

Maksim Bezvodinskikh releases the original code and instructions under [MIT](LICENSE). You may distribute the illustrations, renders and icons with the plugin and its documentation. Independent reuse or distribution of the artwork requires separate permission. See the [artwork terms](NOTICE.md).
