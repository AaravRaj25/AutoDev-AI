"""Tests for task creation, retrieval, and pagination.

Celery dispatch is mocked so these tests don't require a running broker.
"""
import uuid
from unittest.mock import patch

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def _create_repository(db_session, owner_id) -> uuid.UUID:
    from app.models.repository import Repository, RepositorySourceType, RepositoryStatus

    repo = Repository(
        id=uuid.uuid4(),
        owner_id=owner_id,
        name="demo-repo",
        description="demo",
        source_type=RepositorySourceType.UPLOAD,
        source_url=None,
        local_path="/tmp/demo-repo",
        status=RepositoryStatus.READY,
        file_count=3,
        size_bytes=100,
        repo_metadata={"language_breakdown": {"py": 3}},
    )
    db_session.add(repo)
    await db_session.commit()
    await db_session.refresh(repo)
    return repo.id


async def test_create_task_dispatches_workflow(client: AsyncClient, db_session, test_user, auth_headers):
    repo_id = await _create_repository(db_session, test_user.id)

    with patch("app.api.v1.tasks_router.run_task_workflow.delay") as mock_delay:
        response = await client.post(
            "/api/v1/tasks",
            json={
                "repository_id": str(repo_id),
                "title": "Add JWT authentication",
                "description": "Add JWT authentication to the API",
                "priority": "normal",
            },
            headers=auth_headers,
        )
        assert response.status_code == 201
        body = response.json()
        assert body["title"] == "Add JWT authentication"
        assert body["status"] == "pending"
        mock_delay.assert_called_once()


async def test_create_task_unknown_repository_returns_404(client: AsyncClient, auth_headers):
    response = await client.post(
        "/api/v1/tasks",
        json={
            "repository_id": str(uuid.uuid4()),
            "title": "Add feature",
            "description": "Some description",
            "priority": "normal",
        },
        headers=auth_headers,
    )
    assert response.status_code == 404


async def test_list_tasks_pagination(client: AsyncClient, db_session, test_user, auth_headers):
    repo_id = await _create_repository(db_session, test_user.id)

    with patch("app.api.v1.tasks_router.run_task_workflow.delay"):
        for i in range(5):
            await client.post(
                "/api/v1/tasks",
                json={
                    "repository_id": str(repo_id),
                    "title": f"Task {i}",
                    "description": "Description",
                    "priority": "normal",
                },
                headers=auth_headers,
            )

    response = await client.get("/api/v1/tasks?page=1&page_size=2", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 5
    assert len(body["items"]) == 2
    assert body["total_pages"] == 3
