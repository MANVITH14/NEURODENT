# Architecture and operations

~~~mermaid
flowchart LR
    A[React and Vite client] -->|HTTPS| B[Reverse proxy]
    B --> C[FastAPI and JWT]
    C --> D[(PostgreSQL)]
    C --> E[OpenCV DNN or optional PyTorch]
    E --> F[Canal geometry]
    C -->|Manual polygons| F
    F --> G[ReportLab and PNG layers]
    G --> D
    H[Reviewed patient splits] --> I[Offline training and evaluation]
    I -->|Approved weights| E
~~~

The same origin serves the compiled client and API. The users table stores Argon2id hashes and a session revocation counter. Studies contain owner, patient code, dimensions, date, latest manual annotation or prediction, and model version. Artifacts contain image and report bytes keyed by study and export type. Repeated patient codes group studies without storing names or demographic records. DICOM headers are discarded. Burned-in identifiers can remain visible. Storage is not automatically anonymized or encrypted.

## Docker Compose

Use Linux containers or Docker Desktop with WSL2 on Windows. Reserve ample disk space for base images and PyTorch. From the root set DB_PASSWORD and JWT_SECRET to two different random 64-character hexadecimal secrets using a secret manager or a protected, untracked .env file. Generate each value with `python -c "import secrets; print(secrets.token_hex(32))"`. Keep the values stable across restarts.

~~~sh
docker compose -f deployment/compose.yaml config -q
docker compose -f deployment/compose.yaml up --build -d
docker compose -f deployment/compose.yaml logs api
~~~

The database is private to the Compose network and persists in a named volume. Serve 127.0.0.1:9000 through a trusted HTTPS reverse proxy that preserves Host, enforces a 26 MiB body limit including chunked uploads, supplies a trusted client address and sets suitable timeouts. Verify that secure cookies work over HTTPS. For compatible NVIDIA hosts with NVIDIA Container Toolkit and recent Docker Compose use both -f deployment/compose.yaml and -f deployment/gpu.yaml on every command. The override selects cu128 and exposes GPUs. Weight files are mounted read-only. Ensure UID 10001 can read them. Restart api when replacing weights. The container is for inference. Use the training environment separately.

On networks with a private proxy CA, the Dockerfile accepts a BuildKit secret named ca containing the approved CA bundle. An example build command is `docker build --secret id=ca,src=/etc/ssl/certs/ca-certificates.crt -f deployment/Dockerfile -t neurodent .`. Do not turn off TLS checks.

## Before external use

- Restrict access to approved researchers at the perimeter. Registration is open to people with network access. Account recovery requires an administrator. Local JWT lifetime is eight hours or seven days with Remember me. Logout invalidates all sessions for that account.
- Use encrypted storage, protected backups, retention controls, restoration drills, security testing and approved audit logging. Review dependencies including Ultralytics licensing, dataset rights and institutional privacy obligations. Disable unnecessary public routes.
- The service initializes new tables with SQLAlchemy. Plan migrations for existing databases. Use a single worker for this version. The analysis lock and authentication rate limit are process-local. Benchmark memory use with maximum scan sizes. Introduce external job scheduling, shared throttling and pagination before scaling to large cohorts or concurrent deployments.
- Maintain clinician-reviewed annotation guidelines, model cards and reproducible train/test records. Establish external validation, calibration and acceptance criteria before considering real-world use.

## Verification record

The production frontend build, desktop sign-in and mobile registration layouts, browser upload and session lifecycle, isolated SQLite and PostgreSQL API workflows, real Supervisely import, rejection of unrelated labels, Attention U-Net output dimensions and YOLO11 pose initialization were checked. The API checks cover study isolation, artifact generation and deletion. See the [region model card](region-model.md) for the bundled CPU model and evaluation. Full Docker image assembly was stopped for disk capacity after the frontend built and the Python dependency step began. CUDA, ONNX export, TensorRT and statistical performance on target cases remain unverified.
