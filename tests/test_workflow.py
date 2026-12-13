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
