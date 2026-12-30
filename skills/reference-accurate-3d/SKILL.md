---
name: reference-accurate-3d
description: Build, revise or assess 3D models from photographs, drawings and multi-view reference sheets. Use for modeling with Blender, Bob or Python, matching silhouettes and surface details, checking moving parts, comparing mesh revisions and validating exported assets. Bob is optional for parametric solids.
---

# Reference-accurate 3D

For end-to-end work read the [shared workflow](../../docs/workflow.md) in the full plugin. Resolve the plugin root two directories above this skill. For a skills-only copy without tools, use a full checkout for automation. Treat other skill names as handoffs and use the host's discovery mechanism.

Run `python tools/modeling.py doctor` and `plan` from that root. When Blender must stay closed, pass `--backend portable` to doctor, plan and build. For static GLB assets without Blender, follow the [portable route](../../docs/portable.md) using `build --backend portable`. Skip Blender-specific examples in that case. Record unsupported operations and inspect outputs before accepting them.

## Choose a workflow

Resolve the scripts and reference guides relative to this skill directory. Pick a fresh output filename for each artifact. The helpers refuse to overwrite existing files. Keep all generated work in the user’s asset workspace. For iterative work read [the review protocol](references/staged-review.md) and run [review.py](scripts/review.py) before revising a model. Resume from the saved evidence. For an isolated assessment scope the review to the requested checks. Keep separate results for geometry, material response, lighting, interaction and delivery. A failing critical feature blocks progression regardless of the aggregate score.

- If Bob is available, use it for dimensioned solids, repeated pieces, profiles and cuts when this shortens iteration. Read `bob spec`, retain the editable `.pipe`, check `bob eval --json asset.pipe` for component counts, dimensions, volume, watertightness and warnings. Resolve unexpected contacts. Export assemblies with `bob eval --scene --out asset.glb asset.pipe`. Without `--scene` only the last part is exported. Record the source unit and axis conventions. If no convention is specified, use metres and Z up. After standard GLB import check dimensions and axes before applying any conversion.
- Use Blender directly for existing masters, custom edge flow, cloth, morphs, hinges and retopology. Avoid a round-trip through a triangulated export for editable surfaces. In a Blender workflow use it for the final assembly, frozen-camera comparisons, UV, bake, motion and re-import checks. Batch views and variants in one background process when practical. Preserve native sources and version every candidate separately.
- Select the shortest route that preserves the required geometry and editability. Never assume a particular tool guarantees a faster or more accurate result.

Match the **geometry**, not just the rendered impression. A convincing beauty image can hide wrong proportions, disconnected shells, and impossible intersections. Work with calibrated views, structured reference annotations, and actual mesh renders. A single image constrains only the visible projection, not the unique 3D object.

## 1. Establish the target

- Preserve the original image, existing source model, requested units, target formats, topology constraints (e.g. one connected moving part), and commercial-use provenance. Ask only for essential missing dimensions or views; label unknowns.
- Split multi-view sheets into separate native-resolution crops. Keep their source coordinates and original aspect ratios. Do not silently use inconsistent concept-art panels as exact orthographic drawings.
- For each view classify orthographic vs perspective, orientation, occlusion, lens distortion, and confidence. Record whether dimensions are measured, relative, or assumed. If the asset is copyrighted, do not claim commercial clearance merely because it was re-modeled.
- Create a baseline revision and a comparison sheet before changing the mesh. Keep a versioned master instead of overwriting the only copy.

## 2. Derive structural reference maps

Create separate registered maps in the **same pixel coordinate system** as each reference crop:

| Map | Evidence and usage |
|---|---|
| Object/part silhouette | Mask the visible boundary, including holes; trace nested part silhouettes where possible. |
| Gradient / edge response | Detect candidate image edges. Filter shadows, reflections, texture and compression artifacts by visually checking the original. |
| Named crease / seam curves | Trace structural edges, material seams and bend landmarks individually; distinguish those categories. |
| Plane / facet regions | Color-code observed broad planes and curved regions; annotate their connectivity, transitions, symmetry and confidence. Colored regions are semantic annotations, not measured normals. |
| Section-family / profile map | Trace corresponding visible rims, curved shoulders, section planes and outer tangencies in two or more views. Fit a shared physical axis/tilt and coherent ring radii, not independent unconstrained 2D ellipses; see [references/section-family.md](references/section-family.md). |
| Landmarks | Record labeled corners, centers, apexes, joins, radii/extents and corresponding endpoints. Separate camera-fit, geometry-fit and **held-out** check points before fitting. |
| Fold direction / signed curvature map | For drapery, trace observed ridges, valleys and curl boundaries, raycast onto the actual visible candidate, then evaluate signed curvature from the deformed mid-surface. See [cloth-fold maps](references/cloth-fold-maps.md). |
| Motion evidence / swept-clearance map | For moving props, record actual pivots, poses and named forbidden pairs across the timeline; test evaluated 3D geometry with the [motion clearance workflow](references/motion-clearance.md). |
| Occlusion / uncertainty | Mark hidden surfaces, ambiguities and incompatible detail views. Do not infer inside/behind as fact. |

Optional estimated depth/normal predictions are hypotheses from the image, never ground-truth geometry, and must be corroborated before use. Actual depth/normal passes must be rendered from the model with the camera and color-space convention declared. For deterministic observational gradient maps and alignment metrics use [scripts/reference_qa.py](scripts/reference_qa.py); it does not reconstruct depth.

## 3. Calibrate cameras, then freeze

1. Block out the major solid volumes. Align a source/reference overlay using independent anchors, verticals/horizon/vanishing directions and known dimensions if available.
2. Fit per-view camera orientation, projection type, focal length/orthographic scale, translation and image crop. Prefer a few stable anchors distributed over the object; measure other anchors as independent checks. Avoid fitting object and camera freely at once (degenerate solutions).
3. Save exact camera transforms/projection/intrinsics, resolution, crop, units, and reference pixel origin (top-left). Freeze all cameras and crop/scale for subsequent A/B renders. Keep input reference unchanged; compare old and new in the identical frame. If calibration is wrong, correct it separately and re-render both baseline and candidate.
4. For inconsistent sheets, prioritize the primary view, record discrepancies in others, and make the best supported symmetric/physically coherent 3D interpretation. Request a missing side view rather than pretending unseen geometry is verified.

Read [references/modeling-workflow.md](references/modeling-workflow.md) for calibrated modeling, hard-surface geometry and revision examples.

## 4. Reconstruct in order of importance

- Match large proportions, silhouette, thickness, positive and negative space, major planes, axes, pivots, and join locations first. Check front/rear/side/top and a 3/4 view with actual geometry.
- Then fit named structural creases, cross-sections, bend radii, planar region angles and their shared junctions. For cloth and rolled folds use [references/cloth-fold-maps.md](references/cloth-fold-maps.md) and [scripts/directional_curvature.py](scripts/directional_curvature.py) for real evaluated directional curvature on an ordered surface grid. For repeated curved/elliptical cross-sections use the calibrated multi-view section-family map and [scripts/fit_cross_sections.py](scripts/fit_cross_sections.py) when appropriate. For hard surfaces use explicit profiles, lofts, consistent rings and planar facets where appropriate. Preserve design-intent hard creases and control bevel width; do not make a faceted part round through indiscriminate smoothing or a smooth transition stepped through extra rings.
- If the part is structurally wrong, rebuild the affected mesh from cross-sections and shared vertices. Do not repeatedly scale, sculpt, bevel or decorate a fundamentally wrong primitive. A single object name, Join, or Boolean does not demonstrate one connected manifold part; check edges and connected components.
- Compare untextured clay with consistent neutral light, wireframe, flat-shaded facets, silhouette, model normal and structural edge passes; compare shaded reference with beauty render only after geometry approval. Materials and lighting cannot replace missing shape.
- Respect articulation: separate rigid moving assemblies with correct pivots; animate or test translation/rotation independently if requested. Check clearances and intersection in rest and motion, not only topology. Only keep intersections that are intentionally documented. For animated assets use [references/motion-clearance.md](references/motion-clearance.md) and [scripts/rig_clearance_qa.py](scripts/rig_clearance_qa.py) to verify semantic pairs, evaluated morphs and sampled swept motion; re-import the actual coordinated animation clips, not just meshes.

## 5. Verify, iterate, deliver

For each revision, output a side-by-side reference / baseline / candidate at a fixed camera, overlay, magnified critical features and useful orthogonal views. Generate a discrepancy ledger for priority features. Measure:

- Silhouette IoU **and** local contour/landmark displacement; report normalized error (% of visible object width or independent known scale), median/RMSE/p90/worst and locations, not just aggregate.
- Named seam/crease positions using corresponding landmark points; optionally bidirectional nearest-edge distance on each feature's isolated mask, fixed ROI, and units. Nearest edges may be unrelated features; don't call this true correspondence or world-space accuracy. Check missing/extra boundaries separately; inspect overlay.
- Face transitions with rendered model camera-space normals/flat-shaded view. A fitted profile can align analytically while its actual mesh normal discontinuity fails. Keep a separate geometric normal-discontinuity map and a visibility-tested named mesh-boundary map; isolate each feature, then run reference-to-model and model-to-reference checks. If an intended crease is too smooth, make a measured local physical adjustment and re-render; never simply tint a line to pass geometry QA. Do not compare RGB lighting to normal vectors.
- Mesh topology: expected objects/islands, open/nonmanifold edges, degenerate/duplicate faces, normals, actual transforms and triangle counts. For closed parts require intended connectedness and zero unintended boundaries/nonmanifold edges; intended openings must be documented. Check inter-object intersections separately.
- When exporting, actually re-import each requested deliverable (BLEND/FBX/GLB/OBJ as appropriate) and verify dimensions, axes, winding, pivots, material assignments, object/mesh connectivity, transforms and triangle counts. Note export triangulation/UV seam duplication; geometric weld for diagnosis only, not a destructive edit.

Set acceptance targets per feature in advance based on reference quality and user requirement (do not invent universal thresholds). Compare earlier and later using identical samples: do not move the camera, crop, sample points, or threshold to manufacture improvement. Held-out checks prevent overfitting. If any target fails, identify its cause and do a targeted correction; report residual deviations honestly. A passing silhouette score alone never qualifies an exact match.

For an optimized game version, hand off the named relief features and their supporting faces to `low-poly-modeling`. Preserve the reference detail on the master. Bake shallow emblems, rivets and trim on the corresponding low surfaces unless their silhouette or function needs geometry. Rebuild flat centers without dense support rings. Compare the baked result and the exported wireframe at the registered camera for each distinct asset.

Keep the high-poly master, exports and small QA manifest/overlays. Do not make a low-poly bake unless requested or needed by the asset pipeline; for real-time assets check UV reuse, unique bake regions, texel density, cage coverage, tangent basis, normal detail and runtime cost separately. Do not claim engine import/playback without testing that engine.

## Continue to a game mesh

When the user requests optimized variants, pass the approved master, dimensions, critical features and cameras to `low-poly-modeling`. Plan shared surfaces with `smart-uv-mapping`. Use `texture-baking` and `pbr-texturing` on the frozen target, then run `game-asset-qa` on each deliverable.
