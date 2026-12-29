# Practical reference matching for hard-surface props

## Calibrate a repeatable comparison
Use a reference-crop manifest with filename, original crop rectangle, intended view, image size, projection, unit scale, fit anchors, geometry anchors, held-out anchors, and uncertain regions. Camera matching is a fit of image projection, not reconstruction of hidden geometry. A perspective image and an ortho drawing need separate cameras; scale using physical measurements if provided. With multi-panel concept art, don't force one 3D shape to match mutually incompatible projections.

In Blender, project evaluated world-space vertices with `bpy_extras.object_utils.world_to_camera_view(scene, camera, point)` and convert normalized xy to pixel xy: `x = u * width`, `y = (1-v) * height`. Use the actual render dimensions (including percentage scale), crop and pixel aspect. Don't assume every projected vertex is visible: render a depth-tested part-ID/mask for occlusion. Use camera-view normal shader/appropriate normal pass with a documented RGB mapping and no display look changing the encoded data. For geometric crease masks, project visible actual edges with material-boundary or dihedral-angle labels. Render normal and silhouette without lighting or background gradients. Render original and edited geometry using one frozen scene/camera.

## Hard-surface construction
1. Establish symmetric axes and assembly dimensions with primary view; constrain center planes, pivots and interfaces.
2. Trace meaningful cross sections at extrema, starts/ends of bends, tapers, facet junctions and where curvature changes. Interpret cross sections as circles only where supporting evidence exists. Use rings with consistent ordering and vertex correspondence; subdivide selectively only where the reference is smooth.
3. For a faceted handle with circular end cups, transition between the ring counts explicitly with aligned landmarks/sectors; a broad plane should remain broad and planar, not a staircase of beveled rings. Share topology around joints, avoid overlapping decorative volumes masquerading as a unified mesh. Check face orientation, normals, edge continuity and count connected vertex/face islands after export. Confirm whether the apparent line is a crease, material inlay seam, or highlight before cutting.
4. For an ornamented column, compare repetitive modules and symmetry separately; duplicate identical geometry consistently, use UV stacking only when appearance and tangent orientation allow it. Keep unique lighting UV islands where needed. Normal bake is not a silhouette substitute.
5. For a smooth shape, use curvature profiles and controlled supporting loops; do not infer thickness or hidden structure from lighting alone. Keep uncertainty explicit.

## Diagnostic sequence
A silhouette can match while plane angles and edges are wrong. Put every key named feature in a ledger:
`feature | reference evidence | view/ROI | confidence | baseline | revision | target | next action`.
Separate held-out points from all fit points, not chosen after seeing the result. For partial occlusion use only visible portions of each feature; for missing or extra parts, mark failed/missing instead of quietly excluding them.

Example of a valid retrospective: on a reference-matched curved hard-surface receiver, a held-out top-contour sample yielded about 22.09 px RMSE before reconstruction and 3.66 px after, at ~802 px visible width; a directional crease diagnostic improved 13.55 to 2.54 px while localized shoulders still differed (18.55 and 9.52 px). The second version was closer, not an exact copy. The connected mesh and re-imported triangle counts were valid, while rest contact still intersected supports. These are distinct acceptance gates.

## Bundled helper
Run with Python 3 plus NumPy, Pillow and SciPy already available in the DCC or an isolated authorized environment. No downloads or global changes are needed by the helper. Install dependencies only with the applicable permission.

```bash
python scripts/reference_qa.py gradient reference.png candidate-image-edges.png
python scripts/reference_qa.py compare qa-manifest.json qa-result.json
python scripts/reference_qa.py self-test
```

All inputs to compare must be prepared/registered by the modeling agent. Maps are white foreground on black, same resolution; threshold >= 128. Use one isolated **actual model** edge mask per named feature; isolate via explicit ROI/feature render. Trace reference coordinates in image pixels, with polylines split at occlusions. `compare` never optimizes camera, aligns images, estimates depth, or changes the mesh. Coordinates are `[x,y]` in top-left pixel origin; image size is `[width,height]`. File paths in the manifest are relative to the manifest directory (absolute paths accepted for local files). Example:

```json
{
  "image_size": [960, 1024],
  "visible_width_px": 802,
  "landmarks": [
    {"name":"left_outer_tip","reference":[130,184],"candidate":[130,185],"group":"held-out"}
  ],
  "silhouette": {"reference_mask":"ref_mask.png","candidate_mask":"mesh_mask.png"},
  "features": [
    {"name":"upper_handle_crease","reference_polylines":[[[181,208],[258,182],[336,154]]],"candidate_mask":"actual_upper_crease.png","roi":[100,90,870,240]}
  ]
}
```

Omit unavailable sections, but explicitly record why in the QA ledger. `roi` is [left, top, right-exclusive, bottom-exclusive]; it must contain all supplied reference points. Both directed edge measures are output: reference-to-model detects missing edges; model-to-reference detects extraneous or longer edges. These nearest-pixel distances approximate alignment, not 3D distance; check local overlays and landmark correspondences. The gradient command reports candidate image gradients only: choose semantic traces after inspection; shadows/material boundaries can trigger it.
