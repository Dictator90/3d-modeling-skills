# Revision review for 3D assets

Use a separate series per object and calibrated view. Pick the stages relevant to the deliverable before starting. Never sign off a complete asset on a single-view test.

1. **Shape**. Check major dimensions, negative space, symmetry and silhouette in clay. Mark unseen surfaces as uncertain.
2. **Detail**. Inspect named junctions, rims, seams and bevels at native resolution. Compare both directed errors, mesh integrity and fit. View the actual part in context with occlusion. Keep identity-defining pieces critical. Use a separate diagnostic for the effect of hiding a part if its contribution is ambiguous.
3. **Materials**. Compare material IDs, UV reuse, texel density, normal bakes and roughness under neutral light. Score repeats separately where mirroring changes a unique mark.
4. **Lighting**. Verify the same accepted material and shape under the intended scene lighting and closest intended camera. Check feature visibility on the target display.
5. **Interaction**. Check pivots, accessible range, collisions and meaningful intermediate poses. Document intentional contacts. Record sample counts and tested pairs.
6. **Delivery**. Re-import each requested export. Compare scale, triangles, UV sets, material slots, animation and mesh quality. Test budget and engine playback only when available. Label untested items.

## Start and resume

Use Python 3.10+ and scripts/review.py from this skill. Store a JSON plan beside the object's QA files. Replace the illustrative thresholds below with per-feature tolerances justified by the reference and use case. Stage order follows JSON declaration order. Choose only the stages in scope. Use a separate review for each independent shot, combining their results for final delivery.

```json
{
  "asset": "telephone / hero",
  "fixed": ["front.png", "camera.json", "manifest.json"],
  "camera": "camera.json",
  "manifest": "manifest.json",
  "stages": {
    "shape": {"iou": {"min": 0.96, "drift": 0.001}},
    "detail": {"rim": {"max": 4, "drift": 0.5}, "scratch": {"max": 3, "critical": false}},
    "materials": {"unintended_uv_overlaps": {"max": 0}},
    "lighting": {"unreadable_features": {"max": 0}},
    "interaction": {"failed_poses": {"max": 0}},
    "delivery": {"missing_parts": {"max": 0}}
  }
}
```

Include the input reference and fixed registration files in fixed. Use plan-relative paths. The optional camera file holds selected invariant JSON fields emitted from the real render scene, including crop, pose, projection and units. Supply the actual camera report each time. The optional manifest is the frozen reference_qa.py comparison spec. Run compare against that same manifest on each revision, preserving the original traces, regions and scale. Archive each revision's masks and reports in a distinct folder. The script hashes inputs and checks declared metadata. It cannot verify truthful rendering or infer a new camera from a screenshot.

## Submit a review

```sh
python scripts/review.py plan.json
python scripts/review.py plan.json v01/shape.json
python scripts/review.py plan.json v01/detail.json
```

The first command reports the next stage. Example shape.json in v01 (file paths relative to that JSON):

```json
{"stage":"shape","visual":"pass","note":"Front and side clay checked. Handle clears its cradle.","evidence":["clay.png","silhouette.json"],"camera":"actual-camera.json","values":{"iou":0.97}}
```

Example detail.json, using reference_qa.py output for a manifest with a single named feature rim:

```json
{"stage":"detail","visual":"fail","note":"Left rim sits too low. Check the axis in the second view.","evidence":["overlay.png","rim-mask.png"],"camera":"actual-camera.json","contours":"metrics.json","values":{"scratch":2}}
```

- For registered reports list every measured candidate mask (including the silhouette when used) in evidence. The reviewer matches the byte hashes in the report to the supplied files. Keep only the current revision's inputs in the submission. Check visually that the masks belong to the rendered model.
- Enter only observed numeric values with matching evidence. For registered contours the helper reads the larger of the two RMSE values in pixels. Use one stage for all contours in the manifest. Missing measurements stay missing. A critical detail cannot be offset by other successes. Optional details issue warnings.
- Visual review requires pass, fail or pending. Use pending for uninspected work. The script records the supplied decision and does not supply visual judgment. Keep the note specific about changes, cause and next action.
- Each submission appends a numbered JSON record inside plan.history, including file hashes, limits, differences from previous and last accepted readings, and next stage. Keep the originals with their revision. A history entry records hashes, not copies of the files.
- A worse reading beyond drift (default zero) on a critical criterion blocks approval even inside the absolute limit. Revisiting an earlier stage invalidates later approvals. Recheck all affected stages. Never loosen a limit in a running series. For corrected calibration or a changed design create a new plan filename and remeasure baseline and candidate together.
- Exit 0 means successful status lookup or stage pass, 2 means recorded review needing work, 1 means invalid input. Check ready and evidence_intact before claiming completion. Resolve absent evidence first, then separate a specification problem from a mesh, material or light defect. If several attempts fail to improve, compare profiles, reconsider camera assumptions or request the missing view before repeating the same change.

## Evidence integrity

The comparison and review helpers share registration.py. Keep it beside both scripts. A fixed fingerprint includes reference polylines, regions, names, landmarks, scale and reference mask bytes. List the reference silhouette mask under fixed when present. New comparisons are required for older reports. The fingerprint detects mismatched registrations. It does not attest to the accuracy of manually supplied measurements.

Use immutable files under separate revision folders. Status returns historical completed stages, evidence_intact, evidence_issues and ready. Missing or changed evidence blocks further submissions and makes ready false. The status command returns 2 when evidence is unavailable. Older records with no revision directory require a new baseline. A missing measurement or pending visual judgment also blocks acceptance. Only ready=true indicates that all stages passed with their archived evidence available.
