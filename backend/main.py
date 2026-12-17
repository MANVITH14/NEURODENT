import json, logging, os, time, secrets
from collections import defaultdict, deque
from typing import Literal
from threading import Lock
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from contextlib import asynccontextmanager

import cv2, numpy as np, jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import FastAPI, Depends, HTTPException, Request, Response, Form, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, EmailStr
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from backend.database import Base, engine, database, User, Study, Artifact
from utils.image import decode, png, CFG
from utils.geometry import describe
from utils.wisdom import projected_gap
from models.molars import MolarPredictor
from reports.render import layers, exports
from reports.overview import metrics

SECRET = os.getenv("JWT_SECRET", secrets.token_hex(48))
PROD = os.getenv("PRODUCTION") == "1"
if PROD and (
    len(os.getenv("JWT_SECRET", "")) < 32 or engine.dialect.name != "postgresql"
):
    raise RuntimeError("Production requires PostgreSQL and a strong JWT_SECRET")
log = logging.getLogger("uvicorn.error")
hasher = PasswordHasher()
attempts = defaultdict(deque)
mutex = Lock()
analysis_lock = Lock()


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    cv2.setNumThreads(1)
    app.state.model = None
    weights = Path("weights/molars.onnx")
    app.state.molars = MolarPredictor(weights) if weights.is_file() else None
    log.info("Third molar model: %s", getattr(app.state.molars, "version", "none"))
    if Path("weights/canal.pt").is_file():
        from models.predict import Predictor

        app.state.model = Predictor()
    elif Path("weights/region.onnx").is_file():
        from models.localize import RegionPredictor

        app.state.model = RegionPredictor(Path("weights/region.onnx"))
    log.info("Active canal model: %s", getattr(app.state.model, "version", "none"))
    yield


app = FastAPI(title="NeuroDent Research API", lifespan=lifespan)


@app.middleware("http")
async def protect(req: Request, call_next):
    if req.method not in ("GET", "HEAD") and (
        req.headers.get("sec-fetch-site") == "cross-site"
        or (
            req.headers.get("sec-fetch-site") != "same-origin"
            and req.headers.get("origin")
            and req.headers["origin"].split("://")[-1] != req.headers.get("host")
        )
    ):
        return Response(status_code=403)
    if int(req.headers.get("content-length") or 0) > 26 * 1024**2:
        return Response(
            status_code=413,
            content='{"detail":"Upload limit is 25 MB"}',
            media_type="application/json",
        )
    r = await call_next(req)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    if req.url.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    return r


@app.get("/api/health")
def health(db=Depends(database)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None
    return {"status": "ok"}


@app.get("/api/model")
def model_status():
    return {
        "version": getattr(app.state.model, "version", None),
        "ready": app.state.model is not None,
        "wisdom_model": getattr(app.state.molars, "version", None),
        "landmarks": getattr(app.state.model, "pose", None) is not None,
    }


class Account(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)
    name: str = Field(default="", max_length=80)
    remember: bool = False


def limit(req: Request):
    with mutex:
        q = attempts[req.client.host]
        while q and time.time() - q[0] > 60:
            q.popleft()
        if len(q) >= 15:
            raise HTTPException(429, "Please wait one minute before retrying.")
        q.append(time.time())


def current(req: Request, db=Depends(database)) -> User:
    try:
        claims = jwt.decode(
            req.cookies.get("session", ""), SECRET, algorithms=["HS256"]
        )
        u = db.get(User, claims["sub"])
        if u and u.epoch == claims["epoch"]:
            return u
    except jwt.InvalidTokenError:
        pass
    raise HTTPException(401, "Sign in to continue.")


@app.get("/api/me")
def profile(user=Depends(current)):
    return dict(
        name=user.name,
        labels=CFG["labels"],
        version=getattr(app.state.model, "version", None),
        wisdom_model=getattr(app.state.molars, "version", None),
    )


def sign(user, response, remember):
    seconds = 604800 if remember else 28800
    token = jwt.encode(
        dict(sub=user.id, epoch=user.epoch, exp=int(time.time()) + seconds),
        SECRET,
        algorithm="HS256",
    )
    response.set_cookie(
        "session",
        token,
        httponly=True,
        secure=PROD,
        samesite="lax",
        max_age=seconds if remember else None,
    )
    return profile(user)


@app.post("/api/register", dependencies=[Depends(limit)])
def register(data: Account, response: Response, db=Depends(database)):
    if len(data.password) < 10 or not data.name.strip():
        raise HTTPException(422, "Enter a name and at least 10 password characters.")
    u = User(
        id=uuid4().hex,
        email=data.email.lower(),
        name=data.name.strip(),
        password=hasher.hash(data.password),
    )
    db.add(u)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Account unavailable. Try signing in.")
    return sign(u, response, False)


@app.post("/api/login", dependencies=[Depends(limit)])
def login(data: Account, response: Response, db=Depends(database)):
    u = db.query(User).filter_by(email=data.email.lower()).first()
    try:
        if u and hasher.verify(u.password, data.password):
            return sign(u, response, data.remember)
    except VerifyMismatchError:
        pass
    raise HTTPException(401, "Incorrect email or password.")


@app.post("/api/logout")
def logout(response: Response, user=Depends(current), db=Depends(database)):
    user.epoch += 1
    db.commit()
    response.delete_cookie("session")
    return True


def owned(sid: str, user=Depends(current), db=Depends(database)):
    s = db.query(Study).filter_by(id=sid, owner=user.id).first()
    if not s:
        raise HTTPException(404, "Study not found")
    return s


@app.get("/api/studies")
def studies(user=Depends(current), db=Depends(database)):
    return [
        s.public()
        for s in db.query(Study).filter_by(owner=user.id).order_by(Study.date.desc())
    ]


@app.post("/api/studies")
def upload(
    file: UploadFile,
    code: str = Form(pattern=r"^[A-Za-z0-9_-]{1,40}$"),
    user=Depends(current),
    db=Depends(database),
):
    raw = file.file.read(25 * 1024**2 + 1)
    if len(raw) > 25 * 1024**2:
        raise HTTPException(413, "Upload limit is 25 MB.")
    try:
        im = decode(raw, Path(file.filename or "").suffix)
    except Exception:
        raise HTTPException(
            422, "Unsupported scan. Use a single frame up to 18 megapixels."
        )
    s = Study(
        id=uuid4().hex,
        owner=user.id,
        code=code,
        w=im.shape[1],
        h=im.shape[0],
        date=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    db.add(s)
    db.flush()
    db.add(Artifact(study=s.id, name="original", data=png(im)))
    db.commit()
    return s.public()


@app.delete("/api/studies/{sid}")
def remove(s=Depends(owned), db=Depends(database)):
    if not analysis_lock.acquire(False):
        raise HTTPException(409, "Analysis in progress. Retry deletion shortly.")
    try:
        db.query(Artifact).filter_by(study=s.id).delete()
        db.delete(s)
        db.commit()
    finally:
        analysis_lock.release()
    return True


class Mark(BaseModel):
    name: str
    xy: tuple[int, int]


class Analysis(BaseModel):
    polygons: list[list[tuple[int, int]]] | None = Field(default=None, max_length=100)
    marks: list[Mark] = Field(default_factory=list, max_length=100)


def measure_teeth(
    im: np.ndarray, mask: np.ndarray, previous: dict, detect: bool
) -> dict:
    """Replace automatic candidates only. Recompute every distance from the current mask."""
    model = app.state.molars
    teeth = {t["side"]: t for t in previous.get("wisdom", [])}
    metadata = {
        k: previous[k] for k in ("wisdom_model", "tooth_seconds") if k in previous
    }
    if detect and model is not None:
        start = time.perf_counter()
        candidates = model(im)
        metadata = dict(
            wisdom_model=model.version,
            tooth_seconds=round(time.perf_counter() - start, 3),
        )
        teeth = {
            side: t for side, t in teeth.items() if t.get("source") != "AI candidate"
        }
        for candidate in candidates:
            teeth.setdefault(candidate["side"], candidate)
    measured = []
    for item in teeth.values():
        gap = projected_gap(mask, item["outline"])
        measured.append(dict(item, **gap, source=item.get("source", "Manual")))
    return dict(metadata, wisdom=measured)


@app.post("/api/studies/{sid}/analyze")
def analyze(data: Analysis, s=Depends(owned), db=Depends(database)):
    if not analysis_lock.acquire(False):
        raise HTTPException(409, "Another analysis is running. Try again shortly.")
    try:
        original = db.get(Artifact, (s.id, "original"))
        if original is None:
            raise HTTPException(404, "Study image unavailable.")
        im = cv2.imdecode(np.frombuffer(original.data, np.uint8), 0)
        del original
        meta = {}
        if data.polygons is None:
            if not app.state.model:
                raise HTTPException(
                    503, "Canal analysis is unavailable on this server."
                )
            started = time.perf_counter()
            mask, marks, meta = app.state.model(im)
            meta["inference_seconds"] = round(time.perf_counter() - started, 3)
            if data.marks:
                if any(
                    m.name not in CFG["labels"]
                    or not (0 <= m.xy[0] < s.w and 0 <= m.xy[1] < s.h)
                    for m in data.marks
                ):
                    raise ValueError("Invalid landmark.")
                marks.extend(
                    dict(name=m.name, xy=m.xy, source="manual") for m in data.marks
                )
            s.version = app.state.model.version
            source = "AI " + s.version
            s.annotation = None
            gap = 0 if meta.get("experimental") else CFG["gap"]
        else:
            mask = np.zeros_like(im)

            def valid(p):
                return 0 <= p[0] < s.w and 0 <= p[1] < s.h

            for poly in data.polygons:
                if not 3 <= len(poly) <= 10000 or not all(map(valid, poly)):
                    raise ValueError("Invalid canal polygon.")
                cv2.fillPoly(mask, [np.int32(poly)], 255)
            if any(m.name not in CFG["labels"] or not valid(m.xy) for m in data.marks):
                raise ValueError("Invalid landmark.")
            s.annotation = data.model_dump()
            marks = s.annotation["marks"]
            s.version = None
            source = "Manual"
            gap = 0
        result, mask, sk = describe(mask, marks, gap)
        result.update(meta, source=source, closing_radius_px=gap)
        # Use the measured mask, never the larger localization boxes, for editing.
        if data.polygons is not None:
            result["outlines"] = s.annotation["polygons"]
        elif meta.get("experimental"):
            contours, _ = cv2.findContours(
                mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            outlines = [
                cv2.approxPolyDP(c, max(1, s.w / 650), True).reshape(-1, 2).tolist()
                for c in sorted(contours, key=lambda c: cv2.boundingRect(c)[0])
            ]
            if len(outlines) == len(meta["regions"]) and all(
                len(poly) >= 3 for poly in outlines
            ):
                result["outlines"] = outlines
        if meta.get("experimental"):
            lengths = [p["length"] for p in result["paths"]]
            limited = (
                len(lengths) != 2
                or min(lengths) < 0.16 * s.w
                or min(lengths) < 0.65 * max(lengths)
            )
            result["possible_partial_trace"] = limited
            if limited:
                result["length_symmetry_ratio"] = None
            result["summary"] = (
                "Possible partial trace. Review both sides. Lengths cover only the traced portions."
                if limited
                else "Estimated canal traces on both image sides. Verify the overlay before using measurements."
            )
            result["warning"] = (
                "Experimental 2D canal estimate. Boundaries and widths are image-derived. The nerve itself is not visible."
            )
        result.update(
            measure_teeth(im, mask, s.result or {}, detect=data.polygons is None)
        )
        if data.polygons is None and "tooth_seconds" in result:
            result["inference_seconds"] = round(
                result["inference_seconds"] + result["tooth_seconds"], 3
            )
        return save_analysis(db, s, im, mask, sk, result)
    except ValueError as e:
        raise HTTPException(422, str(e))
    finally:
        analysis_lock.release()


class Tooth(BaseModel):
    outline: list[tuple[int, int]] = Field(min_length=3, max_length=256)


class ReportSettings(BaseModel):
    orientation: Literal["unknown", "left", "right"]
    mm_per_px: float | None = Field(default=None, gt=0, le=10)
    imported: list[Tooth] = Field(default_factory=list, max_length=2)


class DetectTeeth(BaseModel):
    detect: Literal[True]


class RemoveTooth(BaseModel):
    remove: Literal["image left", "image right"]


@app.post("/api/studies/{sid}/wisdom")
def wisdom(
    data: Tooth | RemoveTooth | ReportSettings | DetectTeeth,
    s=Depends(owned),
    db=Depends(database),
):
    if not analysis_lock.acquire(False):
        raise HTTPException(409, "Analysis in progress. Retry shortly.")
    try:
        db.refresh(s)
        if not s.result:
            raise HTTPException(409, "Measure the canal first.")

        def read(name):
            artifact = db.get(Artifact, (s.id, name))
            if artifact is None:
                raise HTTPException(
                    409, "Missing analysis files. Analyze the study again."
                )
            return cv2.imdecode(np.frombuffer(artifact.data, np.uint8), 0)

        mask = read("mask")
        if isinstance(data, DetectTeeth):
            if app.state.molars is None:
                raise HTTPException(503, "Wisdom tooth model is unavailable.")
            im = read("original")
            result = dict(s.result, **measure_teeth(im, mask, s.result, detect=True))
            return save_analysis(db, s, im, mask, read("skeleton"), result)
        teeth = {t["side"]: t for t in s.result.get("wisdom", [])}
        settings = {}
        if isinstance(data, ReportSettings):
            settings = dict(orientation=data.orientation, mm_per_px=data.mm_per_px)
            seen = set()
            for tooth in data.imported:
                gap = projected_gap(mask, tooth.outline)
                if gap["side"] in seen:
                    raise ValueError("Both imported teeth are on the same side.")
                seen.add(gap["side"])
                teeth[gap["side"]] = dict(gap, source="Imported")
        elif isinstance(data, RemoveTooth):
            teeth.pop(data.remove, None)
        else:
            gap = projected_gap(mask, data.outline)
            if gap["status"] == "no_trace":
                raise ValueError("No canal trace on this image side. Trace it first.")
            teeth[gap["side"]] = gap
        result = dict(s.result, wisdom=list(teeth.values()), **settings)
        return save_analysis(db, s, read("original"), mask, read("skeleton"), result)
    except ValueError as e:
        raise HTTPException(422, str(e))
    finally:
        analysis_lock.release()


def save_analysis(db, s, im, mask, sk, result):
    for key in ("orientation", "mm_per_px"):
        result.setdefault(key, (s.result or {}).get(key))
    result["report_version"] = 1
    result["bilateral"] = metrics(result, mask)
    result["wisdom"] = [
        dict(
            g,
            distance_mm=(
                round(g["distance_px"] * result["mm_per_px"], 4)
                if result.get("mm_per_px") and g["distance_px"] is not None
                else None
            ),
        )
        for g in result.get("wisdom", [])
    ]
    imgs = layers(im, mask, sk, result)
    files = exports(im, imgs, result, s.code, s.date)
    files.update(imgs)
    if s.annotation:
        files["annotation"] = json.dumps(s.annotation).encode()
    db.query(Artifact).filter(
        Artifact.study == s.id, Artifact.name != "original"
    ).delete()
    for name, blob in files.items():
        db.add(Artifact(study=s.id, name=name, data=blob))
    s.result = result
    db.commit()
    log.info("Saved %s analysis", result["source"])
    return s.public()


@app.get("/api/studies/{sid}/{name}")
def download(name: str, s=Depends(owned), db=Depends(database)):
    obj = db.get(Artifact, (s.id, name))
    if not obj:
        raise HTTPException(404, "Artifact unavailable")
    kind = {
        "pdf": "application/pdf",
        "json": "application/json",
        "annotation": "application/json",
        "csv": "text/csv",
    }.get(name, "image/png")
    ext = "png" if kind == "image/png" else kind.split("/")[1]
    return Response(
        obj.data,
        media_type=kind,
        headers={"Content-Disposition": f'inline; filename="{s.code}-{name}.{ext}"'},
    )


if Path("frontend/dist").is_dir():
    app.mount("/", StaticFiles(directory="frontend/dist", html=True))
