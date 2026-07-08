"""Tests for registration, login, and token refresh."""
import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def test_register_new_user(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "new@example.com",
            "username": "newuser",
            "password": "strongpassword1",
            "full_name": "New User",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new@example.com"
    assert body["username"] == "newuser"
    assert "hashed_password" not in body


async def test_register_duplicate_email_rejected(client: AsyncClient):
    payload = {
        "email": "dup@example.com",
        "username": "dupuser1",
        "password": "strongpassword1",
    }
    first = await client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    payload["username"] = "dupuser2"
    second = await client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409


async def test_login_success(client: AsyncClient):
    await client.post(
        "/api/v1/auth/register",
        json={"email": "login@example.com", "username": "loginuser", "password": "strongpassword1"},
    )
    response = await client.post(
        "/api/v1/auth/login", json={"identifier": "loginuser", "password": "strongpassword1"}
    )
    assert response.status_code == 200
    body = response.json()
    assert "access_token" in body
    assert "refresh_token" in body


async def test_login_wrong_password_rejected(client: AsyncClient):
    await client.post(
        "/api/v1/auth/register",
        json={"email": "wrongpw@example.com", "username": "wrongpwuser", "password": "strongpassword1"},
    )
    response = await client.post(
        "/api/v1/auth/login", json={"identifier": "wrongpwuser", "password": "incorrect"}
    )
    assert response.status_code == 401


async def test_refresh_token_flow(client: AsyncClient):
    await client.post(
        "/api/v1/auth/register",
        json={"email": "refresh@example.com", "username": "refreshuser", "password": "strongpassword1"},
    )
    login = await client.post(
        "/api/v1/auth/login", json={"identifier": "refreshuser", "password": "strongpassword1"}
    )
    refresh_token = login.json()["refresh_token"]

    response = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 200
    assert "access_token" in response.json()


async def test_protected_endpoint_requires_token(client: AsyncClient):
    response = await client.get("/api/v1/repositories")
    assert response.status_code == 401
