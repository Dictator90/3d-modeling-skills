# Motion evidence and swept-clearance matrix

For reference-matched props with hinges, sliders, cranks, moving papers, pockets, clothing morphs, or removable parts, static silhouette and manifoldness are necessary but insufficient. Perform actual evaluated-geometry checks in multiple poses. Never promise a functional calculation, cloth simulation, rigid-body solver, or engine runtime without implementing and testing that claimed function.

## Motion evidence map
- Identify each movable part, its pivot/axis, local parent, permissible range, and observable named key stages. Reference images can contradict each other (e.g. hinge sides). Choose a coherent mechanism from the primary view, transparently document conflict.
- Separate intentionally joined/touching parts from prohibited overlap groups; define before testing. Keep a ledger: part A, part B, interaction class, required clearance, frame/subframe, actual measured result, remedial action. Avoid blanket claims that all meshes are collision-free.
- Use real mesh poses for closed, unlatching, opened, extracted and placed stages as applicable. Include a contact sheet or animation from the actual source/verified import.
- Morphing cloth/paper uses evaluated deformed vertices, not base topology. Check self-overlap among nonadjacent triangles on the main surface; separately check lining, trim, clasp, pouch and any intended stitching/contact. Thickness and continuous shell orientation matter.

## Swept geometry matrix and discrete clearance map
Use world-space triangle BVHs on evaluated object geometry. Label groups with exact mesh names; include all relevant shells, rails, interior obstacles, paper/flap and moving assemblies, using semantically relevant pairs rather than redundant overlap of intentionally connected hardware. Check every integer frame and finer substeps around fast motion or close contacts; report the number of samples and specific pairs. Surface overlap alone may miss complete containment or instantaneous collisions between samples. If a positive separation is required, use signed distances/containment checks plus adaptive or continuous collision detection. This check is not physics simulation or real-world engineering.

Bundled read-only Blender helper:

```bash
blender -b --python scripts/rig_clearance_qa.py -- --self-test
blender -b master.blend --python scripts/rig_clearance_qa.py -- clearance-manifest.json clearance-report.json
```

Manifest example (exact object names, replace with real scene names):
```json
{
  "start": 1,
  "end": 168,
  "step": 0.5,
  "groups": {
    "door": ["Door mesh", "Door front plate"],
    "stationary": ["Cabinet side L", "Cabinet side R", "Shelf"],
    "paper": ["Hidden card"],
    "pouch": ["Pocket shell", "Pocket rolled seam"],
    "cloth": ["Double-layer fabric shell"]
  },
  "pairs": [
    {"name":"door versus cabinet", "a":"door", "b":"stationary"},
    {"name":"insert versus pocket", "a":"paper", "b":"pouch"}
  ],
  "self_groups": ["cloth"]
}
```

The helper evaluates mesh geometry with deformations, creates a per-sample matrix of pair intersections, fails on missing/empty mesh groups, restores current frame, and does not modify or save the source. It excludes shared-vertex triangles for self-check. For intentionally touching parts, don't silently omit all related interactions: explicitly identify intended seams in the ledger and still test relevant forbidden pairs. It records counts, not continuous minimum distance. A clean sampled matrix is not a guarantee of no future collision.

## Repair trajectory rather than disguise it
- If a card crosses a folded pocket rim, step it out in two sensible stages: first lift clear of the seam, then translate outward. If a drawer collides, revise actual pivot/guide and trajectory; don't hide overlaps with transparency or crop.
- If paper must slide while a cover opens, use a calibrated axial cross-section as an additional motion-space evidence map. Project actual paper and lid section profiles through the hinge trajectory. Keep separate controlled longitudinal-forward and vertical/drop morph controls; define a bounded grid of allowed combinations for each sample. Use dynamic programming over collision-free candidates with a continuity/smoothness cost and explicit endpoints. This is a staged constrained animation method, not general collision physics. Then test every actual evaluated mesh frame, including intermediate poses, with the original 3D pair matrix; do not rely solely on 2D section separation. Reject unsmooth jumps or invalid final states.
- For cloth, interpolate physically coherent poses with continuous intermediate shapes; if a linear morph produces self-crossing folds, add qualified intermediate poses that progressively release the curled hem, recompute thickness/normals, and repeat sampled checks.

## Portable coordinated clips
A DCC may export independent node or morph channels as separate glTF clips. Inspect animation names, target node/path, sampler references, and range; a coordinated mechanism must actually play with all channels concurrently. Where needed, construct an additional combined sequence by concatenating synchronized clip samplers and offsetting each clip's channel sampler IDs; preserve validated accessors and binary data. Reject duplicate node/path targets in one combined clip; do not merge unrelated animations on different timing conventions. Retain independent clips if useful. Re-import the **final** GLB and select the intended coordinated clip, compare sampled world transforms of each pivot and representative child or evaluated mesh bounds against master at matching normalized times. Compare shape key names, number of triangles, materials and preserved images. Account for vertex duplication at UV/material seams; compare bounds or matched geometry, not raw vertex array count. Separately test FBX where required; note differences in supported animation formats. No engine-specific claim without a real runtime test.

## Diagnose failed samples

If a moving part intersects a housing, inspect its rest offset and the transition between directions. Retest the evaluated path with finer steps around suspect frames. Record which parts were excluded and why.
