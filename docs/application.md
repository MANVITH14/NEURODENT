# Viewer and REST API

Sign up or sign in, enter an anonymous patient code, select a de-identified OPG and choose Open study. Each upload creates a separate study. The history belongs to the signed-in account. Deleting a study permanently removes its stored artifacts from the active database.

## Manual review

Use zoom, drag with Pan, and adjust brightness or contrast. Display controls leave the stored pixels unchanged. Select Canal and click around a visible boundary, then choose Close polygon. Repeat for the other side. Select each desired landmark class and click the corresponding point. Undo removes active vertices first, then marks, then completed polygons. Measure tracing accepts closed regions or at least three active vertices. Results are marked Manual. Unsaved edits are local. A new measurement replaces the previous analysis and export files.

Choose the overlay, segmentation mask, skeleton, landmark, path or original layer. Change opacity to compare against the source. The screen uses transparent layers, while annotated downloads include the scan. The downloadable original is the normalized grayscale PNG without the submitted file header. The JSON includes coordinates, curve controls, width samples, branch locations and landmark distances. The CSV contains one row per path. The PDF includes visualizations, study code, measurements and review indicators. Protect downloaded files as sensitive research material.

## Correcting a result

After processing, the report opens above the fitted X-ray. Yellow dashes show the measured centerlines. Green shows the mask. Compare Original and Overlay, then inspect both sides at higher zoom. Image left and right describe the screen. Length and mean width refer only to the visible traced segments and are in pixels.

Choose Refine trace on a newly measured study. Drag gold points to adjust the simplified mask boundary. Zoom in to separate nearby points. Cancel edits restores the saved analysis. Save corrected tracing recalculates the mask, skeleton, measurements and reports as Manual. Simplification can change pixel measurements even if no points are moved. Download any previous results you wish to keep before saving. Older studies without stored outlines need a new analysis to enable refinement.

## AI review

The [built-in model](region-model.md) runs without external checkpoints. An optional trained canal.pt overrides it, with optional landmarks.pt for automatic points. Run AI analysis to apply the models to the stored image. Class confidence, keypoint visibility scores and mean foreground probability are model outputs with no guaranteed calibration. If no canal model is available the server disables automatic analysis. Empty, excessively fragmented or unmeasurable masks return an error. The app makes no patient-specific treatment recommendations.

~~~mermaid
flowchart TD
  A[Grayscale OPG] --> B[Configured preprocessing]
  B --> C[Optional YOLO11 pose]
  A --> R[Bundled region network]
  R --> T[Image-based canal trace]
  T --> G
  B --> D[Optional Attention U-Net]
  D --> E[Resize probabilities and threshold]
  E --> F[Morphological closing]
  F --> G[Skeleton and connected components]
  H[Manual canal polygons] --> G
  G --> I[Weighted graph and spline]
  C --> J[Landmarks]
  K[Manual points] --> J
  I --> L[Image-plane morphology]
  J --> L
  L --> M[Viewer, PDF, CSV, JSON and PNG]
~~~

## Geometry conventions

Attention U-Net masks use a configurable closing radius. This can connect short gaps or introduce spurious connections. Manual masks skip closing. Separate components are never forcibly joined across missing anatomy. The graph uses weighted eight-neighbor edges with redundant diagonals suppressed. Junction clusters represent branch points. Tiny fragments under four nodes and components without a four-node main path are excluded from length. Mask area includes all foreground.

Total length includes branch edges. Displayed path length follows the smoothed approximate diameter of each component found by two farthest-node sweeps. Curvature uses spline derivatives, effective radius is reciprocal mean absolute curvature, tortuosity is arc length divided by chord, and orientation is the endpoint angle in image coordinates. A cubic Bézier approximation is exported separately. Width samples are twice the distance to background along the original skeleton trunk. Landmark distances are minimum sampled distances to the smoothed trunk. Review smoothing for deviations outside the mask. The bilateral ratio is shorter over longer length only when two components lie on opposite image halves. Image left does not establish patient left. Raw path measurements remain in projected pixels. The report can show calibrated measurements.

## API

Interactive OpenAPI is at /docs and the specification is at /openapi.json. Send same-origin requests with the session cookie. JSON is used except for multipart upload and artifact downloads.

| Method and route | Contract |
|---|---|
| POST /api/register | name, email, password of 10 to 256 characters. Creates account and session. |
| POST /api/login | email, password and optional remember boolean |
| GET /api/model | Active model version, readiness and landmark capability |
| GET /api/health | Public database readiness check. Returns 503 if unavailable. |
| GET /api/me | Account display name, labels and active model version |
| POST /api/logout | Revokes account sessions |
| GET /api/studies | Owned study records including current results |
| POST /api/studies | Multipart code and file. Limit 25 MiB, 18 megapixels and one frame. |
| POST /api/studies/{sid}/analyze | Empty JSON object invokes models. For manual analysis send polygons as arrays of x,y pairs and marks as objects with name and xy. |
| GET /api/studies/{sid}/{name} | report (PNG), original, annotated, overlay, mask, skeleton, path, regions when available, landmarks, pdf, csv, json or manual annotation |
| DELETE /api/studies/{sid} | Delete owned study and associated artifacts |

Errors include 401 for expired sessions, 404 for missing or unowned studies, 409 for a busy analyzer, 413 for oversized files, 422 for invalid inputs, 429 for rate limiting and 503 for missing weights.

## Lower wisdom tooth to canal distance

New AI analyses include automatic lower third molar estimates. For previous studies use **Detect wisdom teeth**. Verify the identity of each tooth and that the canal trace covers the area beneath the roots. To correct or add a tooth, choose **Outline wisdom tooth**. Zoom in, switch to Pan to reposition, then resume drawing. Tap around one lower third molar, including all roots, in perimeter order. Choose **Measure gap**. Repeat for the other side. The saved outline and box are red. Blue marks the nearest pair of pixels or a representative overlap point. The trash icon beside each measurement removes that outline. Reanalyzing the canal automatically recalculates saved distances.

POST `/api/studies/{sid}/wisdom` with `outline` containing 3–256 distinct [x,y] vertices in original image pixels. The server stores one tooth per image half. To remove one, send `remove` with value `image left` or `image right`. The returned study includes `result.wisdom` with outline, side, status, distance_px and segment. CSV repeats the same image-side gap for each path on that side.

The distance is the minimum Euclidean separation between occupied pixel centers of the filled tooth and same-half canal mask. Shared pixels yield zero. A missing trace prevents a new measurement and returns null on recalculation. Missing or inaccurate canal segments and magnification can distort the result. Image sides describe the screen. OPGs cannot establish true 3D IAN clearance or physical contact. Do not use these research measurements to plan treatment.


## Report and calibration

Open **Calibration & import** above the viewer. Use the side markers to identify which patient side appears at the left edge. When unconfirmed, the report only labels image sides. With verified orientation it uses FDI 38 for the patient's lower left third molar and 48 for the lower right. Import an optional matching Supervisely file with Universal 17 and 32 polygons. The browser checks dimensions and extracts just the lower third molar polygons. Matching dimensions alone cannot confirm scan identity. Confirm the exact scan, numbering system and boundaries. The [third molar model](third-molars.md) estimates lower wisdom teeth automatically. Imported polygons supersede the corresponding AI candidates.

Only enter a known local image calibration in mm per original pixel. The calculation assumes square pixels and a uniform scale. Magnification can vary across a panorama, so measurements remain 2D projections. Leave the field empty to use pixels. Selecting **Generate report** regenerates the sheet, overlay and exports without rerunning inference. The PDF opens with the same sheet as **Report PNG**. Existing studies can use Generate report to upgrade.

POST `/api/studies/{sid}/wisdom` accepts report settings with `orientation` (unknown, left or right), optional `mm_per_px` and optional `imported` list containing up to two outline objects. The JSON field `bilateral` provides per-side measurements. Multiple paths on one side suppress single-path statistics. Area and perimeter use all foreground within that half. Length scales linearly, area quadratically and curvature inversely. The individual path data and detailed PDF appendix retain raw pixels.
