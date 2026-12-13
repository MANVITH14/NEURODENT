# Dataset preparation and annotation

## What was verified

The supplied Drive root lists Kaggle, KLE Belgaum, Mangalore center and opg jk. The latter sources include images with possible personal identifiers. A directory listing cannot rule out annotations elsewhere. The Kaggle / Teeth Segmentation JSON folder contains meta.json and a d2 directory with img and ann. Its metadata folder defines numeric tooth classes including 13(polygon). The inspected JPEG is 2041 × 1024. Reading the image and JSON produced 21 distinct tooth classes and no target labels. The PNG subtree is also named for teeth. Never assume white pixels in those files mean nerve.

Check consent, permitted uses, licensing, institutional approval and de-identification before transferring files. Remove names from filenames, metadata, burned-in pixels and annotation fields. Keep the patient linkage key outside the project. Do not upload the original archive to a public repository. Document site, scanner and image orientation separately without identifiers.

## Inventory

Work under private/ in the project root. For a local download of the reviewed Supervisely data run the following command.

```sh
python -m datasets.drive private/d2 --out inventory.csv
```

To download a permitted public subtree as part of inventory add `--folder` and its quoted Drive URL. gdown can encounter permission, quota and large directory restrictions. A local export preserving img and ann works with the same command. The inventory uses exact filename pairs, including the image suffix before .json. It leaves patient and split blank for review. No labels are inferred from filenames.

Each CSV record requires image, annotation, format, patient and split columns. An optional mask column provides a separate aligned canal mask. Paths are relative to the project root or absolute. Patient must be a consistent pseudonym across visits. Split is train, val or test. Keep all visits of each patient together, remove duplicate or near-duplicate scans, freeze an external test set and retain site distributions. The loader checks repeated paths and patient overlap. It cannot infer duplicate patients or annotation completeness.

## Parser contract

Edit configs/data.json before use. Match names exactly or set aliases mapping source names to target names. The default YOLO index map is a proposed ontology. Verify against the actual export. Never convert numbered tooth labels to landmarks.

| format | Supported data |
|---|---|
| supervisely | Exterior polygons or points in objects, using classTitle and points.exterior. Bitmap objects and holes require conversion. |
| manual | NeuroDent annotation JSON with polygons and named marks |
| mask | Aligned single-channel image with explicit foreground mask_values |
| labelme | Named points, rectangles and polygons. Reviewed lines require line_width_px. |
| yolo | Normalized boxes for landmark centers, one visible keypoint per object or segmentation polygons |
| voc | Landmark bndbox or polygon/pt coordinates in zero-based image space |
| coco | Unique image basename, named keypoints, boxes, polygons and RLE via pycocotools |

Images may be JPEG, PNG, TIFF or single-frame monochrome DICOM with .dcm or .dicom suffix. Use uncompressed DICOM or install a suitable pydicom decoder. The importer applies modality and VOI transforms, handles MONOCHROME1 and maps to display grayscale. Preserve original research scans separately for quantitative photometry. Raster coordinates are x right, y down from the upper left. Verify alignment and orientation before training. Point targets derived from box centers or polygon vertex means require expert approval. Only binary canal polygons or masks support width research. Fixed-width expansions cannot establish diameter.

## Expert annotation workflow

1. Define a written reference protocol with a dental radiologist. Specify bilateral mental and mandibular foramina, origin and exit definitions, the inferior border reference and reproducible condylar points. Extend labels for other distinct targets. Record the laterality convention.
2. In the viewer outline each visible canal boundary separately with a closed polygon. Avoid inventing invisible anatomy. Place named points. Record uncertain or obscured regions separately and exclude ungradable scans from fully supervised training.
3. Save with **Measure tracing**. Export original and annotation together. For a batch run `python -m datasets.export private/review` in the configured backend environment. Authenticate as the owner. Only saved manual studies are included. Replacing a study result replaces its annotation. Export before replacement.
4. Have another expert independently annotate a subset, adjudicate discrepancies and measure inter-rater agreement. Confirm target coverage per scan. Keep separate manifests for tasks with different coverage. Both trainers require positive supervision on each included image. Negative or partially labeled cohorts need an explicit missing-label protocol.
5. Fill in the patient and split fields. Run `python -m datasets.read private/review/inventory.csv` and inspect class counts before training. Keep a versioned manifest hash, annotation protocol and split rationale.
