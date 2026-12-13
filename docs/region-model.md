# Experimental mandibular canal localization

NeuroDent includes a compact trained model in weights/region.onnx. OpenCV DNN runs it on the server CPU. No runtime model download, API token, GPU, PyTorch or paid inference provider is needed. GET /api/model returns the active model identifier and whether landmark inference is available. A server with only the bundled model returns ready true and landmarks false.

**Use only for research.** The inferior alveolar nerve travels in the mandibular canal. Panoramic projection cannot establish its precise three-dimensional position. This implementation estimates a visible bony canal corridor. It does not establish the complete nerve course, physical diameter, surgical clearance or injury risk.

## Reviewing a study

Use a full, unrotated, correctly oriented, de-identified panoramic scan at least 480 × 200 pixels, with an aspect ratio between 1.25 and 3.5. Avoid photographs of monitors and isolated jaw crops. Select **Run AI analysis**. Compare the **original** with these layers.

- **Regions** shows the coarse network localization on sides where tracing was supported.
- **Mask** shows estimated borders of a possible dark canal band inside the search region.
- **Path** shows a spline derived from the skeleton of that mask. **Overlay** combines the estimate with any supplied landmarks.
- **Skeleton** shows the unsmoothed pixel graph.

Traces may be partial. A review flag suppresses the symmetry ratio when there are not exactly two paths, one length is below 16% of image width, or the shorter path measures less than 65% of the longer. These are review heuristics, not clinical thresholds. No result or a missing side does not establish that a canal is absent. The system returns an error when neither side has sufficient support. There is no default trajectory. Compare each boundary against the original image. If necessary, export the estimate, draw an expert-reviewed outline with the Canal tool and measure that separately. Saved manual analysis replaces the prior result. You can add landmark points before an automatic analysis to calculate distances. The included model does not automatically localize foramina.

## Source and method

The original Drive sample contains tooth polygons. The region localizer was trained separately from scratch on the **[Dental X-Ray Panoramic Dataset](https://www.kaggle.com/datasets/lokisilvres/dental-disease-panoramic-detection-dataset/versions/6)**, version 6, Loki Silvres, listed by Kaggle under [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0). No source scans, identifiable filenames, annotations or external model checkpoints are included. Observe dataset permissions and institutional privacy requirements. The model contains only learned parameters and the inference graph.

The source COCO category 6 indexes scans with mandibular canal annotations. The actual targets are class 5 in the paired YOLO files. These four-corner polygons are oriented regions of interest. They are too coarse for supervising the canal wall or centerline. The development set contains 262 training files and 38 validation files, with 506 and 75 labeled halves, respectively. Training includes source augmentations and a repeated file. File counts are not patient counts. The dataset does not establish patient independence.

The encoder-decoder uses two convolutions per stage, batch normalization, SiLU, skip connections and a binary output head. Both mirrored halves share parameters. Inputs undergo resize, CLAHE and per-image standardization. Training uses affine, intensity and blur augmentation with BCE and Dice losses. The chosen checkpoint maximizes mean validation region Dice. Inference averages three aligned scales before extracting the largest connected foreground region on each side.

For each sufficiently elongated region, the algorithm samples image intensity perpendicular to its principal axis. Dynamic programming favors dark centers between brighter edges and penalizes abrupt changes. A gradient search estimates opposing margins. Width is constrained by the local search scale and may reflect image texture, projection, neighboring roots or the mandibular border. The region score averages uncalibrated foreground probabilities. Contrast support is the fraction of cross-sections passing a heuristic contrast cutoff. Neither statistic estimates the probability that a path is anatomically correct.

The displayed measurements describe the estimated mask only. No reference centerlines or expert canal-wall contours were available for validating these measurements. Do not interpret connected components as anatomical branches. Review truncated and spurious segments, especially with implants, missing teeth, unusual anatomy, low contrast or new scanners. Positive-only training and testing do not establish specificity on negative examples or unrelated images.

## Reproduction

Use the training environment from the README. Keep the extracted version 6 archive in protected local storage. The preprocessing command expects COCO/COCO/annotations and YOLO/YOLO under the specified source. Use a new destination for each run. The export command needs one local de-identified panoramic image for equivalence checking.

~~~sh
python -m datasets.regions private/source private/regions
python -m training.region private/regions --epochs 32
python -m deployment.export_region private/scan.jpg
python -m evaluation.regions private/regions
~~~

The evaluation command uses the shipped inference runtime and source splits, checks for exact grayscale duplicates across splits and excludes duplicate images within evaluation splits. It scores the thresholded **localization region** against the annotated quadrilateral on labeled sides only. It does not score the refined path, final segmentation, risk or morphology. Separate localizers for fully supervised masks and named points are described in the [research guide](research.md).

## Bundled checkpoint evaluation

Model OPG-region-a3243bb6fc was selected at epoch 19 of 32 on the original validation split. The table reports mean scores per annotated side for the exported OpenCV model with three-scale inference. There was one exact duplicate within the training files and one within the test files. No exact grayscale image hash crossed splits.

| Source split | Unique scans | Annotated sides | Region Dice | Region IoU |
|---|---:|---:|---:|---:|
| Validation | 38 | 75 | 0.8148 | 0.6999 |
| Test | 20 | 38 | 0.8255 | 0.7114 |

The small test set is from the same source as training. It does not provide external clinical validation. The Drive scans were used to check execution and to develop the tracing method, without treating tooth polygons as canal labels. The refined morphology has no measured ground-truth accuracy.
