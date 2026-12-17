"""Integration checks with an actual Supervisely pair, in an isolated database."""

import os, json, secrets
from pathlib import Path
import cv2, numpy as np, pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from backend.main import app, database, Base
from datasets.read import load
from utils.geometry import describe
from evaluation.metrics import scores


@pytest.fixture
def client(tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "test.db"))
    Base.metadata.create_all(engine)

    def connection():
        with sessionmaker(engine, expire_on_commit=False)() as db:
            yield db

    app.dependency_overrides[database] = connection
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def account(client):
    login = dict(
        name="Integration test",
        email=secrets.token_hex(8) + "@example.com",
        password=secrets.token_hex(16),
    )
    assert client.post("/api/register", json=login).status_code == 200
    return login


def test_auth(client):
    assert client.get("/api/studies").status_code == 401
    login = account(client)
    token = client.cookies["session"]
    assert client.post("/api/logout").status_code == 200
    client.cookies.set("session", token)
    assert client.get("/api/me").status_code == 401
    client.cookies.clear()
    assert client.post("/api/login", json=login).status_code == 200
    assert (
        client.post(
            "/api/studies", data={"code": "a"}, files={"file": ("empty.jpg", b"")}
        ).status_code
        == 422
    )


def test_real_pair(client):
    if not os.getenv("PAIR"):
        pytest.skip("PAIR points to a numbered d2 image")
    image = Path(os.environ["PAIR"])
    annotation = image.parent.parent / "ann" / (image.name + ".json")
    im, mask, marks, seen = load(
        dict(image=image, annotation=annotation, format="supervisely")
    )
    assert seen and not mask.any() and not marks
    account(client)
    resp = client.post(
        "/api/studies",
        files={"file": (image.name, image.read_bytes())},
        data={"code": image.stem},
    )
    assert resp.status_code == 200, resp.text
    url = "/api/studies/" + resp.json()["id"]
    assert client.get(url + "/original").content.startswith(b"\x89PNG")
    if not app.state.model:
        assert client.post(url + "/analyze", json={}).status_code == 503
    # Exercise generic polygon geometry and serializers with an actual tooth contour.
    # This is a temporary test database only. Never use the contour for canal supervision.
    poly = json.loads(annotation.read_text())["objects"][0]["points"]["exterior"]
    resp = client.post(url + "/analyze", json=dict(polygons=[poly]))
    assert resp.status_code == 200, resp.text
    assert resp.json()["result"]["paths"][0]["length"] > 0
    for name in [
        "pdf",
        "csv",
        "json",
        "annotation",
        "overlay",
        "path",
        "landmarks",
        "annotated",
        "skeleton",
        "mask",
    ]:
        r = client.get(url + "/" + name)
        assert r.status_code == 200 and r.content
        if name == "pdf":
            assert r.content.startswith(b"%PDF")
        if name == "mask":
            binary = cv2.imdecode(np.frombuffer(r.content, np.uint8), 0)
            assert scores(binary, binary)["hausdorff_px"] == 0
    owner = client.cookies["session"]
    client.cookies.clear()
    account(client)
    assert client.get(url + "/pdf").status_code == 404
    assert client.delete(url).status_code == 404
    client.cookies.clear()
    client.cookies.set("session", owner)
    assert client.delete(url).status_code == 200
    assert client.get(url + "/original").status_code == 404


def test_proxy_session(client):
    headers = {"origin": "https://research.vercel.app", "sec-fetch-site": "same-origin"}
    client.headers.update(headers)
    health = client.get("/api/health")
    assert health.json() == {"status": "ok"}
    assert health.headers["cache-control"] == "no-store"
    credentials = account(client)
    assert client.post("/api/logout").is_success
    login = client.post("/api/login", json=credentials)
    assert login.is_success
    cookie = login.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "domain=" not in cookie
    if os.environ.get("PRODUCTION") == "1":
        assert "secure" in cookie
    assert client.get("/api/me").is_success
    assert (
        client.post("/api/logout", headers={"sec-fetch-site": "cross-site"}).status_code
        == 403
    )


def test_provider_url():
    from backend.database import database_url

    for scheme in ("postgres", "postgresql", "postgresql+psycopg"):
        assert database_url(scheme + "://db/nd?sslmode=require") == (
            "postgresql+psycopg://db/nd?sslmode=require"
        )
    assert database_url("sqlite:///local.db") == "sqlite:///local.db"


def test_canal_analysis(client):
    info = client.get("/api/model").json()
    assert info["ready"] and info["version"]
    if not os.getenv("PAIR"):
        pytest.skip("Set PAIR to the reviewed panoramic test image")
    image = Path(os.environ["PAIR"])
    account(client)
    study = client.post(
        "/api/studies",
        files={"file": (image.name, image.read_bytes())},
        data={"code": image.stem},
    ).json()
    url = "/api/studies/" + study["id"]
    response = client.post(url + "/analyze", json={})
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    assert result["total_graph_length_px"] > 0
    assert result["area_px"] > 0
    assert result["wisdom_model"] == info["wisdom_model"]
    assert len({t["side"] for t in result["wisdom"]}) == len(result["wisdom"])
    if os.getenv("EXPECT_WISDOM") == "1":
        assert result["wisdom"] and any(
            t["distance_px"] is not None for t in result["wisdom"]
        )
    for t in result["wisdom"]:
        assert t["tooth_model"] == info["wisdom_model"]
        assert t["source"] == "AI candidate"
        assert t["status"] in ("no_trace", "overlap", "separated")
        if t["status"] != "no_trace":
            assert (
                abs(np.linalg.norm(np.diff(t["segment"], axis=0)) - t["distance_px"])
                < 0.001
            )
    assert client.get(url + "/json").json()["wisdom"] == result["wisdom"]
    if info["version"].startswith("OPG-region"):
        assert result["experimental"] and result["warning"]
        assert 1 <= len(result["regions"]) <= 2
        assert client.get(url + "/regions").status_code == 200
    assert client.get(url + "/pdf").content.startswith(b"%PDF")
    assert client.get(url + "/json").json()["paths"] == result["paths"]
    assert client.get(url + "/csv").status_code == 200
    for layer in ["annotated", "mask", "skeleton", "path", "overlay"]:
        decoded = cv2.imdecode(
            np.frombuffer(client.get(url + "/" + layer).content, np.uint8),
            cv2.IMREAD_UNCHANGED,
        )
        assert decoded.shape[:2] == (study["h"], study["w"]) and decoded.any()
    annotation = image.parent.parent / "ann" / (image.name + ".json")
    teeth = result["wisdom"]
    if annotation.exists():
        for obj in json.loads(annotation.read_text())["objects"]:
            if obj["classTitle"] not in {"17", "32"}:
                continue
            outline = obj["points"]["exterior"]
            if outline[-1] == outline[0]:
                outline = outline[:-1]
            response = client.post(url + "/wisdom", json={"outline": outline})
            assert response.is_success, response.text
            measured = response.json()["result"]
            assert measured["paths"] == result["paths"]
            teeth = measured["wisdom"]
            gap = next(t for t in teeth if t["outline"] == outline)
            assert gap["distance_px"] >= 0
            assert (
                abs(
                    np.linalg.norm(np.diff(gap["segment"], axis=0)) - gap["distance_px"]
                )
                < 0.001
            )
            assert client.get(url + "/json").json()["wisdom"] == teeth
            assert "same_side_wisdom_to_canal_2d_px" in client.get(url + "/csv").text
    sheet = client.get(url + "/report")
    assert cv2.imdecode(np.frombuffer(sheet.content, np.uint8), 1).shape == (
        1120,
        1600,
        3,
    )
    settings = dict(
        orientation="right",
        mm_per_px=0.2,
        imported=[{"outline": t["outline"]} for t in teeth],
    )
    updated = client.post(url + "/wisdom", json=settings)
    assert updated.is_success, updated.text
    report = updated.json()["result"]
    assert report["bilateral"][0]["label"] == "Patient right"
    assert report["bilateral"][0]["unit"] == "mm"
    assert all(t["source"] == "Imported" for t in report["wisdom"])
    refreshed = client.post(url + "/wisdom", json={"detect": True}).json()["result"]
    assert refreshed["paths"] == result["paths"]
    assert refreshed["wisdom"] == report["wisdom"]
    assert (
        client.post(url + "/wisdom", json=dict(settings, mm_per_px=-1)).status_code
        == 422
    )
    if result.get("experimental"):
        outlines = result["outlines"]
        assert len(outlines) == len(result["regions"])
        assert all(
            0 <= x < study["w"] and 0 <= y < study["h"]
            for poly in outlines
            for x, y in poly
        )
        outlines[0][0][1] = max(0, outlines[0][0][1] - 3)
        revised = client.post(url + "/analyze", json={"polygons": outlines})
        assert revised.is_success
        manual = revised.json()["result"]
        assert len(manual["wisdom"]) == len(teeth)
        assert manual["mm_per_px"] == 0.2
        assert manual["source"] == "Manual" and manual["outlines"] == outlines
        assert client.get(url + "/json").json()["paths"] == manual["paths"]
        assert client.get(url + "/regions").status_code == 404
        if teeth:
            response = client.post(url + "/wisdom", json={"remove": teeth[0]["side"]})
            assert len(response.json()["result"]["wisdom"]) == len(teeth) - 1
    assert client.delete(url).is_success
