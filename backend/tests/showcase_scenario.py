"""Integration scenario. Run through pytest so it gets a fresh, temporary database."""

import io
import os
from pathlib import Path
import secrets
import socket
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader



def register(client, name):
    login = {"email": name + "@example.com", "password": secrets.token_urlsafe(18)}
    response = client.post("/v1/auth/register", json={**login, "create_space": True})
    response.raise_for_status()
    account = response.json()
    response = client.post("/v1/auth/login", json=login)
    response.raise_for_status()
    return {
        "Authorization": "Bearer " + response.json()["access_token"],
        "X-Space-Id": account["active_space_id"],
    }


def run(client):
    health = client.get("/v1/health").json()
    assert health["embed_provider"] == "local" and "storage_dir" not in health
    assert not any(health[key] for key in ("asr_enabled", "tts_enabled", "vlm_enabled", "faces_enabled"))
    assert client.get("/v1/stories").status_code == 401
    family = register(client, "river")
    neighbor = register(client, "hill")
    assert client.get("/v1/debug/settings", headers=family).status_code == 403
    blocked = {**neighbor, "X-Space-Id": family["X-Space-Id"]}
    assert client.get("/v1/stories", headers=blocked).status_code == 403

    def post(path, **kwargs):
        result = client.post("/v1/" + path, headers=family, **kwargs)
        result.raise_for_status()
        return result

    memory = "We flew a blue kite at the lake. 那天在湖边放风筝。"
    doc = post("ingest/text", json={"text": memory}).json()
    photo = io.BytesIO()
    Image.new("RGB", (50, 40), "blue").save(photo, format="PNG")
    asset = post("ingest/image", files={"file": ("lake.png", photo.getvalue(), "image/png")},
                 data={"caption": "Blue kite at the lake"}).json()
    story = post("stories", json={"title": "Spring by the lake"}).json()
    path = "stories/" + story["id"]
    post(path + "/documents", json={"document_id": doc["document_id"]})
    post(path + "/assets", json={"asset_id": asset["asset_id"]})
    detail = client.get("/v1/" + path, headers=family).json()
    assert len(detail["documents"]) == len(detail["assets"]) == 1

    assert post("query/docs", json={"query": "风筝"}).json()["chunks"][0]["text"] == memory
    assert post("query/images", json={"query": "蓝色"}).json()["images"]
    query = {"query": "blue kite"}
    answer = post("query/answer", json=query).json()
    assert memory in answer["answer"] and "Offline preview" in answer["answer"]
    assert answer["images"] and answer["chunks"]
    stream = post("query/answer/stream", json=query).text
    assert "event: done" in stream and "event: error" not in stream and "blue kite" in stream

    other = client.post("/v1/query/search", headers=neighbor, json=query)
    other.raise_for_status()
    assert not other.json()["text_chunks"] and not other.json()["images"]

    pdf = post("export/pdf", json={
        "title": "湖边的风筝", "content": answer["answer"],
        "images": answer["images"], "chunks": answer["chunks"],
    })
    assert pdf.content.startswith(b"%PDF-")
    pages = PdfReader(io.BytesIO(pdf.content)).pages
    assert any(page.images for page in pages)


if __name__ == "__main__":
    if os.environ.get("TIMEMARK_TEST_ROOT") != str(Path.cwd()):
        raise SystemExit("Use python -m pytest tests/test_showcase.py for an isolated database.")
    from app.main import app

    # asyncio creates a loopback socket pair on Windows for its event loop.
    connect = socket.socket.connect

    def local_only(sock, address):
        if isinstance(address, tuple) and address[0] in {"127.0.0.1", "::1"}:
            return connect(sock, address)
        raise AssertionError("Unexpected external network call")

    with patch.object(socket.socket, "connect", local_only):
        with TestClient(app) as client:
            run(client)
        # Restart against the same database to catch migration regressions.
        with TestClient(app) as client:
            assert client.get("/health").status_code == 200
