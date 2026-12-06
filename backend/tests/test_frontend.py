import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import FRONTEND_DIST, SPAStaticFiles


def test_spa_routes_fall_back_to_index_without_masking_missing_assets(tmp_path):
    (tmp_path / "index.html").write_text("<main>SPA entry point</main>")
    app = FastAPI()
    app.mount("/", SPAStaticFiles(directory=tmp_path, html=True))

    with TestClient(app) as client:
        page = client.get("/sites/123")
        missing_asset = client.get("/assets/missing.js")

    assert page.status_code == 200
    assert page.text == "<main>SPA entry point</main>"
    assert missing_asset.status_code == 404


def test_regular_static_files_are_still_served(tmp_path):
    (tmp_path / "index.html").write_text("<main>SPA entry point</main>")
    (tmp_path / "app.js").write_text("console.log('app');")
    app = FastAPI()
    app.mount("/", SPAStaticFiles(directory=tmp_path, html=True))

    with TestClient(app) as client:
        response = client.get("/app.js")

    assert response.status_code == 200
    assert response.text == "console.log('app');"


@pytest.mark.skipif(not FRONTEND_DIST.is_dir(), reason="Frontend build does not exist")
def test_app_serves_client_side_routes_from_the_built_frontend(client):
    response = client.get("/sites/123")

    assert response.status_code == 200
    assert response.content == (FRONTEND_DIST / "index.html").read_bytes()


def test_unknown_api_paths_remain_json_404s(client):
    response = client.get("/api/not-a-route", headers={"accept": "text/html"})

    assert response.status_code == 404
    assert response.json() == {"message": "API route not found"}
