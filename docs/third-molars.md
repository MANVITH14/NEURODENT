# Automatic lower wisdom tooth estimates

**Run AI analysis** locates the canal and searches for one lower third molar on each image side. **Detect wisdom teeth** runs only the tooth model on an already measured study. It preserves the saved canal and any imported or manually drawn tooth contours. A new AI run may restore a removed automatic candidate. To correct a mistaken outline, draw or import the right one. If an incorrect candidate is present on a side without a tooth, remove it.

The red polygon is the candidate boundary. The rectangle around it is for display. The distance calculation uses the polygon. Blue identifies the shortest projected gap to the same-side canal mask or an overlap point. Zero means the filled shapes share pixels. A missing candidate does not establish absence. The software does not extrapolate a missing canal or infer nerve contact or surgical risk. Short traces, poor contrast, primary or mixed dentition, unusual positioning and other scanners can give misleading results. Review the boundaries, tooth identity and canal coverage before using the measurements for research.

## Model and data

The supplied D2 Supervisely dataset contains 598 numbered OPG and JSON pairs. Three empty annotations were excluded. Numeric image IDs ending in 1 were reserved for the tooth test and those ending in 0 for validation. Remaining scans train the network. Both halves stay in the same split. The files had no duplicate JPEG hashes. Patient independence cannot be established from the numbered files. This is a within-dataset evaluation. The earlier canal development and interface checks used some D2 images, so the test is not independent validation of the full system.

| Partition | Scans | Image sides |
|---|---:|---:|
| Training | 477 | 954 |
| Validation | 58 | 116 |
| Test | 60 | 120 |

The U-Net style network starts from the region encoder and decoder and learns a five-class output for background, upper teeth, other lower teeth, lower second molars and lower third molars (Universal 17 and 32). Each posterior patch spans 6–38% of the width from its nearest outside edge and 26–90% of the image height. The right patch is mirrored. CLAHE and intensity standardization precede inference. Training uses image rotations, translations, scale, blur and intensity augmentation with weighted cross entropy and soft Dice. A warm-up on the first 160 IDs precedes full training. Model selection uses validation pooled foreground Dice on the 96 × 96 patches.

OpenCV averages foreground probabilities at three scales. After smoothing and thresholding, the largest score-weighted component within area and boundary limits becomes the candidate. The mean foreground score is an uncalibrated filter, not the probability of correct tooth identity. D2 training scans and patient data are excluded from version control.

## Reproduction

Use the project training environment with the D2 directory containing img and ann. The initial region checkpoint comes from the [region training workflow](region-model.md). Use private output locations for data and checkpoints.

~~~bash
python -m training.molars /private/d2 --limit 160 --epochs 18 --init weights/region.pt --out weights/warm.pt
python -m training.molars /private/d2 --init weights/warm.pt --epochs 22
python -m deployment.export_molars /private/d2/img/10.jpg
python -m evaluation.molars /private/d2
python -m evaluation.molars /private/d2 --test
python -m evaluation.projected_gaps /private/d2
~~~

The CPU deployment loads weights/molars.onnx once. GET /api/model includes wisdom_model. POST /api/studies/{sid}/wisdom with JSON `{"detect":true}` reruns tooth inference without changing the stored canal. Results include side, source, tooth_model, mask_score, outline, gap endpoints, distance_px, distance_mm where calibrated, and status. The time recorded in tooth_seconds covers only tooth inference.

## Exported D2-005b78d2c3e0 evaluation

Epoch 14 of the full run gave the best patch validation Dice (0.8321). A mean score cutoff of 0.80 retained 61 of 67 labeled validation sides with five false positives. This balanced recall and precision while avoiding the larger false positive count at 0.70. The cutoff was fixed before evaluating the test set.

On 60 held-out scans (120 sides), 69 sides had a lower third molar label. The model identified 58 of those sides, missed 11 and returned seven candidates on sides without a label. Presence precision was 89.2% and recall was 84.1%. For the stricter localization measure, 57 predictions reached IoU of at least 0.5 against the annotated tooth. Pooled foreground Dice across all test sides at original resolution was 0.757. These numbers are for tooth segmentation only.

For the 58 paired sides, holding the estimated canal mask fixed, replacing the annotated tooth outline with the AI outline changed the gap by 1.90 pixels on average in absolute terms. Nine of 58 switched between projected overlap and separation. This measures sensitivity to contour choice. There are no reference canal masks in this set to validate the actual gap. Neither a zero gap nor a positive reading establishes clinical risk.
