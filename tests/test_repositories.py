"""Tests for repository upload ingestion and listing."""
import io
import zipfile

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


def _make_zip_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("main.py", "print('hello world')\n")
        zf.writestr("README.md", "# Demo repo\n")
    buf.seek(0)
    return buf.read()


async def test_upload_repository_indexes_files(client: AsyncClient, auth_headers, tmp_path, monkeypatch):
    from app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "REPO_STORAGE_DIR", str(tmp_path))

    zip_bytes = _make_zip_bytes()
    response = await client.post(
        "/api/v1/repositories/upload",
        data={"name": "demo-repo", "description": "a demo"},
        files={"file": ("demo.zip", zip_bytes, "application/zip")},
        headers=auth_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "demo-repo"
    assert body["status"] == "ready"
    assert body["file_count"] == 2
    assert "py" in body["repo_metadata"]["language_breakdown"]


async def test_upload_invalid_zip_rejected(client: AsyncClient, auth_headers, tmp_path, monkeypatch):
    from app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "REPO_STORAGE_DIR", str(tmp_path))

    response = await client.post(
        "/api/v1/repositories/upload",
        data={"name": "bad-repo"},
        files={"file": ("bad.zip", b"not a real zip", "application/zip")},
        headers=auth_headers,
    )
    assert response.status_code == 422


async def test_list_repositories_empty_for_new_user(client: AsyncClient, auth_headers):
    response = await client.get("/api/v1/repositories", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["items"] == []
    assert body["total"] == 0
