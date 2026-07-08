"""
Tests for the authentication module: register, login, token refresh, profile.
"""

import pytest


class TestAuthRegister:

    def test_register_success(self, client):
        resp = client.post("/api/v1/auth/register", json={
            "email": "test@example.com",
            "username": "testuser",
            "password": "securepass123",
            "first_name": "Test",
            "last_name": "User",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["email"] == "test@example.com"
        assert data["username"] == "testuser"
        assert "password" not in data
        assert "password_hash" not in data

    def test_register_duplicate_email(self, client):
        payload = {
            "email": "dup@example.com",
            "username": "user1",
            "password": "securepass123",
        }
        client.post("/api/v1/auth/register", json=payload)
        payload["username"] = "user2"
        resp = client.post("/api/v1/auth/register", json=payload)
        assert resp.status_code == 409

    def test_register_duplicate_username(self, client):
        payload = {
            "email": "one@example.com",
            "username": "sameuser",
            "password": "securepass123",
        }
        client.post("/api/v1/auth/register", json=payload)
        payload["email"] = "two@example.com"
        resp = client.post("/api/v1/auth/register", json=payload)
        assert resp.status_code == 409

    def test_register_weak_password(self, client):
        resp = client.post("/api/v1/auth/register", json={
            "email": "weak@example.com",
            "username": "weakuser",
            "password": "short",
        })
        assert resp.status_code == 422  # Pydantic validation


class TestAuthLogin:

    def _register(self, client):
        client.post("/api/v1/auth/register", json={
            "email": "login@example.com",
            "username": "loginuser",
            "password": "securepass123",
        })

    def test_login_success(self, client):
        self._register(client)
        resp = client.post("/api/v1/auth/login", json={
            "username": "loginuser",
            "password": "securepass123",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    def test_login_wrong_password(self, client):
        self._register(client)
        resp = client.post("/api/v1/auth/login", json={
            "username": "loginuser",
            "password": "wrongpassword",
        })
        assert resp.status_code == 401

    def test_login_nonexistent_user(self, client):
        resp = client.post("/api/v1/auth/login", json={
            "username": "ghost",
            "password": "irrelevant",
        })
        assert resp.status_code == 401


class TestAuthProfile:

    def _get_token(self, client) -> str:
        client.post("/api/v1/auth/register", json={
            "email": "profile@example.com",
            "username": "profileuser",
            "password": "securepass123",
            "first_name": "Profile",
        })
        resp = client.post("/api/v1/auth/login", json={
            "username": "profileuser",
            "password": "securepass123",
        })
        return resp.json()["access_token"]

    def test_get_profile(self, client):
        token = self._get_token(client)
        resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        assert resp.json()["username"] == "profileuser"
        assert resp.json()["first_name"] == "Profile"

    def test_profile_no_token(self, client):
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 403  # HTTPBearer returns 403 when header is missing

    def test_profile_invalid_token(self, client):
        resp = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer garbage.token.here"})
        assert resp.status_code == 401


class TestTokenRefresh:

    def test_refresh_success(self, client):
        client.post("/api/v1/auth/register", json={
            "email": "refresh@example.com",
            "username": "refreshuser",
            "password": "securepass123",
        })
        login_resp = client.post("/api/v1/auth/login", json={
            "username": "refreshuser",
            "password": "securepass123",
        })
        refresh_token = login_resp.json()["refresh_token"]

        resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    def test_refresh_with_access_token_fails(self, client):
        client.post("/api/v1/auth/register", json={
            "email": "badref@example.com",
            "username": "badrefuser",
            "password": "securepass123",
        })
        login_resp = client.post("/api/v1/auth/login", json={
            "username": "badrefuser",
            "password": "securepass123",
        })
        access_token = login_resp.json()["access_token"]

        resp = client.post("/api/v1/auth/refresh", json={"refresh_token": access_token})
        assert resp.status_code == 401
