# Training and evaluation

These instructions cover optional fully supervised replacements. For the built-in AI see the [region model card](region-model.md). Work from the repository root. Use reviewed manifests described in the data guide. All commands below require real matching annotations. The linked tooth labels alone cannot support this training.

## Segmentation

```sh
python -m training.segmentation private/canal.csv --epochs 100 --batch 4 --workers 2
tensorboard --logdir runs
python -m training.segmentation private/canal.csv --resume --epochs 150
python -m training.segmentation private/canal.csv --test runs/canal/fold0/best.pt
```

Attention U-Net is the requested fallback. It uses gated skip connections, group normalization, a binary logit head, BCE plus soft Dice, AdamW, a plateau scheduler and validation Dice for early stopping and best checkpoint selection. CPU uses float32. CUDA uses AMP and DataParallel across visible devices. Reduce batch size if memory is limited. Resume restores model, optimizer, scheduler, scaler and stopping counters. Data augmentation order can differ after restart.

The size array is width then height, both divisible by 16. Preprocessing supports clahe, equalize, denoise, odd median and gaussian kernels, contrast multiplier and an optional roi array of x, y, width, height in source pixels. ROI blanks the exterior to preserve coordinates. Resize is followed by aligned training augmentation and scaling to [0,1]. Albumentations provides affine, brightness, contrast and blur. Evaluate resolution sensitivity on validation data. Never tune the probability threshold or closing gap on the test set.

Use `--folds 5 --out runs/canal_cv` for patient-grouped cross-validation on the pooled train and validation cohort. Record all fold means and dispersion. The held-out test set remains separate. Choose hyperparameters on development data, freeze the model and perform a single final test. Segmentation testing reports native-resolution Dice, IoU, precision, recall and symmetric boundary Hausdorff distance before gap closing. Undefined values are null and excluded from means. Count missed cases separately.

## Landmarks

```sh
python -m training.landmarks private/points.csv --epochs 100 --device cpu
python -m training.landmarks private/points.csv --resume --device cpu
python -m training.landmarks private/points.csv --test runs/landmarks/fold0/fit/weights/best.pt
```

The trainer builds a YOLO11n pose network from YAML with one keypoint per object and its anatomical class. It writes preprocessed copies and normalized point labels under runs. Treat that directory as private. Use --model with a trusted compatible checkpoint for transfer learning. Use --device 0 or --device 0,1 on CUDA, and --folds for grouped development splits. The trainer uses Ultralytics checkpointing, cosine scheduling, validation and patience. Avoid reflection of lateralized labels. Test metrics include precision, recall, mAP and matched PCK at 2% of image width using class-wise one-to-one matching. The small boxes are derived from points using box_fraction. Report this convention and prioritize localization error over box metrics.

## Morphology

Use independent expert reference measurements with one paired observation per subject and metric. Supply a CSV with metric, predicted and reference columns in consistent units. Run `python -m evaluation.metrics private/paired.csv`. It reports MAE, RMSE, Pearson correlation, paired t-test p-value, bias and approximate limits of agreement. Check independence, normality of differences, outliers and multiplicity before interpreting tests. Include failures, uncertainty intervals, subgroup results and external validation in any publication.

## Promote and export

Copy the selected segmentation best.pt to weights/canal.pt and optionally the corresponding pose best.pt to weights/landmarks.pt. Keep the exact configuration and code revision with each pair. Restart FastAPI. Accept only trusted weights because model deserialization can execute code. The service checks preprocessing and landmark names and records hashes of the weight files.

Run `python -m deployment.export private/scan.png` with a real de-identified image to produce checked ONNX graphs. Add --trt on an NVIDIA host with TensorRT trtexec on PATH to compile FP16 engines. The segmentation ONNX output contains logits. Apply sigmoid and resize to source dimensions before thresholding. Pose output requires YOLO postprocessing. The website uses PyTorch. Accelerated graphs are separate deployment artifacts. Compare their outputs and latency against PyTorch on the intended hardware before use.
