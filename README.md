# NeuroDent

Dental Nerve Mapping and Morphological Analysis Using Dental Panoramic X-ray (OPG) Images

A research application for reviewing de-identified OPGs, annotating canal regions, training YOLO11 pose and Attention U-Net models and exporting image-plane measurements. The login illustration is decorative. It is never used for training or presented as a result.

**Current status** — The supplied Drive collection contains a Supervisely tooth dataset. The checked metadata enumerates teeth 1 through 32. The checked file 1.jpg.json contains 21 tooth polygons. No matching mandibular canal or landmark supervision was established. No scans, credentials, weights, performance claims or patient records are included in this distribution. The manual workflow works without weights.

An OPG depicts a projected bony canal with variable visibility and magnification. Even a validated canal mask would not establish the precise nerve location. This software has no clinical validation. Do not use it for diagnosis, treatment, risk stratification or surgery.

## Local installation

Use Python 3.12, Node 24 and npm. Run from the project root. Linux users need libGL, libgomp and GLib for OpenCV. On Windows use PowerShell and replace the activation line with `.venv\Scripts\Activate.ps1`.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r training/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python -m uvicorn backend.main:app --port 3000
```

For inference only install requirements.txt instead of training/requirements.txt. For supported NVIDIA drivers substitute cu128 for cpu. Check the PyTorch compatibility matrix for your GPU. For hot reload start FastAPI on 9000 and run `npm --prefix frontend run dev`. Use 127.0.0.1 for the frontend if localhost resolves inconsistently.

Visit http://localhost:3000. Create an account with a unique password. Use only de-identified images. Local mode uses local.db and an ephemeral JWT key unless DATABASE_URL and JWT_SECRET are set. With an ephemeral key, restarting invalidates sessions. Back up the database securely. For administrator-assisted recovery verify the account owner independently then run `python -m backend.reset ACCOUNT_EMAIL` against that database. No email is sent.

## Guides

- [Deploy the demo on Vercel and Render](docs/vercel-render.md)
- [Dataset preparation, annotation and Drive findings](docs/data.md)
- [Training, testing and export](docs/research.md)
- [Viewer, inference, reports and API](docs/application.md)
- [Architecture, deployment and remaining checks](docs/operations.md)

Run `python -m pytest -q`. To run the dataset-dependent tests set PAIR to a local path ending in d2/img/1.jpg with its paired d2/ann/1.jpg.json. The suite uses temporary databases and checks the real tooth contour only as a geometry and serialization input. This does not validate a medical endpoint.
