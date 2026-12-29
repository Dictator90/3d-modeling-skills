# Calibrated section-family map

Use for curved housings, receivers, ornate handles, cups, bowls, pipes, tapered columns and other parts with a physically coherent set of visible elliptical/circular sections. The method is **not** a general human/clothing reconstruction or a single-image depth estimator. It does not apply when the evidence contradicts an axial section model.

## Evidence map and fit

1. Trace the visible portion of each real circular/elliptical seam, rim, taper transition and outer tangent in each calibrated image. Use labels (upper lip, lower lip, shoulder rim), one coordinate frame per image, and keep hidden portions excluded. Include both views and mirrored parts when they exist. Record whether each line is a physically designed seam or an appearance cue.
2. Lock each view's projection. Represent it by a 3x4 homogeneous transform from the part-local coordinate frame to actual crop pixels. Include rotation, perspective and units; a projected point `q=M*[x,y,z,1]` has pixel position `[q0/q2,q1/q2]`. For a mirrored left/right component, multiply the 3x4 projection by its local-to-world mirror transform, rather than changing geometry independently.
3. Choose a physically plausible section family. For an elliptical part with a common tilted axis and local coordinates in millimetres, define anchor center (cx,cy), shared plane gradients (a,b), section z_i and independent radii rx_i, ry_i. Ring sampling:
   - center_i=(cx - a*(z_i-z_anchor), cy - b*(z_i-z_anchor), z_i)
   - p(t)=center_i + (rx_i cos t, ry_i sin t, a rx_i cos t + b ry_i sin t).
   - Important: this is an engineering parameterization of parallel tilted planes and a shared perpendicular axis; it is not necessarily a perfect circular cross-section in plane metric. For exact circular sections use an orthonormal plane frame instead.
4. Fit the shared parameters to the actual registered traces; don't unconstrained-fit each ellipse independently. Use CAD dimensions, symmetry, section order and plausible thickness/radii as constraints, and soft regularization toward a defensible initial fit. Weight reliable views/key outer tangencies. A nearest projected arc can still be wrong, especially in overlapping views; inspect both before/after analytic overlay, unused landmarks, and shape in unseen directions. If incompatible, preserve a coherent 3D assembly and note the unresolved conflict.
5. Construct real geometry with shared section profiles and intentional creases. The fitted curve is a target, not a finished mesh. Verify the **actual mesh** independently: correctly labeled and depth-tested projected edge sets, and normals from the real camera render. Isolate upper/lower edges by topology/material/geometry label; use the same ROI and mask convention in both versions. Do not treat a diffuse material edge as a geometric bend. A visible line may be weak if the actual slope transition is too smooth even when fitted ring locations match.
6. Measure directed reference-to-mesh and mesh-to-reference distances with `reference_qa.py compare`; visible actual points only. Inspect local defect overlays. If fine physical features are weak, alter their local surface profile or crease in geometry, check continuity, self-intersections and nonadjacent triangle overlap, and re-render. Reject attempts that hide or occlude other important parts. Keep the held-out silhouette and assembly transform stable.

## Reusable tool (optional)

```bash
python scripts/fit_cross_sections.py self-test
python scripts/fit_cross_sections.py fit section-manifest.json fitted-section-map.json
```

Requires existing Python 3, NumPy and SciPy. No downloads or global changes. Use `fit` only after camera registration; it will not align an image, estimate the camera, construct mesh or validate unseen geometry. Output contains fitted param vector, weighted component RMSE before/after, per-trace vector/outer-coordinate diagnostics and sampled fitted projected curves for drawing your diagnostic overlay. The output metric is a nearest analytic projection approximation, not the true 3D error.

JSON schema example (illustrative orthographic camera matrices; replace with actual calibrated projections and traced points):
```json
{
  "sections": ["lower", "upper"],
  "anchor_section": "lower",
  "initial": [4,7,-0.05,0.02,18,12,8,33,9,6],
  "start": [4,7,-0.05,0.02,18,12,8,33,9,6],
  "lower": [0,0,-0.4,-0.4,10,5,5,25,5,4],
  "upper": [15,15,0.4,0.4,25,18,18,40,18,15],
  "regularization": [0.2,0.2,8,8,0.1,0.2,0.2,0.1,0.2,0.2],
  "samples": 1440,
  "max_nfev": 250,
  "traces": [
    {
      "name": "front-lower-seam",
      "section": "lower",
      "projection": [[7,0,0,100],[0,2,-6,350],[0,0,0,1]],
      "branch": "lower",
      "points": [[212,266.8],[200.7,271.4],[170,271.9],[128,268.2],[86,261.1],[55.3,252.7],[44,245.2]],
      "weight": 1.0,
      "outer_x": "min",
      "outer_weight": 2.0
    },
    {
      "name": "side-lower-seam",
      "section": "lower",
      "projection": [[0,-7,0,250],[3,0,-6,350],[0,0,0,1]],
      "branch": "lower",
      "points": [[257,257.8],[249.5,280.7],[229,296.4],[201,300.8],[173,292.6],[152.5,274.1],[145,250.2]],
      "weight": 0.75
    },
    {
      "name": "front-upper-seam",
      "section": "upper",
      "projection": [[7,0,0,100],[0,2,-6,350],[0,0,0,1]],
      "branch": "lower",
      "points": [[206.8,171.7],[198.3,175.2],[175.2,175.5],[143.8,172.7],[112.3,167.4],[89.2,161.1],[80.8,155.5]],
      "weight": 1.0
    },
    {
      "name": "side-upper-seam",
      "section": "upper",
      "projection": [[0,-7,0,250],[3,0,-6,350],[0,0,0,1]],
      "branch": "lower",
      "points": [[251.4,173.6],[245.8,190.8],[230.4,202.6],[209.4,205.8],[188.4,199.7],[173,185.8],[167.4,167.9]],
      "weight": 0.75
    }
  ]
}
```
The param vector is `[cx, cy, a, b, z0, rx0, ry0, z1, rx1, ry1, ...]` in the same local units as the projection. Every section needs trace evidence or independently constrained dimensions; the solver cannot infer absent information. Set each z interval to prevent reversed section order. Use `lower` or `upper` to choose the projected lower/upper branch, or `full` for a complete visible ring. Only set `outer_x` if the reference trace actually reaches the true outer tangent. Positive weights, bounded parameters and nonzero radii are required. A nonconverged fit may still be diagnostic; never qualify as a matched mesh on that basis.

## Validate the actual mesh

After fitting the analytic profile, measure the visible boundaries and the crease normals on the evaluated mesh independently. A collar can sit in the right place while its shoulder still blends too smoothly into the handle. Preserve both measurements across revisions.
